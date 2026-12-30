"""T51 independent enumeration; no production validator used by the oracle."""
import itertools
import json
import unittest
from pathlib import Path
from fractions import Fraction
from mcp_db.validators import calculate_metrics, InvalidPlan

DATA = Path(__file__).resolve().parents[1] / "data"


def oracle(s, assignments):
    tasks = {t["id"]: t for t in s["tasks"]}
    staff = {p["id"]: p for p in s["staff"]}
    chosen = {a["task_id"]: a for a in assignments}
    spent = sum(tasks[t]["cost"] for t in chosen)
    hours = {p: {str(w): sum(tasks[t]["hours"] for t,a in chosen.items()
              if a["staff_id"] == p and a["window"] == w)
              for w in s["windows"]} for p in staff}
    if not chosen or spent > s["budget"] or any(
        h > staff[p]["capacity"][w] for p,ws in hours.items() for w,h in ws.items()
    ):
        return None
    priority = [t for t in tasks if tasks[t]["priority"]]
    late = [t for t in tasks if t in chosen and chosen[t]["window"] > tasks[t]["due"]]
    ratios = [Fraction(sum(hours[p].values()),sum(staff[p]["capacity"].values()))
              if sum(staff[p]["capacity"].values()) else Fraction(0) for p in staff]
    groups = {}
    for prefix in {"grant-01":("E","G"),"course-01":("N","S")}.get(s["id"],()):
        group = [t for t in priority if t.startswith(prefix)]
        groups[prefix] = {"total":len(group),"ontime":sum(t in chosen and t not in late for t in group)}
    return {"spent":spent,"hours":hours,
            "completed":{area:sum(tasks[t]["area"]==area for t in chosen)
                         for area in ("teaching","research","mentoring")},
            "priority_total":len(priority),
            "priority_assigned":sum(t in chosen for t in priority),
            "priority_ontime":sum(t in chosen and t not in late for t in priority),
            "late":late,"deferred":[t for t in tasks if t not in chosen],
            "qualified_count":len(chosen),"overloaded_count":0,
            "spread_pp":float(100*(max(ratios)-min(ratios))),"groups":groups,
            "grant_ready":groups["G"]["ontime"]==3 if s["id"]=="grant-01" else None}


class ExhaustiveCatalogTests(unittest.TestCase):
    def test_catalogs(self):
        total = valid = 0
        for sid in ("week-01","grant-01","course-01"):
            s = json.loads((DATA / (sid+".json")).read_text(encoding="utf-8"))
            choices = [[None]+[{"task_id":t["id"],"staff_id":p,"window":w}
                        for p in t["eligible"] for w in s["windows"]] for t in s["tasks"]]
            for combination in itertools.product(*choices):
                total += 1
                assignments = [a for a in combination if a is not None]
                expected = oracle(s, assignments)
                try:
                    actual = calculate_metrics(s, assignments)
                except InvalidPlan:
                    actual = None
                self.assertEqual(actual,expected,(sid,assignments))
                valid += expected is not None
        self.assertEqual(total,46683)
        self.assertEqual(valid,12232)
