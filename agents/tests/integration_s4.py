"""S4 через HTTP → stdio → ізольований PostgreSQL. Потрібен модуль даних S4."""

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from agents.gateway import StdioTools, ToolError, server_parameters
from agents.tests.test_api import RUNS, browser


def message(text, revision, recipient="all"):
    return dict(expected_revision=revision, recipient=recipient, text=text, turn_id=str(uuid4()))


class ChatIntegration(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(prefix="agents-s4-")
        self.addCleanup(home.cleanup)
        params = server_parameters()
        params.env["DEPARTMENT_PG_HOME"] = str(Path(home.name) / "private-pg")
        self.pg_home = Path(params.env["DEPARTMENT_PG_HOME"])
        self.tools = StdioTools(params, timeout=60)
        provider = patch.dict(os.environ, AGENTS_CHAT_PROVIDER="rules")
        provider.start()
        self.addCleanup(provider.stop)

    async def start(self, c, sid="grant-01", mode="standard"):
        r = await c.post(RUNS, json=dict(scenario_id=sid, mode=mode))
        self.assertEqual(r.status_code, 201, r.text[:100])
        return RUNS + "/" + r.json()["run_id"]

    async def send(self, c, path, data):
        r = await c.post(path+"/chat/messages", json=data)
        self.assertEqual(r.status_code, 200, r.text[:100])
        self.assertEqual(r.headers["cache-control"], "no-store")
        result = r.json()
        self.assertEqual(result["revision"], data["expected_revision"]+1)
        self.assertEqual(result, (await c.get(path+"/chat")).json())
        return result

    async def test_t08_access_recovery_and_duplicate(self):
        async with browser(self.tools) as c:
            path = await self.start(c, "week-01")
            rid = path.rsplit("/", 1)[1]
            page = "/chat?run=" + rid
            r = await c.get(page)
            self.assertEqual(r.status_code, 200)
            self.assertIn("/?run="+rid, r.text)
            self.assertIn('href="/assets/meeting-room.css"', r.text)
            self.assertIn('src="/assets/meeting-room.js"', r.text)
            self.assertLess(r.text.index("/assets/meeting-room.js"), r.text.index("/chat/chat.js"))
            for ext in ("css", "js"):
                self.assertEqual((await c.get("/chat/chat."+ext+"?run="+rid)).status_code, 200)
            body = message("Чому не вистачило годин на R3?", 0, "P4")
            for extra in ({"role":"head"}, {"expected_revision":-1}, {"recipient":"P6"},
                          {"text":" "}, {"text":"т"*1001}, {"candidate":{}}):
                self.assertEqual((await c.post(path+"/chat/messages", json=body | extra)).status_code, 422)
            d = await self.send(c, path, body)
            self.assertEqual(d["messages"][1]["author"], "P4")
            await self.tools.close()
            self.assertEqual((await c.get(path+"/chat")).json(), d)
            final = await self.send(c, path, message("А як у вас з R3?", 1, "P5"))
            self.assertEqual(final["messages"][-1]["author"], "P5")
            self.assertEqual((await c.post(path+"/chat/messages", json=body)).json(), final)
            for extra in ({"recipient":"P1"}, {"text":"Зміна"}):
                r = await c.post(path+"/chat/messages", json=body | extra)
                self.assertEqual((r.status_code,r.json()["detail"]), (409,"duplicate_turn"))
            self.assertNotIn(body["text"], (await c.get(path)).text)
        for role in ("education", "research"):
            async with browser(self.tools, role) as c:
                for url in (page, path+"/chat", "/chat/chat.js?run="+rid):
                    self.assertEqual((await c.get(url)).status_code, 403)
                self.assertEqual((await c.post(path+"/chat/messages", json=body)).status_code, 403)

    async def test_t09_t10_hidden_then_fixed_and_immutable(self):
        async with browser(self.tools) as c:
            for first, second, expected in [(True,True,6), (True,False,5), (False,False,None)]:
                path = await self.start(c, mode="human_first")
                page = "/chat?run=" + path.rsplit("/", 1)[1]
                for resp in [await c.get(page), await c.get(path+"/chat"),
                             await c.post(path+"/chat/messages", json=message("Обираю A",0))]:
                    self.assertEqual((resp.status_code,resp.json()["detail"]), (409,"manual_required"))
                access = dict(run_id=path.rsplit("/", 1)[1], actor_role="head")
                with self.assertRaisesRegex(ToolError, "manual_required"):
                    await self.tools.call("get_dialogue", "dialogue", **access)
                with self.assertRaisesRegex(ToolError, "manual_required"):
                    await self.tools.call("append_turn", "dialogue", **access,
                                          expected_revision=0, turn_id=str(uuid4()),
                                          input={"recipient":"all", "text":"Обираю A"},
                                          replies=[], dialogue_state={}, candidate=None)
                versions = dict(expected_revision=0, expected_draft_revision=0)
                save = await c.put(path+"/manual", json=dict(**versions, source="blank",
                                   assignments=[dict(task_id="G1",staff_id="P1",window=1)]))
                self.assertEqual(save.status_code, 200)
                versions["expected_draft_revision"] = 1
                fixed = (await c.post(path+"/manual/finalize", json=versions)).json()
                self.assertEqual((await c.get(page)).status_code, 200)
                for rev, text in enumerate([
                    "Беремо за основу A. Чому грант не встигає?", "Чи вистачить часу на E1?",
                    "Погоджую U1" if first else "Відхиляю U1", "Запропонуйте варіант для G3",
                    "Погоджую U2" if second else "Відхиляю U2",
                ], 1):
                    d = await self.send(c, path, message(text, rev, "P2" if rev == 2 else "all"))
                    if rev == 3 and first:
                        self.assertEqual([(m["author"], m["kind"], m["offer_id"])
                                          for m in d["messages"][-2:]],
                                         [("head", "accept", "U1"), ("coordinator", "agreement", "U1")])
                    board = (await c.get(path)).json()
                    self.assertEqual(board["proposals"], fixed["proposals"])
                    self.assertEqual(board["negotiation"], d["negotiation"])
                    self.assertNotIn("messages", board)
                last = message("Завершую переговори", 6)
                d = await self.send(c, path, last)
                self.assertEqual((await c.post(path+"/chat/messages", json=last)).json(), d)
                resp = await c.post(path+"/chat/messages", json=message("Приймаю U1",7))
                self.assertEqual(resp.status_code, 409)
                after = (await c.get(path)).json()
                self.assertEqual((after["status"],after["result"],after["revision"]), ("open",None,7))
                self.assertEqual(after["proposals"][:3], fixed["proposals"])
                if expected:
                    plan = after["proposals"][3]
                    self.assertEqual(plan["plan_id"], "C")
                    m = plan["metrics"]
                    self.assertEqual((m["priority_ontime"],m["spent"],m["grant_ready"]), (expected,12,second))
                    if second:
                        self.assertAlmostEqual(m["spread_pp"], 100/3)
                    self.assertEqual(m["late"], [] if second else ["G3"])
                else:
                    self.assertEqual(len(after["proposals"]), 3)

    async def test_t11_t12_two_tabs_and_course(self):
        async with browser(self.tools) as c:
            path = await self.start(c,"course-01")
            url = path+"/chat/messages"
            parallel = await asyncio.gather(*[
                c.post(url, json=message("Обираю B. Як прискорити N1 без затримки S1?",0,"P2"))
                for _ in range(2)])
            self.assertEqual(sorted(r.status_code for r in parallel), [200,409])
            self.assertEqual(next(r.json()["detail"] for r in parallel if r.status_code == 409),
                             "stale_revision")
            await self.send(c,path,message("Чи не порушимо строк S3?",1,"P1"))
            await self.send(c,path,message("Приймаю U1",2))
            await self.send(c,path,message("Закінчую обговорення",3))
            board = (await c.get(path)).json()
            self.assertEqual([p["plan_id"] for p in board["proposals"]], ["A","B","C"])
            m = board["proposals"][-1]["metrics"]
            self.assertEqual((m["priority_ontime"],m["spent"],m["spread_pp"]), (6,14,50))

    async def test_t11_early_deadline(self):
        # Окремий тимчасовий кластер. Змінюємо тільки синтетичні дані до старту MCP.
        from mcp_db.cluster import DATABASE, running_cluster
        from mcp_db.database import Store

        with running_cluster(self.pg_home) as pg:
            Store(pg).initialize()
            with pg.connect(DATABASE) as conn:
                changed = conn.execute("UPDATE tasks SET due=1 WHERE scenario_id='course-01' AND id='S3'")
                self.assertEqual(changed.rowcount, 1)
        async with browser(self.tools) as c:
            path = await self.start(c, "course-01")
            before = (await c.get(path)).json()
            d = await self.send(c, path, message("Обираю B. Як прискорити N1 без затримки S1?", 0, "P2"))
            self.assertIsNone(d["pending"])
            self.assertEqual(d["messages"][-1]["kind"], "reject")
            self.assertIn("S3", d["messages"][-1]["text"])
            await self.send(c, path, message("Приймаю U1", 1))
            end = await self.send(c, path, message("Завершую переговори", 2))
            self.assertEqual(end["negotiation"]["status"], "no_agreement")
            self.assertEqual((await c.get(path)).json()["proposals"], before["proposals"])

    async def test_t12_superseded_offer_and_base_lock(self):
        async with browser(self.tools) as c:
            path = await self.start(c)
            start = await self.send(c, path, message("Обираю A", 0))
            same = await self.send(c, path, message("Обираю B", 1))
            self.assertEqual(same["messages"][-1]["kind"], "clarify")
            await self.send(c, path, message("Передайте E1 колезі P2", 2))
            await self.send(c, path, message("Передайте E3 колезі P3", 3))
            await self.tools.close()
            for rev, text in enumerate(("Приймаю U1", "Добре"), 4):
                d = await self.send(c, path, message(text, rev))
                self.assertEqual(d["pending"]["offer_id"], "U2")
                self.assertEqual(d["working_plan"], start["working_plan"])
                self.assertEqual(d["negotiation"]["accepted_count"], 0)
