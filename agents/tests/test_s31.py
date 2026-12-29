"""T05–T07. Контрольні входи й незалежні очікування з docs/SCENARIOS.md."""

import unittest

from agents.evaluation import InvalidPlan, measure, validate_plan
from agents.gateway import ROOT
from agents.models import Assignment, Scenario
from agents.planner import make_plan

# Лише для тестів до інтеграції каталогу MCP. ID, години, вартість, строк, кандидати.
TASKS = {
    "grant-01": [
        ("E1", 4, 2, 1, "P1 P2"), ("E2", 3, 2, 1, "P3 P4"), ("E3", 2, 1, 2, "P5 P3"),
        ("G1", 4, 3, 1, "P1"), ("G2", 3, 2, 1, "P4 P3"), ("G3", 2, 2, 1, "P5"),
        ("G4", 4, 3, 2, "P2"),
    ],
    "course-01": [
        ("N1", 4, 2, 1, "P2 P1"), ("N2", 3, 2, 1, "P3 P4"), ("N3", 2, 2, 2, "P5 P4"),
        ("N4", 3, 2, 2, "P4"), ("S1", 4, 3, 1, "P2"), ("S2", 3, 2, 1, "P3"),
        ("S3", 4, 3, 2, "P1"),
    ],
}


def example(sid):
    return Scenario(
        id=sid, title=sid, event="Тест", budget={"grant-01": 12, "course-01": 14}[sid],
        windows=[1, 2],
        staff=[
            dict(id=f"P{i}", name=f"P{i}", capacity={"1": h, "2": h})
            for i, h in enumerate([4, 4, 3, 3, 2], 1)
        ],
        tasks=[
            dict(id=tid, title=tid, area="teaching" if tid[0] in "EN" else "research",
                 hours=h, cost=c, due=d, eligible=people.split(), priority=tid not in ("G4", "N4"))
            for tid, h, c, d, people in TASKS[sid]
        ],
    )


# Призначення за порядком стратегії, години кожного вікна, витрати, пріоритети,
# вчасні роботи у двох групах, готовність гранту, запізнення, відкладення, розмах.
EXPECTED = {
    ("grant-01", "A"): (
        "E1:P1:1 E2:P3:1 E3:P5:1 G1:P1:2 G2:P4:1 G3:P5:2",
        [(4, 4), (0, 0), (3, 0), (3, 0), (2, 2)], 12, 6, (3, 1), False, ["G1", "G3"], ["G4"], 100,
    ),
    ("grant-01", "B"): (
        "G1:P1:1 G2:P4:1 G3:P5:1 G4:P2:1 E1:P1:2",
        [(4, 4), (4, 0), (0, 0), (3, 0), (2, 0)], 12, 4, (0, 3), True, ["E1"], ["E2", "E3"], 100,
    ),
    ("course-01", "A"): (
        "N1:P2:1 N2:P3:1 N3:P5:1 N4:P4:1 S1:P2:2 S2:P3:2",
        [(0, 0), (4, 4), (3, 3), (3, 0), (2, 0)], 13, 5, (3, 0), None, ["S1", "S2"], ["S3"], 100,
    ),
    ("course-01", "B"): (
        "S1:P2:1 S2:P3:1 S3:P1:1 N1:P2:2 N2:P4:1 N3:P5:1",
        [(4, 0), (4, 4), (3, 0), (3, 0), (2, 0)], 14, 6, (2, 3), None, ["N1"], ["N4"], 50,
    ),
}


def check_reference(test, sid, plan):
    pairs, hours, spent, count, groups, ready, late, deferred, spread = EXPECTED[sid, plan.plan_id]
    test.assertEqual(
        [f"{a.task_id}:{a.staff_id}:{a.window}" for a in plan.assignments], pairs.split()
    )
    m = plan.metrics
    test.assertEqual(m.hours, {f"P{i}": {"1": a, "2": b} for i, (a, b) in enumerate(hours, 1)})
    test.assertEqual((m.spent, m.late, m.deferred), (spent, late, deferred))
    test.assertEqual((m.priority_total, m.priority_assigned, m.priority_ontime), (6, count, sum(groups)))
    prefixes = "EG" if sid == "grant-01" else "NS"
    test.assertEqual(m.groups, {
        k: {"total": 3, "ontime": v} for k, v in zip(prefixes, groups, strict=True)
    })
    test.assertIs(m.grant_ready, ready)
    test.assertEqual((m.qualified_count, m.overloaded_count), (len(plan.assignments), 0))
    test.assertAlmostEqual(m.spread_pp, spread)


def assign(task, staff, window=1):
    return Assignment(task_id=task, staff_id=staff, window=window)


class ScenarioTest(unittest.TestCase):
    def test_four_plans_both_orders(self):
        for sid in TASKS:
            s = example(sid)
            before = s.model_dump()
            a, b, b2, a2 = [make_plan(s, key) for key in "ABBA"]
            self.assertEqual((a, b), (a2, b2))
            self.assertEqual(before, s.model_dump())
            for plan in (a, b):
                with self.subTest(scenario=sid, plan=plan.plan_id):
                    check_reference(self, sid, plan)
                    validate_plan(s, plan)
                    self.assertEqual(measure(s, plan.assignments[::-1]), plan.metrics)

    def test_earlier_window_beats_first_candidate_and_failure_costs_nothing(self):
        s = example("grant-01")
        s.staff[0].capacity["1"] = 0
        plan = make_plan(s, "A")
        self.assertEqual(plan.assignments[0], assign("E1", "P2"))
        self.assertIn(assign("G1", "P1", 2), plan.assignments)
        self.assertEqual(plan.metrics.spent, 12)
        self.assertEqual([n.code for n in plan.notes if n.task_id == "E1"],
                         ["insufficient_hours", "accepted"])

    def test_optional_work_cannot_replace_required_work(self):
        s = example("grant-01")
        m = measure(s, [assign("G1", "P1"), assign("G2", "P4"), assign("G4", "P2")])
        self.assertEqual(m.completed["research"], 3)
        self.assertEqual(m.groups["G"], {"total": 3, "ontime": 2})
        self.assertFalse(m.grant_ready)
        self.assertEqual(m.priority_assigned, 2)

    def test_window_cannot_borrow_unused_hours(self):
        s = example("grant-01")
        with self.assertRaisesRegex(InvalidPlan, "^hours_exceeded$"):
            measure(s, [assign("E1", "P1"), assign("G1", "P1")])
        good = measure(s, [assign("E1", "P1"), assign("G1", "P1", 2)])
        self.assertEqual(good.late, ["G1"])
        self.assertEqual(good.hours["P1"], {"1": 4, "2": 4})

    def test_reject_invalid_scenarios(self):
        for change in (
            lambda s: s.update(windows=[2, 1]),
            lambda s: s.update(windows=[1, 1]),
            lambda s: s["staff"][0]["capacity"].pop("2"),
            lambda s: s["staff"][0]["capacity"].update({"3": 1}),
            lambda s: s["tasks"][0].update(eligible=[]),
            lambda s: s["tasks"][0].update(hours=0),
            lambda s: s["tasks"][0].update(due=3),
            lambda s: s["tasks"].pop(0),
            lambda s: s["tasks"][-1].update(priority=True),
        ):
            data = example("grant-01").model_dump()
            change(data)
            with self.assertRaises(ValueError):
                Scenario.model_validate(data)

    def test_t07_invalid_assignments(self):
        week = Scenario.model_validate_json((ROOT / "mcp_db/data/week-01.json").read_bytes())
        c1, r1, r2 = assign("C1", "P1"), assign("R1", "P1"), assign("R2", "P2")
        for code, assignments in [
            ("empty_plan", []),
            ("unknown_id", [assign("R4", "P1")]),
            ("unknown_id", [assign("R1", "P6")]),
            ("duplicate_task", [c1, assign("C1", "P3")]),
            ("ineligible", [assign("C1", "P5")]),
            ("invalid_window", [assign("C1", "P1", 2)]),
            ("hours_exceeded", [r1, assign("M1", "P1")]),
            ("budget_exceeded", [r1, r2, assign("R3", "P5"), assign("C3", "P3"), assign("M2", "P2")]),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(InvalidPlan, f"^{code}$"):
                measure(week, assignments)

    def test_inconsistent_metrics(self):
        s = example("course-01")
        for key, value in [("spent", 0), ("groups", {}), ("grant_ready", True), ("spread_pp", 51)]:
            plan = make_plan(s, "B")
            setattr(plan.metrics, key, value)
            with self.subTest(key=key), self.assertRaisesRegex(InvalidPlan, "^metrics_mismatch$"):
                validate_plan(s, plan)
