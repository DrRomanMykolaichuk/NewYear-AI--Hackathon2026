"""Три окремі cookie-сесії, тестова ідентифікація, справжні MCP і PostgreSQL."""

import asyncio
import tempfile
import unittest
from pathlib import Path

import httpx

from agents.app import create_app
from agents.gateway import StdioTools, server_parameters
from agents.shared import SharedAccess
from agents.tests.integration_s32 import edit, task, versions
from agents.tests.integration_s4 import message
from agents.tests.test_shared import (
    IDS, LOGOUT, ROLES, RUNS, SETTINGS, SITE, Identity, browser,
)


class Sessions:
    async def asyncSetUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory(prefix="agents-s5-"))
        params = server_parameters()
        params.env["DEPARTMENT_PG_HOME"] = str(Path(home) / "pg")
        tools = StdioTools(params, timeout=60)
        self.tools = tools
        self.now = 0
        identity = Identity()
        access = SharedAccess(SETTINGS, clock=lambda: self.now,
                              transport=httpx.MockTransport(identity.respond))
        app = create_app(access=access, tools=tools)
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.clients = [await self.enterAsyncContext(browser(app)) for _ in IDS]
        self.head, self.education, self.research = self.clients
        for client, uid in zip(self.clients, IDS):
            self.assertEqual((await identity.login(client, uid)).status_code, 303)
            client.headers["Origin"] = SITE

    async def read_together(self, path):
        replies = await asyncio.gather(*(c.get(path) for c in self.clients))
        for reply in replies:
            self.assertEqual(reply.status_code, 200)
        rows = [r.json() for r in replies]
        self.assertEqual([row.pop("my_role") for row in rows], list(ROLES))
        for row in rows:
            row.pop("active_roles")
            self.assertEqual(row["run_id"], path.split("/")[-1])
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(rows[0], rows[2])
        return rows[0]


class ThreeSessions(Sessions, unittest.IsolatedAsyncioTestCase):
    async def test_shared_manual_chat_and_visibility(self):
        data = {"scenario_id": "grant-01", "mode": "human_first"}
        for client in self.clients[1:]:
            self.assertEqual((await client.post(RUNS, json=data)).status_code, 403)
        invalid = await self.head.post(RUNS, json={**data, "actor_role": "head"})
        self.assertEqual(invalid.status_code, 422)
        created = await self.head.post(RUNS, json=data)
        self.assertEqual(created.status_code, 201)
        run_id = created.json()["run_id"]
        path = RUNS + "/" + run_id
        page = "/chat?run=" + run_id
        before = await self.read_together(path)
        self.assertEqual(before["proposals"], [])
        self.assertFalse(before["plans_visible"])
        for url in (page, path+"/chat"):
            locked = await self.head.get(url)
            self.assertEqual((locked.status_code, locked.json()["detail"]), (409, "manual_required"))
        update = versions(0) | edit([task("G1", "P1")])
        self.assertEqual((await self.head.put(path+"/manual", json=update)).status_code, 200)
        for client in self.clients[1:]:
            for url in (page, path+"/chat", path+"/manual"):
                self.assertEqual((await client.get(url)).status_code, 403)
            self.assertEqual((await client.put(path+"/manual", json=update)).status_code, 403)
            result = await client.post(path+"/manual/finalize", json=versions(1))
            self.assertEqual(result.status_code, 403)
        self.assertEqual(before, await self.read_together(path))
        fixed = await self.head.post(path+"/manual/finalize", json=versions(1))
        self.assertEqual(fixed.status_code, 200)
        board = await self.read_together(path)
        self.assertEqual([p["plan_id"] for p in board["proposals"]], ["A", "B", "D"])
        self.assertEqual((await self.head.get(page)).status_code, 200)
        synthetic = message("Чому грант не встигає за планом A?", 1)
        chat = await self.head.post(path+"/chat/messages", json=synthetic)
        self.assertEqual(chat.status_code, 200)
        self.assertEqual(chat.headers["X-Chat-Provider"], "rules")
        for client in self.clients[1:]:
            self.assertEqual((await client.get(path+"/chat")).status_code, 403)
            self.assertEqual((await client.post(path+"/chat/messages", json=synthetic)).status_code, 403)
            self.assertNotIn(synthetic["text"], (await client.get(path)).text)
        after = await self.read_together(path)
        self.assertEqual(after["proposals"], board["proposals"])
        self.assertEqual(after["revision"], 2)

    async def test_presence_is_per_run_and_logout_is_local(self):
        async def create():
            r = await self.head.post(RUNS, json={"scenario_id": "week-01"})
            self.assertEqual(r.status_code, 201)
            return RUNS + "/" + r.json()["run_id"]

        async def active(client, path):
            return (await client.get(path)).json()["active_roles"]

        first, second = await create(), await create()
        self.assertEqual(await active(self.education, first), ["head", "education"])
        self.assertEqual(await active(self.research, first), list(ROLES))
        self.assertEqual(await active(self.head, second), ["head"])
        self.now += 9
        self.assertEqual(await active(self.education, first), list(ROLES))
        self.now += 1
        self.assertEqual(await active(self.research, first), ["education", "research"])
        self.assertEqual((await self.research.post(LOGOUT)).status_code, 204)
        self.assertEqual((await self.research.get(first)).status_code, 401)
        self.assertEqual(await active(self.head, first), ["head", "education"])
