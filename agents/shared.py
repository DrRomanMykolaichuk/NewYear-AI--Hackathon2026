"""S5 · GitHub OAuth та сесії єдиного приватного вебпроцесу."""

import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import monotonic, time
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from oauthlib.oauth2 import WebApplicationClient

from .app import create_app
from .creation import pseudonym
from .models import Role

ROLES = ("head", "education", "research")
LOGIN = "__Host-dept-login"
SESSION = "__Host-dept-session"
LOGIN_TTL = 300
SESSION_TTL = 4 * 60 * 60
MAX_REVIEW = 24 * 60 * 60
COOKIE = dict(path="/", secure=True, httponly=True, samesite="lax")
AUTH_PATHS = {"/auth/login", "/auth/callback"}
PRIVATE = re.compile(r"/api/v2/runs/[^/]+/(manual|chat|turns|events)(?:/.*)?")
RECOMMEND = re.compile(r"/api/v2/runs/[^/]+/recommendation/?")


@dataclass(frozen=True)
class Settings:
    origin: str
    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    ids: tuple[int, int, int] = field(repr=False)
    review_until: int | None = None

    def __post_init__(self):
        if (not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::[1-9][0-9]{0,4})?", self.origin)
                or urlsplit(self.origin).port == 443):
            raise ValueError("S5 requires one fixed HTTPS origin")
        if not all(re.fullmatch(r"[!-~]+", s) for s in (self.client_id, self.client_secret)):
            raise ValueError("Missing OAuth settings")
        if (len(self.ids) != 3 or any(type(i) is not int or i <= 0 for i in self.ids)
                or len(set(self.ids)) != 3):
            raise ValueError("S5 requires three distinct numeric user IDs")

    @property
    def callback(self):
        return self.origin + "/auth/callback"

    @classmethod
    def read(cls):
        values = [os.getenv("DEPT_" + role.upper() + "_ID", "") for role in ROLES]
        if not all(re.fullmatch(r"[1-9][0-9]{0,19}", value) for value in values):
            raise ValueError("Invalid S5 role configuration")
        cutoff = os.getenv("DEPT_REVIEW_UNTIL")
        until = None
        if cutoff is not None:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", cutoff):
                raise ValueError("DEPT_REVIEW_UNTIL requires a UTC timestamp")
            stamp = datetime.strptime(cutoff, "%Y-%m-%dT%H:%M:%SZ")
            until = int(stamp.replace(tzinfo=timezone.utc).timestamp())
        return cls(os.getenv("DEPT_ORIGIN", ""), os.getenv("DEPT_CLIENT_ID", ""),
                   os.getenv("DEPT_CLIENT_SECRET", ""), tuple(map(int, values)), until)


@dataclass(repr=False)
class Pending:
    expires: float
    state: str
    verifier: str
    target: str


@dataclass(repr=False)
class Session:
    expires: float
    role: Role
    seen: dict[UUID, float] = field(default_factory=dict)


def deny(status=403):
    detail = {401: "unauthenticated", 403: "forbidden", 503: "auth_unavailable"}
    return JSONResponse({"detail": detail[status]}, status_code=status)


def destination(request: Request):
    # Зовнішніх адрес повернення не приймаємо навіть із перевіреного браузера.
    try:
        run_id = UUID(request.query_params.get("run", ""))
    except ValueError:
        return "/"
    chat = request.url.path == "/chat" or request.query_params.get("page") == "chat"
    return ("/chat" if chat else "/") + "?run=" + str(run_id)


class SharedAccess:
    def __init__(self, settings: Settings, *, transport=None, clock=monotonic, wall_clock=time):
        self.config = settings
        self.transport = transport
        self.clock = clock
        self.wall_clock = wall_clock
        self.deadline = None
        if settings.review_until is not None:
            remaining = settings.review_until - wall_clock()
            if not 0 < remaining <= MAX_REVIEW:
                raise ValueError("Review must end within the next 24 hours")
            self.deadline = clock() + remaining
        self.pending: dict[str, Pending] = {}
        self.sessions: dict[str, Session] = {}

    def review_remaining(self):
        # Спільна межа для всіх ролей. Зміна системного годинника не подовжує доступ.
        if self.deadline is None:
            return None
        seconds = min(self.deadline - self.clock(), self.config.review_until - self.wall_clock())
        if seconds <= 0:
            self.deadline = min(self.deadline, self.clock())
            self.pending.clear()
            self.sessions.clear()
            return 0
        return seconds

    def install(self, app: FastAPI):
        app.middleware("http")(self.guard)
        app.add_api_route("/auth/login", self.login, methods=["GET"])
        app.add_api_route("/auth/callback", self.callback, methods=["GET"])
        app.add_api_route("/api/v2/logout", self.logout, methods=["POST"])

    def prune(self):
        now = self.clock()
        for items in (self.pending, self.sessions):
            for key in [k for k, v in items.items() if v.expires <= now]:
                del items[key]
        for session in self.sessions.values():
            session.seen = {k: t for k, t in session.seen.items() if now - t < 10}

    def active(self, request: Request, run_id: UUID):
        self.prune()
        request.state.session.seen[run_id] = self.clock()
        roles = {s.role for s in self.sessions.values() if run_id in s.seen}
        return [r for r in ROLES if r in roles]

    async def guard(self, request: Request, call_next):
        self.prune()
        response = await self.route(request, call_next)
        if self.review_remaining() == 0:
            response = deny(401)
            for key in (SESSION, LOGIN):
                response.delete_cookie(key, **COOKIE)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    async def route(self, request, call_next):
        if request.headers.getlist("host") != [self.config.origin.removeprefix("https://")]:
            return deny()
        if self.review_remaining() == 0:
            return deny(401)
        path = request.scope["path"]
        if request.method == "GET" and path in AUTH_PATHS:
            return await call_next(request)
        session = self.sessions.get(request.cookies.get(SESSION))
        if session is None:
            if request.method == "GET" and path in ("/", "/chat"):
                target = destination(request)
                query = target[target.index("?"):] if "?" in target else ""
                if target.startswith("/chat"):
                    query += "&page=chat"
                return RedirectResponse("/auth/login" + query, status_code=303)
            return deny(401)
        if request.method not in ("GET", "HEAD"):
            if request.headers.getlist("origin") != [self.config.origin]:
                return deny()
        if session.role != "head" and (
            path == "/chat" or path.startswith("/chat/") or PRIVATE.fullmatch(path)
            or (request.method == "POST" and path.rstrip("/") == "/api/v2/runs")
        ):
            return deny()
        if session.role == "head" and RECOMMEND.fullmatch(path):
            return deny()
        request.state.actor_ref = pseudonym(self.config.client_id, self.config.ids[ROLES.index(session.role)])
        request.state.session = session
        request.state.role = session.role
        return await call_next(request)

    async def login(self, request: Request):
        self.pending.pop(request.cookies.get(LOGIN), None)
        if len(self.pending) >= 128:
            return deny(503)
        client = WebApplicationClient(self.config.client_id)
        handle = secrets.token_urlsafe(32)
        attempt = Pending(self.clock() + LOGIN_TTL, secrets.token_urlsafe(32),
                          secrets.token_urlsafe(64), destination(request))
        self.pending[handle] = attempt
        location = client.prepare_request_uri(
            "https://github.com/login/oauth/authorize", redirect_uri=self.config.callback,
            state=attempt.state, code_challenge=client.create_code_challenge(attempt.verifier, "S256"),
            code_challenge_method="S256",
        )
        response = RedirectResponse(location, status_code=303)
        response.set_cookie(LOGIN, handle, max_age=LOGIN_TTL, **COOKIE)
        return response

    async def identify(self, code, verifier):
        client = WebApplicationClient(self.config.client_id)
        body = client.prepare_request_body(code=code, redirect_uri=self.config.callback,
                                           client_secret=self.config.client_secret,
                                           code_verifier=verifier)
        async with httpx.AsyncClient(transport=self.transport, timeout=10, trust_env=False,
                                     follow_redirects=False, headers={"Accept": "application/json"}) as http:
            exchange = await http.post("https://github.com/login/oauth/access_token", content=body,
                                       headers={"Content-Type": "application/x-www-form-urlencoded"})
            if exchange.status_code in (400, 401, 403):
                return None
            data = exchange.raise_for_status().json()
            if not isinstance(data, dict) or "error" in data:
                return None
            token = data.get("access_token")
            if (not isinstance(token, str) or not re.fullmatch(r"[!-~]+", token)
                    or str(data.get("token_type")).lower() != "bearer"):
                return None
            profile = await http.get("https://api.github.com/user",
                                     headers={"Authorization": "Bearer " + token})
            if profile.status_code in (401, 403):
                return None
            user = profile.raise_for_status().json()
            uid = user.get("id") if isinstance(user, dict) else None
            if type(uid) is int and uid in self.config.ids:
                return ROLES[self.config.ids.index(uid)]
            return None

    async def callback(self, request: Request):
        attempt = self.pending.pop(request.cookies.get(LOGIN), None)
        query = request.query_params
        if (not attempt or "error" in query or len(query.getlist("code")) != 1
                or not query["code"] or query.getlist("state") != [attempt.state]):
            return deny()
        # Після підтвердженого запиту зміни акаунта старі права не зберігаються.
        self.sessions.pop(request.cookies.get(SESSION), None)
        try:
            role = await self.identify(query["code"], attempt.verifier)
        except (httpx.HTTPError, ValueError):
            return deny(503)
        if role is None:
            return deny()
        remaining = self.review_remaining()
        if remaining == 0:
            return deny(401)
        lifetime = SESSION_TTL if remaining is None else remaining
        if len(self.sessions) >= 64:
            return deny(503)
        key = secrets.token_urlsafe(32)
        self.sessions[key] = Session(self.clock() + lifetime, role)
        target = attempt.target
        if role != "head" and target.startswith("/chat?"):
            target = target.replace("/chat?", "/?", 1)
        response = RedirectResponse(target, status_code=303)
        response.delete_cookie(LOGIN, **COOKIE)
        response.set_cookie(SESSION, key, max_age=max(1, int(lifetime)), **COOKIE)
        return response

    async def logout(self, request: Request):
        self.sessions.pop(request.cookies.get(SESSION), None)
        self.pending.pop(request.cookies.get(LOGIN), None)
        response = Response(status_code=204)
        for key in (SESSION, LOGIN):
            response.delete_cookie(key, **COOKIE)
        return response


def from_env():
    """Окремий запуск S5. Помилка конфігурації завжди зупиняє старт."""
    if os.getenv("AGENTS_S2_ROLE") or os.getenv("AGENTS_CHAT_PROVIDER", "rules") != "rules":
        raise ValueError("S5 requires rules mode and no private role")
    return create_app(access=SharedAccess(Settings.read()))
