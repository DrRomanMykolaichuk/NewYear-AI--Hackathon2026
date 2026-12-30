"""MCP recovery regression tests for ordinary practice (T33/T34 subset)."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_mcp_s2 import call, proposals

ROOT = Path(__file__).resolve().parents[2]


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_creation_recovery(self):
        with tempfile.TemporaryDirectory(prefix="department-recovery-") as tmp:
            params = StdioServerParameters(command=sys.executable,
                args=["-m", "mcp_db.server"], cwd=str(ROOT),
                env={**os.environ, "DEPARTMENT_PG_HOME":str(Path(tmp)/"cluster")})
            key = str(uuid4())
            lookup = {"creation_id":key, "actor_ref":"synthetic-head", "actor_role":"head"}
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    async def reject(name, args, code):
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.isError)
                        self.assertEqual(result.structuredContent, {"ok":False,"error":code})
                    await reject("get_creation", lookup, "not_found")
                    scenario = (await call(session,"get_scenario",{"scenario_id":"week-01"}))["scenario"]
                    plans = proposals(scenario)
                    args = {**lookup,"scenario_id":"week-01","rules_version":"2.0",
                            "proposals":plans,"mode":"human_first"}
                    results = await asyncio.gather(*(call(session,"create_run",args) for _ in range(2)))
                    run = results[0]["run"]
                    self.assertEqual(results[1]["run"],run)
                    self.assertFalse(run["plans_visible"])
                    await reject("create_run",{**args,"mode":"standard"},"creation_conflict")
                    await reject("get_creation",{**lookup,"actor_ref":"other-head"},"not_found")
                    await reject("get_creation",{**lookup,"actor_role":"research"},"forbidden")
                    head = {"run_id":run["run_id"],"actor_role":"head"}
                    draft = (await call(session,"save_manual_draft",{**head,"expected_revision":0,
                        "expected_draft_revision":0,"source":"blank","assignments":plans[0]["assignments"]}))["draft"]
                    candidate = {**plans[0],"plan_id":"D"}
                    fixed = (await call(session,"finalize_manual_plan",{**head,"expected_revision":0,
                        "expected_draft_revision":draft["draft_revision"],"candidate":candidate}))["run"]
                    self.assertEqual((await call(session,"create_run",args))["run"],fixed)
                    other = (await call(session,"create_run",{**args,"creation_id":str(uuid4())}))["run"]
                    self.assertNotEqual(other["run_id"],run["run_id"])
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    self.assertEqual((await call(session,"get_creation",lookup))["run"],fixed)
                    self.assertEqual((await call(session,"create_run",args))["run"],fixed)
