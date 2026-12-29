"""S3 reference plans: independent expected values from SCENARIOS.md."""
import json
import unittest
from pathlib import Path
from mcp_db.validators import calculate_metrics, validate_initial_plans, InvalidPlan

ROOT = Path(__file__).resolve().parents[1]
CASES = [
  [
    "grant-01",
    "A",
    "E1:P1:1 E2:P3:1 E3:P5:1 G1:P1:2 G2:P4:1 G3:P5:2",
    18,
    12,
    6,
    4,
    3,
    1,
    100
  ],
  [
    "grant-01",
    "B",
    "G1:P1:1 G2:P4:1 G3:P5:1 G4:P2:1 E1:P1:2",
    17,
    12,
    4,
    3,
    0,
    3,
    100
  ],
  [
    "course-01",
    "A",
    "N1:P2:1 N2:P3:1 N3:P5:1 N4:P4:1 S1:P2:2 S2:P3:2",
    19,
    13,
    5,
    3,
    3,
    0,
    100
  ],
  [
    "course-01",
    "B",
    "S1:P2:1 S2:P3:1 S3:P1:1 N1:P2:2 N2:P4:1 N3:P5:1",
    20,
    14,
    6,
    5,
    2,
    3,
    50
  ]
]

class ScenarioTests(unittest.TestCase):
    def test_reference_plans(self):
        plans = {}
        for sid,pid,pairs,h,c,pa,po,g1,g2,spread in CASES:
            with self.subTest(scenario=sid, plan=pid):
                s = json.loads((ROOT / "data" / (sid + ".json")).read_text(encoding="utf-8"))
                a = [{"task_id":t,"staff_id":p,"window":int(w)} for t,p,w in (x.split(":") for x in pairs.split())]
                m = calculate_metrics(s,a)
                self.assertEqual(sum(sum(v.values()) for v in m["hours"].values()),h)
                self.assertEqual((m["spent"],m["priority_assigned"],m["priority_ontime"]),(c,pa,po))
                self.assertEqual(m["priority_total"],6)
                prefixes = ("E","G") if sid=="grant-01" else ("N","S")
                self.assertEqual(m["groups"],{prefixes[0]:{"total":3,"ontime":g1},prefixes[1]:{"total":3,"ontime":g2}})
                self.assertEqual(m["grant_ready"],g2==3 if sid=="grant-01" else None)
                self.assertAlmostEqual(m["spread_pp"],spread)
                self.assertEqual(m["qualified_count"],len(a))
                self.assertEqual(m["overloaded_count"],0)
                plans.setdefault(sid,[]).append({"plan_id":pid,"title":pid,"reason":"Reference","assignments":a,"metrics":m,"notes":[]})
        for sid, p in plans.items():
            s = json.loads((ROOT / "data" / (sid + ".json")).read_text(encoding="utf-8"))
            self.assertIsNone(validate_initial_plans(s,"2.0",p))
            p[0]["metrics"]["spent"] += 1
            self.assertEqual(validate_initial_plans(s,"2.0",p),"metrics_mismatch")

    def test_window_limit(self):
        s = json.loads((ROOT / "data/grant-01.json").read_text(encoding="utf-8"))
        a = [{"task_id":t,"staff_id":"P1","window":1} for t in ("E1","G1")]
        with self.assertRaisesRegex(InvalidPlan,"hours_exceeded"):
            calculate_metrics(s,a)

if __name__ == "__main__":
    unittest.main()
