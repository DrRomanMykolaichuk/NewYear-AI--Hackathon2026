import json
import unittest
from pathlib import Path

class Week01Test(unittest.TestCase):
    def test_catalog(self):
        s = json.loads((Path(__file__).resolve().parents[1] / "data/week-01.json").read_text(encoding="utf-8"))
        self.assertEqual((s["id"], s["budget"], s["windows"]), ("week-01", 14, [1]))
        self.assertEqual([(p["id"], p["capacity"]) for p in s["staff"]], [(f"P{i}", {"1": h}) for i,h in enumerate([8,8,6,6,4],1)])
        expected = [["C1",6,2,"P1,P3"],["C2",6,2,"P2,P4"],["C3",4,2,"P3,P4"],["C4",4,1,"P4,P5"],["R1",8,5,"P1,P2"],["R2",6,4,"P2,P3"],["R3",4,3,"P4,P5"],["M1",2,1,"P1,P3"],["M2",2,1,"P2,P5"]]
        self.assertEqual([[t["id"], t["hours"], t["cost"], ",".join(t["eligible"])] for t in s["tasks"]], expected)
        self.assertEqual(sum(t["hours"] for t in s["tasks"]), 42)
        self.assertEqual(sum(t["cost"] for t in s["tasks"]), 21)
        self.assertTrue(all(t["due"] == 1 and t["priority"] is True for t in s["tasks"]))
        self.assertEqual([t["area"] for t in s["tasks"]], ["teaching"]*4 + ["research"]*3 + ["mentoring"]*2)

if __name__ == "__main__":
    unittest.main()
