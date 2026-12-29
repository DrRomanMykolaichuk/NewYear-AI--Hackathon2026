import unittest

from agents.gateway import ROOT
from agents.models import Scenario
from agents.planner import Employee, EmptyPlan, make_plan


class PlansTest(unittest.TestCase):
    def setUp(self):
        self.week = Scenario.model_validate_json((ROOT / "mcp_db/data/week-01.json").read_bytes())

    def test_independent_orders_and_totals(self):
        initial = self.week.model_dump()
        a, b, b_again, a_again = [make_plan(self.week, key) for key in "ABBA"]
        self.assertEqual((a, b), (a_again, b_again))
        self.assertEqual(initial, self.week.model_dump())
        for plan, expected, by_area, hours, spent, deferred, spread in [
            (
                a,
                "C1:P1 C2:P2 C3:P3 C4:P4 M1:P1 M2:P2 R3:P5",
                [4, 1, 2],
                [8, 8, 4, 4, 4],
                12,
                ["R1", "R2"],
                100 / 3,
            ),
            (
                b,
                "R1:P1 R2:P2 R3:P4 M1:P3 M2:P2",
                [0, 3, 2],
                [8, 8, 2, 4, 0],
                14,
                ["C1", "C2", "C3", "C4"],
                100,
            ),
        ]:
            with self.subTest(plan=plan.plan_id):
                pairs = [f"{x.task_id}:{x.staff_id}" for x in plan.assignments]
                self.assertEqual(pairs, expected.split())
                self.assertTrue(all(x.window == 1 for x in plan.assignments))
                m = plan.metrics
                self.assertEqual(
                    m.completed, dict(zip(("teaching", "research", "mentoring"), by_area, strict=True))
                )
                self.assertEqual(m.hours, {f"P{i}": {"1": h} for i, h in enumerate(hours, 1)})
                self.assertEqual((m.spent, m.deferred, m.late), (spent, deferred, []))
                self.assertEqual(
                    (m.priority_total, m.priority_assigned, m.priority_ontime),
                    (9, len(pairs), len(pairs)),
                )
                self.assertEqual((m.qualified_count, m.overloaded_count), (len(pairs), 0))
                self.assertAlmostEqual(m.spread_pp, spread)
                self.assertEqual((m.groups, m.grant_ready), ({}, None))

    def test_rejection_then_confirmation(self):
        a = make_plan(self.week, "A")
        replies = [n for n in a.notes if n.task_id == "R3"]
        self.assertEqual(
            [(n.staff_id, n.code) for n in replies], [("P4", "insufficient_hours"), ("P5", "accepted")]
        )
        self.assertIn("2 год", replies[0].text)
        self.assertIn("4 год", replies[0].text)
        employee = Employee("P5", 8)
        self.assertEqual(employee.consider(self.week.tasks[0]).code, "ineligible")
        self.assertEqual(employee.available, 8)

    def test_exhausted_budget_does_not_poll_or_charge_people(self):
        b = make_plan(self.week, "B")
        courses = [n for n in b.notes if n.task_id.startswith("C")]
        self.assertEqual([(n.staff_id, n.code) for n in courses], [(None, "insufficient_budget")] * 4)
        self.week.budget = 0
        with self.assertRaises(EmptyPlan):
            make_plan(self.week, "B")

    def test_modified_inputs_change_result(self):
        self.week.tasks[0].eligible.reverse()
        self.week.tasks[0].priority = False
        self.week.budget = 2
        plan = make_plan(self.week, "A")
        self.assertEqual([a.staff_id for a in plan.assignments], ["P3"])
        self.assertEqual(plan.metrics.hours["P3"], {"1": 6})
        self.assertEqual(plan.metrics.priority_ontime, 0)
        self.assertEqual(plan.metrics.priority_total, 8)

    def test_bad_catalog_is_rejected_before_planning(self):
        for change in (
            {"cost": -1},
            {"hours": True},
            {"eligible": ["P6"]},
            {"id": "C2"},
            {"eligible": ["P1", "P1"]},
        ):
            with self.subTest(change=change):
                data = self.week.model_dump()
                data["tasks"][0].update(change)
                with self.assertRaises(ValueError):
                    Scenario.model_validate(data)
