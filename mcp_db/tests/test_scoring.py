import copy
import json
import unittest
from pathlib import Path
from mcp_db.scoring import score_plan
from mcp_db.validators import InvalidPlan
from mcp_db.negotiation import validate_transition
from test_manual import reference

ROOT = Path(__file__).resolve().parents[1]


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.scenario = json.loads((ROOT / "data/grant-01.json").read_text(encoding="utf-8"))
        self.a, self.b = reference(self.scenario)

    def test_reference_scores(self):
        for plan, expected in ((self.a,55.0),(self.b,39.2)):
            result = score_plan(self.scenario,plan["assignments"])
            self.assertAlmostEqual(result["score"],expected,places=1)
            self.assertAlmostEqual(sum(c["contribution"] for c in result["criteria"].values()),result["score"])
        changes = {"E1":("P2",1),"G1":("P1",1),"E3":("P3",2),"G3":("P5",1)}
        c = [{**a,"staff_id":changes[a["task_id"]][0],"window":changes[a["task_id"]][1]}
             if a["task_id"] in changes else a for a in self.a["assignments"]]
        self.assertAlmostEqual(score_plan(self.scenario,c)["score"],80.0,places=1)
        weights = {"ontime":100,"coverage":0,"reserve":0,"balance":0}
        self.assertAlmostEqual(score_plan(self.scenario,self.a["assignments"],weights)["score"],200/3)
        self.assertAlmostEqual(score_plan(self.scenario,self.b["assignments"],weights)["score"],50)

    def test_invalid_weights(self):
        for value in (-1,float("nan"),float("inf"),True,0):
            with self.assertRaisesRegex(InvalidPlan,"invalid_weights"):
                score_plan(self.scenario,self.a["assignments"],
                           {"ontime":value,"coverage":0,"reserve":0,"balance":0})

    def test_poll(self):
        state = {"scenario_snapshot":self.scenario,"negotiation":{"base_plan_id":"A",
                 "status":"discussing","summary":"","accepted_count":0},
                 "working_plan":self.a,"pending":None}
        new = {k:copy.deepcopy(state[k]) for k in ("negotiation","working_plan","pending")}
        events = [{"author":"head","recipient":"all","kind":"question","offer_id":None}]
        events += [{"author":f"P{i}","recipient":"head","kind":"answer","offer_id":None,
                    "source":"rules","text":"Opinion"} for i in range(1,6)]
        self.assertIsNone(validate_transition(state,new,None,{},[],events,0))
        self.assertEqual(validate_transition(state,new,None,{},[],events[:-1],0),"invalid_agreement")
        changed = copy.deepcopy(new)
        changed["negotiation"]["accepted_count"] = 1
        self.assertEqual(validate_transition(state,changed,None,{},[],events,0),"invalid_agreement")
