"""S3 MCP integration checks for T05–T07."""
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_db.validators import calculate_metrics
from test_mcp_s2 import call, proposals
from test_s3 import CASES

ROOT = Path(__file__).resolve().parents[2]


class S3Integration(unittest.IsolatedAsyncioTestCase):
    async def test_catalog_plans_and_rejections(self):
        with tempfile.TemporaryDirectory(prefix="department-s3-") as tmp:
            params = StdioServerParameters(command=sys.executable, args=["-m","mcp_db.server"],
                cwd=str(ROOT), env={**os.environ,"DEPARTMENT_PG_HOME":str(Path(tmp)/"cluster")})
            saved = []
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    catalog = (await call(session,"list_scenarios"))["scenarios"]
                    self.assertEqual([x["id"] for x in catalog],["course-01","grant-01","week-01"])
                    for sid in ("grant-01","course-01"):
                        scenario = (await call(session,"get_scenario",{"scenario_id":sid}))["scenario"]
                        expected = json.loads((ROOT/"mcp_db"/"data"/(sid+".json")).read_text(encoding="utf-8"))
                        self.assertEqual(scenario,expected)
                        plans = []
                        for _,pid,pairs,h,c,pa,po,g1,g2,spread in (x for x in CASES if x[0]==sid):
                            a = [{"task_id":t,"staff_id":p,"window":int(w)} for t,p,w in (x.split(":") for x in pairs.split())]
                            m = calculate_metrics(scenario,a)
                            self.assertEqual((m["spent"],m["priority_assigned"],m["priority_ontime"]),(c,pa,po))
                            plans.append({"plan_id":pid,"title":pid,"reason":"Reference","assignments":a,"metrics":m,"notes":[]})
                        run = (await call(session,"create_run",{"scenario_id":sid,"rules_version":"2.0","proposals":plans,"actor_role":"head"}))["run"]
                        self.assertEqual(run["scenario"],scenario)
                        self.assertEqual(run["proposals"],plans)
                        self.assertEqual(run["revision"],0)
                        saved.append(run)
                    week = (await call(session,"get_scenario",{"scenario_id":"week-01"}))["scenario"]
                    base = proposals(week)
                    def a(t,p,w=1):
                        return {"task_id":t,"staff_id":p,"window":w}
                    for code, assignments in [
                        ("duplicate_task",[a("C1","P1"),a("C1","P1")]),
                        ("ineligible",[a("C1","P5")]),
                        ("invalid_window",[a("C1","P1",2)]),
                        ("hours_exceeded",[a("R1","P1"),a("M1","P1")]),
                        ("budget_exceeded",[a("R1","P1"),a("R2","P2"),a("R3","P5"),a("C3","P3"),a("M2","P2")]),
                        ("metrics_mismatch",None),
                    ]:
                        bad = copy.deepcopy(base)
                        if assignments is None:
                            bad[0]["metrics"]["spent"] += 1
                        else:
                            bad[0]["assignments"] = assignments
                        result = await session.call_tool("create_run",{"scenario_id":"week-01","rules_version":"2.0","proposals":bad,"actor_role":"head"})
                        self.assertFalse(result.isError)
                        self.assertEqual(result.structuredContent,{"ok":False,"error":code})
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    for run in saved:
                        self.assertEqual((await call(session,"get_run",{"run_id":run["run_id"]}))["run"],run)
            # Inspect the stopped test cluster through its own manager.
            from mcp_db.cluster import running_cluster, DATABASE
            with running_cluster(Path(tmp)/"cluster") as pg:
                with pg.connect(DATABASE) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM runs").fetchone()[0],2)
                    self.assertEqual(conn.execute("SELECT count(*) FROM plans").fetchone()[0],4)
                    self.assertEqual(conn.execute("SELECT count(*) FROM dialogue").fetchone()[0],2)

if __name__ == "__main__":
    unittest.main()
