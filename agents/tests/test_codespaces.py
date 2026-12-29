"""S5 proxy tests. No real accounts, network, or database."""

import os
import unittest
from dataclasses import replace
from unittest.mock import patch

import httpx

from agents.codespaces import ingress, main
from agents.shared import SharedAccess, create_app
from agents.tests.test_shared import Identity, LOGOUT, ME, RUNS, SETTINGS, SITE

PROXY = {"host": "localhost:8000", "x-forwarded-host": "lab.example", "x-forwarded-proto": "https"}
FETCH = {"origin": "http://localhost:8000", "sec-fetch-mode": "cors",
         "sec-fetch-dest": "empty", "sec-fetch-site": "same-origin"}


class Forwarder(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.identity = Identity()
        access = SharedAccess(SETTINGS, transport=httpx.MockTransport(self.identity.respond))
        self.app = create_app(access=access)
        self.proxy = ingress(self.app, SITE)
        self.client = await self.open_client(self.proxy)

    async def open_client(self, app, peer="127.0.0.1"):
        transport = httpx.ASGITransport(app=app, client=(peer, 4040))
        return await self.enterAsyncContext(httpx.AsyncClient(
            transport=transport, base_url=SITE, headers=PROXY))

    async def test_direct_server_still_rejects_local_host(self):
        direct = await self.open_client(self.app)
        self.assertEqual((await direct.get("/auth/login")).status_code, 403)
        self.assertEqual((await self.client.get(ME)).status_code, 401)

    async def test_only_one_expected_proxy(self):
        foreign = await self.open_client(self.proxy, "192.0.2.11")
        self.assertEqual((await foreign.get("/auth/login")).status_code, 403)
        for key, value in PROXY.items():
            for bad in ([], [(key, "foreign.example")], [(key, value)] * 2):
                with self.subTest(key=key, bad=bad):
                    req = self.client.build_request("GET", "/auth/login")
                    del req.headers[key]
                    req.headers = httpx.Headers([*req.headers.multi_items(), *bad])
                    self.assertEqual((await self.client.send(req)).status_code, 403)

    async def test_denied_writes_do_not_close_session(self):
        self.assertEqual((await self.identity.login(self.client, 1)).status_code, 303)
        for key, value in (
            ("origin", "null"), ("origin", "https://foreign.example"),
            ("origin", "http://localhost:8001"), ("sec-fetch-site", "same-site"),
            ("sec-fetch-mode", "navigate"), ("sec-fetch-dest", "document"),
            ("x-forwarded-origin", "https://foreign.example"),
            ("x-original-origin", "https://foreign.example"),
        ):
            with self.subTest(key=key):
                headers = {**FETCH, key: value}
                self.assertEqual((await self.client.post(LOGOUT, headers=headers)).status_code, 403)
        for key in FETCH:
            partial = [(k, v) for k, v in FETCH.items() if k != key]
            duplicate = [*FETCH.items(), (key, FETCH[key])]
            for bad in (partial, duplicate):
                self.assertEqual((await self.client.post(LOGOUT, headers=bad)).status_code, 403)
        for path in (RUNS, LOGOUT):
            r = await self.client.post(path, content=b"invalid", headers=FETCH)
            self.assertEqual(r.status_code, 403)
        self.assertEqual((await self.client.get(ME)).json(), {"my_role": "head"})
        self.assertEqual((await self.client.post(LOGOUT, headers=FETCH)).status_code, 204)
        self.assertEqual((await self.client.get(ME)).status_code, 401)

    async def test_same_origin_never_grants_a_role(self):
        for uid, expected in ((1, 422), (2, 403), (3, 403)):
            client = await self.open_client(self.proxy)
            self.assertEqual((await self.identity.login(client, uid)).status_code, 303)
            for origin in (SITE, "http://localhost:8000", "https://localhost:8000"):
                # Invalid payload reaches validation only for the authenticated head.
                r = await client.post(RUNS, headers={**FETCH, "origin": origin}, json={})
                self.assertEqual(r.status_code, expected)
            self.assertEqual((await client.post(LOGOUT, headers={"origin": SITE})).status_code, 204)

    async def test_deployment_pins_site_and_listener(self):
        conf = replace(SETTINGS, origin="https://example-8000.app.github.dev")
        with (patch("agents.codespaces.Settings.read", return_value=conf),
              patch("agents.codespaces.uvicorn.run") as start,
              patch.dict(os.environ, {}, clear=True)):
            for name in ("", "other", "example.invalid"):
                os.environ["CODESPACE_NAME"] = name
                with self.assertRaises(ValueError):
                    main()
            start.assert_not_called()
            os.environ["CODESPACE_NAME"] = "example"
            main()
            self.assertEqual(start.call_args.kwargs, dict(
                host="127.0.0.1", port=8000, workers=1, access_log=False,
                proxy_headers=False, ws="none"))
