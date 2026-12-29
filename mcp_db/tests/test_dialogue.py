"""S4 integration checks through real MCP stdio."""
import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_db.validators import calculate_metrics
from test_mcp_s2 import call
from test_manual import reference

ROOT = Path(__file__).resolve().parents[2]


class DialogueIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_grant_and_replay(self):
        with tempfile.TemporaryDirectory(prefix="department-s4-") as tmp:
            params = StdioServerParameters(command=sys.executable,args=["-m","mcp_db.server"],
                cwd=str(ROOT),env={**os.environ,"DEPARTMENT_PG_HOME":str(Path(tmp)/"cluster")})
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    async def reject(name,args,code):
                        r = await session.call_tool(name,args)
                        self.assertFalse(r.isError)
                        self.assertEqual(r.structuredContent,{"ok":False,"error":code})
                    scenario = (await call(session,"get_scenario",{"scenario_id":"grant-01"}))["scenario"]
                    plans = reference(scenario)
                    create = {"scenario_id":"grant-01","rules_version":"2.0","proposals":plans,"actor_role":"head"}
                    hidden = (await call(session,"create_run",{**create,"mode":"human_first"}))["run"]
                    await reject("get_dialogue",{"run_id":hidden["run_id"],"actor_role":"head"},"manual_required")
                    run = (await call(session,"create_run",create))["run"]
                    head = {"run_id":run["run_id"],"actor_role":"head"}
                    await reject("get_dialogue",{**head,"actor_role":"research"},"forbidden")
                    d = (await call(session,"get_dialogue",head))["dialogue"]
                    working = copy.deepcopy(plans[0])
                    def event(author,kind,oid=None):
                        return {"author":author,"recipient":"head","text":"Контрольна подія","kind":kind,"offer_id":oid}
                    def state(status,count,pending=None):
                        return {"negotiation":{"base_plan_id":"A","status":status,"summary":"","accepted_count":count},
                                "working_plan":copy.deepcopy(working),"pending":pending}
                    async def turn(tid,new,replies,candidate=None):
                        nonlocal d
                        args = {**head,"expected_revision":d["revision"],"turn_id":tid,
                                "input":{"recipient":"all","text":tid},"replies":replies,
                                "dialogue_state":new,"candidate":candidate}
                        d = (await call(session,"append_turn",args))["dialogue"]
                        return args
                    first = await turn("base",state("discussing",0),[event("coordinator","answer")])
                    self.assertEqual((await call(session,"append_turn",first))["dialogue"],d)
                    await reject("append_turn",{**first,"input":{"recipient":"all","text":"changed"}},"duplicate_turn")
                    for count,oid,changes in [(1,"U1",{"E1":("P2",1),"G1":("P1",1)}),
                                              (2,"U2",{"E3":("P3",2),"G3":("P5",1)})]:
                        before = [a for a in working["assignments"] if a["task_id"] in changes]
                        after = [{**a,"staff_id":changes[a["task_id"]][0],"window":changes[a["task_id"]][1]} for a in before]
                        required = sorted({a["staff_id"] for a in before+after})
                        offer = {"offer_id":oid,"before":before,"after":after,"required":required,
                                 "consents":required,"confirmation_seq":None}
                        await turn("offer-"+oid,state("awaiting_confirmation",count-1,offer),
                                   [event("coordinator","proposal",oid)]+[event(p,"accept",oid) for p in required])
                        mapping = {a["task_id"]:a for a in after}
                        working["assignments"] = [mapping.get(a["task_id"],a) for a in working["assignments"]]
                        working["metrics"] = calculate_metrics(scenario,working["assignments"])
                        await turn("accept-"+oid,state("discussing",count),[event("coordinator","agreement",oid)])
                        visible = (await call(session,"get_run",{"run_id":head["run_id"]}))["run"]
                        self.assertEqual(visible["proposals"],plans)
                    candidate = {**working,"plan_id":"C","title":"Negotiated"}
                    await turn("close",state("agreed",2),[event("coordinator","close")],candidate)
                    visible = (await call(session,"get_run",{"run_id":head["run_id"]}))["run"]
                    self.assertEqual(visible["proposals"][:2],plans)
                    self.assertEqual(visible["proposals"][2]["metrics"]["priority_ontime"],6)
                    self.assertEqual(visible["status"],"open")
                    self.assertNotIn("messages",visible)
            async with stdio_client(params) as (reader,writer):
                async with ClientSession(reader,writer) as session:
                    await session.initialize()
                    self.assertEqual((await call(session,"get_dialogue",head))["dialogue"],d)
                    self.assertEqual((await call(session,"get_run",{"run_id":head["run_id"]}))["run"],visible)
