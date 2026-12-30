"""MCP regressions for T37 and T55; synthetic data only."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_mcp_s2 import call, proposals

ROOT = Path(__file__).resolve().parents[2]


class S61DialogueTests(unittest.IsolatedAsyncioTestCase):
    async def test_precedence_and_replay(self):
        with tempfile.TemporaryDirectory(prefix="department-s61-") as tmp:
            params = StdioServerParameters(command=sys.executable,
                args=["-m","mcp_db.server"],cwd=str(ROOT),
                env={**os.environ,"DEPARTMENT_PG_HOME":str(Path(tmp)/"cluster")})
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    async def reject(name,args,code):
                        r = await session.call_tool(name,args)
                        self.assertFalse(r.isError)
                        self.assertEqual(r.structuredContent,{"ok":False,"error":code})
                    scenario = (await call(session,"get_scenario",{"scenario_id":"week-01"}))["scenario"]
                    run = (await call(session,"create_run",{"scenario_id":"week-01","rules_version":"2.0",
                        "proposals":proposals(scenario),"actor_role":"head"}))["run"]
                    head = {"run_id":run["run_id"],"actor_role":"head"}
                    draft = (await call(session,"save_manual_draft",{**head,"expected_revision":0,
                        "expected_draft_revision":0,"source":"blank","assignments":[]}))["draft"]
                    args = {**head,"expected_revision":0,"expected_draft_revision":0,"source":"blank"}
                    a = {"task_id":"C1","staff_id":"P1","window":0}
                    await reject("save_manual_draft",{**args,"assignments":[{**a,"window":-1}]},"invalid_input")
                    await reject("save_manual_draft",{**args,"assignments":[a]},"stale_draft")
                    await reject("save_manual_draft",{**args,"expected_draft_revision":1,"assignments":[a]},"invalid_window")
                    await reject("save_manual_draft",{**args,"actor_role":"research","assignments":[a]},"forbidden")
                    self.assertEqual((await call(session,"get_manual_draft",head))["draft"],draft)
                    d = (await call(session,"get_dialogue",head))["dialogue"]
                    state = {k:d[k] for k in ("negotiation","working_plan","pending")}
                    reply = {"author":"P1","recipient":"head","text":"Контрольна відповідь","kind":"answer","offer_id":None}
                    turn = {**head,"expected_revision":0,"turn_id":"legacy","input":{"recipient":"P1","text":"Питання"},
                            "replies":[reply],"dialogue_state":state,"candidate":None}
                    old = (await call(session,"append_turn",turn))["dialogue"]
                    self.assertIsNone(old["messages"][-1]["source"])
                    turn = {**turn,"turn_id":"new","expected_revision":1,"replies":[{**reply,"source":"rules"}]}
                    saved = (await call(session,"append_turn",turn))["dialogue"]
                    self.assertEqual(saved["revision"],2)
                    self.assertEqual(saved["messages"][-1]["source"],"rules")
                    self.assertEqual(len(saved["messages"]),4)
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    self.assertEqual((await call(session,"get_dialogue",head))["dialogue"],saved)
                    self.assertEqual((await call(session,"append_turn",turn))["dialogue"],saved)
                    r = await session.call_tool("append_turn",{**turn,"input":{"recipient":"P1","text":"Інший текст"}})
                    self.assertEqual(r.structuredContent,{"ok":False,"error":"duplicate_turn"})
