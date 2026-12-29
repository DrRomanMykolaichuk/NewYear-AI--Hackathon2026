"""Private S5 entry point behind the Codespaces port forwarder on 8000."""

import os
import re

import uvicorn
from starlette.datastructures import Headers
from starlette.responses import Response

from .shared import Settings, from_env


def _browser_write(headers, scope):
    """Only the board and chat's same-origin JSON requests or empty logout."""
    if (headers.getlist("sec-fetch-site") != ["same-origin"]
            or headers.getlist("sec-fetch-mode") not in (["cors"], ["same-origin"])
            or headers.getlist("sec-fetch-dest") != ["empty"]):
        return False
    if scope["path"] == "/api/v2/logout":
        return scope["method"] == "POST" and headers.getlist("content-length") == ["0"]
    return (scope["method"] in ("POST", "PUT") and scope["path"].startswith("/api/v2/")
            and headers.getlist("content-type") == ["application/json"])


def ingress(app, origin):
    """Trust one fixed local proxy hop. Never derive the public URL from a request."""
    public = origin.removeprefix("https://")

    async def server(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)

        def denied():
            return Response(status_code=403, headers={"Cache-Control": "no-store"})(scope, receive, send)

        h = Headers(scope=scope)
        if (not scope.get("client") or scope["client"][0] != "127.0.0.1"
                or h.getlist("host") != ["localhost:8000"]
                or h.getlist("x-forwarded-host") != [public]
                or h.getlist("x-forwarded-proto") != ["https"]):
            return await denied()

        replacements = {b"host": public.encode("ascii")}
        if scope["method"] not in ("GET", "HEAD"):
            if (any(h.getlist(k) not in ([], [origin]) for k in
                    ("x-original-origin", "x-forwarded-origin"))
                    or h.getlist("sec-fetch-site") not in ([], ["same-origin"])):
                return await denied()
            # A proxy can substitute its own loopback origin on browser fetches.
            # Missing, null, foreign and ambiguous origins must never be repaired.
            if h.getlist("origin") in (["http://localhost:8000"], ["https://localhost:8000"]):
                if not _browser_write(h, scope):
                    return await denied()
                replacements[b"origin"] = origin.encode("ascii")
            elif h.getlist("origin") != [origin]:
                return await denied()

        headers = [(k, replacements.get(k, v)) for k, v in scope["headers"]]
        return await app(dict(scope, headers=headers, scheme="https"), receive, send)

    return server


def main():
    origin = Settings.read().origin
    name = os.environ.get("CODESPACE_NAME", "")
    if not re.fullmatch("[a-z0-9-]+", name) or origin != f"https://{name}-8000.app.github.dev":
        raise ValueError("Expected the current Codespace HTTPS origin for port 8000")
    uvicorn.run(ingress(from_env(), origin), host="127.0.0.1", port=8000,
                workers=1, access_log=False, proxy_headers=False, ws="none")


if __name__ == "__main__":
    main()
