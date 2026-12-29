"""S5 · синтетична перевірка HTTP. Обидві адреси GitHub замінені MockTransport."""

import asyncio
import base64
import hashlib
import os
import unittest
from dataclasses import replace
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx

from agents.shared import (
    LOGIN, LOGIN_TTL, ROLES, SESSION, SESSION_TTL,
    Settings, SharedAccess, create_app, from_env,
)

SITE = "https://lab.example"
IDS = (1, 2, 3)
RUNS = "/api/v2/runs"
ME = "/api/v2/me"
LOGOUT = "/api/v2/logout"
SETTINGS = Settings(SITE, "test-client", "test-secret", IDS)


class Identity:
    def __init__(self):
        self.calls = 0
        self.challenges = {}
        self.people = {}

    def respond(self, request):
        self.calls += 1
        if str(request.url) == "https://github.com/login/oauth/access_token":
            form = parse_qs(request.content.decode())
            code = form["code"][0]
            challenge = base64.urlsafe_b64encode(
                hashlib.sha256(form["code_verifier"][0].encode()).digest()
            ).decode().rstrip("=")
            assert request.method == "POST" and self.challenges.pop(code) == challenge
            assert form["client_id"] == [SETTINGS.client_id]
            assert form["client_secret"] == [SETTINGS.client_secret]
            assert form["redirect_uri"] == [SETTINGS.callback]
            if code == "outage":
                raise httpx.ConnectError("synthetic private error")
            if code == "denied":
                return httpx.Response(200, json={"error": "bad_verification_code"})
            if code == "redirect":
                return httpx.Response(307, headers={"Location": "https://elsewhere.example"})
            return httpx.Response(200, json={"access_token": "fake-" + code, "token_type": "bearer"})
        assert request.method == "GET" and str(request.url) == "https://api.github.com/user"
        token = request.headers["authorization"]
        assert token.startswith("Bearer fake-")
        return httpx.Response(200, json={"id": self.people[token[12:]], "login": "head"})

    async def begin(self, client, code, uid, url="/auth/login"):
        start = await client.get(url)
        assert start.status_code == 303 and start.headers["cache-control"] == "no-store"
        target = urlsplit(start.headers["location"])
        assert (target.scheme, target.netloc, target.path) == (
            "https", "github.com", "/login/oauth/authorize")
        q = parse_qs(target.query)
        assert q["redirect_uri"] == [SETTINGS.callback] and not q.get("scope")
        assert q["code_challenge_method"] == ["S256"] and "code_verifier" not in q
        assert "client_secret" not in q and "run" not in q
        assert q["state"][0] != client.cookies[LOGIN]
        self.challenges[code] = q["code_challenge"][0]
        self.people[code] = uid
        return dict(state=q["state"][0], code=code)

    async def login(self, client, uid, url="/auth/login", code=None):
        params = await self.begin(client, code or uuid4().hex, uid, url)
        return await client.get("/auth/callback", params=params)


def browser(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=SITE)


class ConfigTests(unittest.TestCase):
    def test_review_has_one_fixed_utc_deadline(self):
        env = dict(DEPT_ORIGIN=SITE, DEPT_CLIENT_ID="app", DEPT_CLIENT_SECRET="synthetic",
                   DEPT_HEAD_ID="1", DEPT_EDUCATION_ID="2", DEPT_RESEARCH_ID="3")
        with patch.dict(os.environ, env, clear=True):
            self.assertIsNone(Settings.read().review_until)
            for invalid in ("", "tomorrow", "2027-02-30T12:00:00Z", "2027-01-01T00:00:00"):
                os.environ["DEPT_REVIEW_UNTIL"] = invalid
                with self.assertRaises(ValueError):
                    Settings.read()
            os.environ["DEPT_REVIEW_UNTIL"] = "2027-01-01T00:00:00Z"
            config = Settings.read()
        end = config.review_until
        self.assertEqual(end, 1798761600)
        for now in (end - 86401, end, end + 1):
            with self.assertRaises(ValueError):
                SharedAccess(config, wall_clock=lambda: now)
        restarted = SharedAccess(config, clock=lambda: 0, wall_clock=lambda: end - 17)
        self.assertEqual(restarted.review_remaining(), 17)

    def test_fail_closed(self):
        for ids in ((1, 2), (1, 1, 2), (0, 2, 3), (1, "2", 3), (True, 2, 3)):
            with self.assertRaises(ValueError):
                Settings(SITE, "a", "b", ids)
        for origin in ("http://lab.example", SITE + "/", SITE + "?next=1", "https://a@b.example",
                       SITE + ":0", SITE + ":443", SITE + ":65536"):
            with self.assertRaises(ValueError):
                Settings(origin, "a", "b", IDS)
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                from_env()
            os.environ.update(DEPT_ORIGIN=SITE, DEPT_CLIENT_ID="app",
                              DEPT_HEAD_ID="1", DEPT_EDUCATION_ID="2", DEPT_RESEARCH_ID="3")
            with self.assertRaises(ValueError):
                from_env()
            os.environ["DEPT_CLIENT_SECRET"] = "synthetic"
            self.assertIsNotNone(from_env())
            for key, value in (("AGENTS_S2_ROLE", "head"), ("AGENTS_CHAT_PROVIDER", "groq"),
                               ("DEPT_HEAD_ID", "01")):
                with patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                    from_env()
        with self.assertRaises(ValueError):
            create_app(access=SharedAccess(SETTINGS), role="head")
        self.assertNotIn(SETTINGS.client_secret, repr(SETTINGS))


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.clock = 0
        self.identity = Identity()
        self.tools = AsyncMock()
        access = SharedAccess(SETTINGS, transport=httpx.MockTransport(self.identity.respond),
                              clock=lambda: self.clock)
        self.app = create_app(access=access, tools=self.tools)
        self.client = await self.enterAsyncContext(browser(self.app))

    def review(self):
        self.wall = 1000
        access = SharedAccess(replace(SETTINGS, review_until=1000 + 86400),
                              transport=httpx.MockTransport(self.identity.respond),
                              wall_clock=lambda: self.wall, clock=lambda: self.clock)
        return access, create_app(access=access, tools=self.tools)

    async def test_review_ends_for_all_three_roles(self):
        access, app = self.review()
        clients = [await self.enterAsyncContext(browser(app)) for _ in IDS]
        for uid, client in zip(IDS, clients):
            r = await self.identity.login(client, uid)
            self.assertEqual(r.status_code, 303)
            self.assertIn("Max-Age=86400", str(r.headers.get_list("set-cookie")))
        self.clock = 86340
        self.wall += 86340
        for client, role in zip(clients, ROLES):
            self.assertEqual((await client.get(ME)).json(), {"my_role": role})
        again = await self.identity.login(clients[0], 1)
        self.assertIn("Max-Age=60;", str(again.headers.get_list("set-cookie")))
        pending = await self.identity.begin(clients[1], "late", 2)
        calls = self.identity.calls
        self.clock += 60
        self.wall -= 600
        for client in clients:
            for path in (ME, "/", "/auth/login", "/chat", RUNS):
                self.assertEqual((await client.get(path)).status_code, 401)
            self.assertNotIn(SESSION, client.cookies)
        r = await clients[1].get("/auth/callback", params=pending)
        self.assertEqual((r.status_code, self.identity.calls), (401, calls))
        self.assertFalse(access.sessions or access.pending)
        self.tools.call.assert_not_awaited()

    async def test_review_expires_during_callback(self):
        access, app = self.review()
        async def finish_late(*args):
            self.wall += 86400
            return "head"
        async with browser(app) as client:
            with patch.object(access, "identify", finish_late):
                self.assertEqual((await self.identity.login(client, 1)).status_code, 401)
            self.assertNotIn(SESSION, client.cookies)
            self.assertFalse(access.sessions or access.pending)
            self.wall -= 100
            self.assertEqual((await client.get("/auth/login")).status_code, 401)
            self.tools.call.assert_not_awaited()

    async def test_anonymous_and_fixed_host(self):
        for path in (ME, RUNS, "/index.html", "/s32-app.js", "/docs", "/openapi.json",
                     "/chat/chat.js", "/api/v2/scenarios", RUNS + "/x/chat"):
            r = await self.client.get(path, headers={"X-Role": "head"})
            self.assertEqual((r.status_code, r.json()), (401, {"detail": "unauthenticated"}))
            self.assertEqual(r.headers["cache-control"], "no-store")
        self.assertEqual((await self.client.post(RUNS)).status_code, 401)
        r = await self.client.get("/auth/login", headers={"Host": "wrong.example"})
        self.assertEqual(r.status_code, 403)
        self.tools.call.assert_not_awaited()

    async def test_link_pkce_cookie_and_one_use(self):
        run = str(uuid4())
        entry = await self.client.get("/?run=" + run + "&next=//elsewhere.example")
        self.assertEqual(entry.headers["location"], "/auth/login?run=" + run)
        q = await self.identity.begin(self.client, "valid", 1, entry.headers["location"])
        handle = self.client.cookies[LOGIN]
        async with browser(self.app) as other:
            self.assertEqual((await other.get("/auth/callback", params=q)).status_code, 403)
        r = await self.client.get("/auth/callback", params=q)
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/?run=" + run))
        header = next(h.lower() for h in r.headers.get_list("set-cookie") if h.startswith(SESSION))
        for part in ("secure", "httponly", "samesite=lax", "path=/"):
            self.assertIn(part, header)
        self.assertNotIn("domain=", header)
        self.assertNotIn("fake-", header)
        self.assertEqual(r.headers["referrer-policy"], "no-referrer")
        replay = await self.client.get("/auth/callback", params=q, headers={"Cookie": LOGIN+"="+handle})
        self.assertEqual((replay.status_code, self.identity.calls), (403, 2))

    async def test_invalid_state_expiry_duplicates_and_denial(self):
        for change in ("wrong", "expired", "error", "duplicate"):
            q = await self.identity.begin(self.client, change, 1)
            if change == "wrong":
                q["state"] = "incorrect"
            if change == "expired":
                self.clock += LOGIN_TTL
            if change == "error":
                q["error"] = "access_denied"
            if change == "duplicate":
                q["code"] = ["one", "two"]
            self.assertEqual((await self.client.get("/auth/callback", params=q)).status_code, 403)
        self.assertEqual(self.identity.calls, 0)
        for uid in (4, "1", True, None):
            r = await self.identity.login(self.client, uid)
            self.assertEqual((r.status_code, r.json()), (403, {"detail": "forbidden"}))
            self.assertNotIn(SESSION, self.client.cookies)
        for code, status in (("denied", 403), ("outage", 503), ("redirect", 503)):
            r = await self.identity.login(self.client, 1, code=code)
            self.assertEqual(r.status_code, status)
            self.assertNotIn("synthetic", r.text)
            self.assertNotIn(SESSION, self.client.cookies)

    async def test_switch_to_unknown_account_revokes_old_access(self):
        await self.identity.login(self.client, 1)
        self.assertEqual((await self.client.get(ME)).status_code, 200)
        self.assertEqual((await self.identity.login(self.client, 4)).status_code, 403)
        self.assertEqual((await self.client.get(ME)).status_code, 401)

    async def test_concurrent_sessions_role_is_server_owned(self):
        clients = [await self.enterAsyncContext(browser(self.app)) for _ in IDS]
        run = str(uuid4())
        responses = await asyncio.gather(*(
            self.identity.login(c, i, "/auth/login?page=chat&run=" + run) for c, i in zip(clients, IDS)))
        self.assertEqual([r.headers["location"] for r in responses],
                         ["/chat?run=" + run, "/?run=" + run, "/?run=" + run])
        self.assertEqual(len({c.cookies[SESSION] for c in clients}), 3)
        for _ in range(3):
            values = await asyncio.gather(*(c.get(ME+"?role=head", headers={"X-Role": "head"})
                                            for c in clients))
            self.assertEqual([r.json() for r in values], [{"my_role": role} for role in ROLES])
        r = await self.identity.login(self.client, 1, "/auth/login?next=https://elsewhere.example&run=bad")
        self.assertEqual(r.headers["location"], "/")

    async def test_forbidden_before_calling_mcp(self):
        path = RUNS + "/" + str(uuid4())
        for uid in (2, 3):
            await self.identity.login(self.client, uid)
            for method, url in [
                ("GET", "/chat"), ("GET", "/chat/chat.css"), ("GET", "/chat/chat.js"),
                ("POST", RUNS), ("GET", path+"/manual"), ("PUT", path+"/manual"),
                ("POST", path+"/manual/preview"), ("POST", path+"/manual/finalize"),
                ("GET", path+"/chat"), ("POST", path+"/chat/messages"), ("POST", path+"/turns"),
            ]:
                r = await self.client.request(method, url+"?role=head", headers={"Origin": SITE,
                                              "X-Role": "head"}, json={"actor_role": "head"})
                self.assertEqual((r.status_code, r.json()), (403, {"detail": "forbidden"}))
        await self.identity.login(self.client, 1)
        r = await self.client.put(path+"/recommendation", headers={"Origin": SITE},
                                  json={"role": "research"})
        self.assertEqual(r.status_code, 403)
        self.tools.call.assert_not_awaited()

    async def test_csrf_logout_rotation_and_expiration(self):
        await self.identity.login(self.client, 1)
        before = self.client.cookies[SESSION]
        await self.identity.login(self.client, 2)
        current = self.client.cookies[SESSION]
        self.assertNotEqual(before, current)
        for headers in ({}, {"Origin": "null"}, {"Origin": "https://other.example"},
                        [("Origin", SITE), ("Origin", SITE)]):
            for path in (LOGOUT, RUNS):
                self.assertEqual((await self.client.post(path, headers=headers)).status_code, 403)
        self.assertEqual((await self.client.get(ME)).json(), {"my_role": "education"})
        self.assertEqual((await self.client.post(LOGOUT, headers={"Origin": SITE})).status_code, 204)
        self.assertNotIn(SESSION, self.client.cookies)
        for token in (before, current):
            r = await self.client.get(ME, headers={"Cookie": SESSION+"="+token})
            self.assertEqual(r.status_code, 401)
        await self.identity.login(self.client, 1)
        self.clock += SESSION_TTL
        self.assertEqual((await self.client.get(ME)).status_code, 401)
        self.tools.call.assert_not_awaited()
