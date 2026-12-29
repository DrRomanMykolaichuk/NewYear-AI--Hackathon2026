"""MCP-side access checks; real OAuth sessions are tested by agents."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_mcp_s2 import call, proposals

ROOT = Path(__file__).resolve().parents[2]


class AccessIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_role_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="department-access-") as tmp:
            params = StdioServerParameters(command=sys.executable,args=["-m","mcp_db.server"],
                cwd=str(ROOT),env={**os.environ,"DEPARTMENT_PG_HOME":str(Path(tmp)/"cluster")})
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    async def reject(name,args,code):
                        r = await session.call_tool(name,args)
                        self.assertFalse(r.isError)
                        self.assertEqual(r.structuredContent,{"ok":False,"error":code})
                    s = (await call(session,"get_scenario",{"scenario_id":"week-01"}))["scenario"]
                    create = {"scenario_id":"week-01","rules_version":"2.0","proposals":proposals(s),"actor_role":"head"}
                    for role in ("education","research","unknown"):
                        await reject("create_run",{**create,"actor_role":role},"forbidden")
                    hidden = (await call(session,"create_run",{**create,"mode":"human_first"}))["run"]
                    h = {"run_id":hidden["run_id"],"expected_revision":0,"plan_id":"A","reason":"Test"}
                    await reject("save_recommendation",{**h,"actor_role":"education"},"manual_required")
                    await reject("commit_turn",{**h,"actor_role":"head"},"manual_required")
                    run = (await call(session,"create_run",create))["run"]
                    rid = run["run_id"]
                    base = {"run_id":rid,"expected_revision":0,"plan_id":"A","reason":"Test"}
                    for role in ("education","research","unknown"):
                        await reject("get_manual_draft",{"run_id":rid,"actor_role":role},"forbidden")
                        await reject("get_dialogue",{"run_id":rid,"actor_role":role},"forbidden")
                        await reject("commit_turn",{**base,"actor_role":role},"forbidden")
                    await reject("save_recommendation",{**base,"actor_role":"head"},"forbidden")
                    await reject("save_recommendation",{**base,"actor_role":"education","plan_id":"D"},"unknown_plan")
                    first = (await call(session,"save_recommendation",{**base,"actor_role":"education"}))["run"]
                    self.assertEqual(first["revision"],1)
                    await reject("save_recommendation",{**base,"actor_role":"research"},"stale_revision")
                    second = (await call(session,"save_recommendation",{**base,"actor_role":"research","expected_revision":1,"plan_id":"B"}))["run"]
                    third = (await call(session,"save_recommendation",{**base,"actor_role":"education","expected_revision":2,"plan_id":"B"}))["run"]
                    self.assertEqual(third["revision"],3)
                    self.assertEqual(len(third["recommendations"]),2)
                    self.assertEqual(next(x for x in third["recommendations"] if x["role"]=="research"),
                                     next(x for x in second["recommendations"] if x["role"]=="research"))
                    approved = (await call(session,"commit_turn",{**base,"actor_role":"head","expected_revision":3}))["run"]
                    self.assertEqual((approved["status"],approved["revision"]),("approved",4))
                    self.assertEqual(approved["result"]["plan_id"],"A")
                    await reject("commit_turn",{**base,"actor_role":"head","expected_revision":4},"finished")
                    await reject("save_recommendation",{**base,"actor_role":"education","expected_revision":4},"finished")
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    self.assertEqual((await call(session,"get_run",{"run_id":rid}))["run"],approved)
