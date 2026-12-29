"""Manual board integration tests using an isolated PostgreSQL cluster."""
import asyncio
import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_db.validators import manual_metrics
from test_mcp_s2 import call, proposals
from test_s3 import CASES

ROOT = Path(__file__).resolve().parents[2]


def reference(scenario):
    if scenario["id"] == "week-01":
        return proposals(scenario)
    plans = []
    for sid, pid, pairs, *_ in CASES:
        if sid != scenario["id"]:
            continue
        a = [{"task_id":t,"staff_id":p,"window":int(w)}
             for t,p,w in (x.split(":") for x in pairs.split())]
        plans.append({"plan_id":pid,"title":pid,"reason":"Reference",
                      "assignments":a,"metrics":manual_metrics(scenario,a),"notes":[]})
    return plans


class ManualIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_manual_lifecycle(self):
        async def reject(session, name, args, code):
            result = await session.call_tool(name,args)
            self.assertFalse(result.isError)
            self.assertEqual(result.structuredContent,{"ok":False,"error":code})

        with tempfile.TemporaryDirectory(prefix="department-manual-") as tmp:
            params = StdioServerParameters(command=sys.executable,args=["-m","mcp_db.server"],
                cwd=str(ROOT),env={**os.environ,"DEPARTMENT_PG_HOME":str(Path(tmp)/"cluster")})
            saved = []
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    for sid in ("week-01","grant-01","course-01"):
                        scenario = (await call(session,"get_scenario",{"scenario_id":sid}))["scenario"]
                        plans = reference(scenario)
                        for mode in ("standard","human_first"):
                            run = (await call(session,"create_run",{"scenario_id":sid,"rules_version":"2.0",
                                "proposals":plans,"actor_role":"head","mode":mode}))["run"]
                            rid = run["run_id"]
                            self.assertEqual(run["plans_visible"],mode=="standard")
                            self.assertEqual(run["proposals"],plans if mode=="standard" else [])
                            head = {"run_id":rid,"actor_role":"head"}
                            for role in ("education","research"):
                                await reject(session,"get_manual_draft",{**head,"actor_role":role},"forbidden")
                            draft = (await call(session,"get_manual_draft",head))["draft"]
                            self.assertEqual((draft["revision"],draft["draft_revision"],draft["assignments"]),(0,0,[]))
                            args = {**head,"expected_revision":0,"expected_draft_revision":0}
                            await reject(session,"finalize_manual_plan",{**args,"candidate":{}},"empty_plan")
                            if mode=="human_first":
                                await reject(session,"save_manual_draft",{**args,"source":"A","assignments":[]},"manual_required")
                            empty = (await call(session,"save_manual_draft",{**args,"source":"blank","assignments":[]}))["draft"]
                            self.assertEqual((empty["revision"],empty["draft_revision"]),(0,1))
                            await reject(session,"save_manual_draft",{**args,"source":"blank","assignments":[]},"stale_draft")
                            a = plans[0]["assignments"]
                            source = "A" if mode=="standard" else "blank"
                            args["expected_draft_revision"]=1
                            await reject(session,"save_manual_draft",{**args,"expected_revision":1,"source":source,"assignments":a},"stale_revision")
                            await reject(session,"save_manual_draft",{**args,"source":source,"assignments":[a[0],a[0]]},"duplicate_task")
                            draft = (await call(session,"save_manual_draft",{**args,"source":source,"assignments":a}))["draft"]
                            self.assertEqual((draft["revision"],draft["draft_revision"]),(0,2))
                            self.assertEqual((await call(session,"get_run",{"run_id":rid}))["run"],run)
                            saved.append((head,draft,plans,mode))
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    for head,draft,plans,mode in saved:
                        self.assertEqual((await call(session,"get_manual_draft",head))["draft"],draft)
                        candidate = {**copy.deepcopy(plans[0]),"plan_id":"D","title":"Manual"}
                        args = {**head,"expected_revision":0,"expected_draft_revision":2,"candidate":candidate}
                        bad = copy.deepcopy(args)
                        bad["candidate"]["metrics"]["spent"] += 1
                        await reject(session,"finalize_manual_plan",bad,"metrics_mismatch")
                        results = await asyncio.gather(*(session.call_tool("finalize_manual_plan",args) for _ in range(2)))
                        payloads = [r.structuredContent for r in results]
                        self.assertEqual(sum(p["ok"] is True for p in payloads),1)
                        run = next(p["run"] for p in payloads if p["ok"])
                        self.assertEqual((run["revision"],run["status"],run["plans_visible"]),(1,"open",True))
                        self.assertEqual([p["plan_id"] for p in run["proposals"]],["A","B","D"])
                        self.assertEqual(run["proposals"][:2],plans)
                        self.assertEqual(run["manual"],{"status":"fixed","source":draft["source"]})
                        await reject(session,"get_manual_draft",head,"manual_fixed")
                        self.assertEqual((await call(session,"get_run",{"run_id":head["run_id"]}))["run"],run)

if __name__ == "__main__":
    unittest.main()
