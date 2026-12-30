"""Checks for closed inputs, omitted criteria and deterministic synthesis."""

import unittest
from unittest.mock import patch

from pydantic import ValidationError

from agents.analysis import contributions
from agents.evaluation import measure
from agents.events import EventRequest, replan, verify_change
from agents.gateway import ToolError
from agents.models import Scenario, Weights
from agents.planner import EmptyPlan
from agents.report import final_report
from agents.tests.test_dialogue import Conversation


class Stability(unittest.TestCase):
    def setUp(self):
        self.run = Conversation().run
        self.s = self.run.scenario
        self.weights = Weights(ontime=45, coverage=25, reserve=15, balance=15)

    def test_empty_or_planner_failure(self):
        with patch("agents.events.make_plan", side_effect=EmptyPlan()):
            with self.assertRaisesRegex(ToolError, "mcp_unavailable"):
                replan(self.s)
        for member in self.s.staff:
            member.capacity = {"1": 0, "2": 0}
        with self.assertRaisesRegex(ToolError, "empty_plan"):
            replan(self.s)
        metrics = measure(self.s, [], allow_empty=True)
        self.assertIsNone(contributions(self.s, metrics, self.weights)["criteria"]["balance"]["value"])

    def test_t49_repeat_and_wrong_change(self):
        s = self.s.model_copy(deep=True)
        s.budget = 10
        delta = dict(budget=dict(before=12, after=10))
        verify_change(self.s, s, "budget_cut", delta)
        self.assertEqual(replan(s), replan(s.model_copy(deep=True)))
        s.staff[0].capacity["1"] = 100
        with self.assertRaises(ToolError):
            verify_change(self.s, s, "budget_cut", delta)
        with self.assertRaises(ValidationError):
            EventRequest(expected_revision=0, event_code="alert", budget=100)
        data = self.s.model_dump()
        data["tasks"][0]["id"] = "X1"
        with self.assertRaises(ValidationError):
            Scenario.model_validate(data)

    def test_t48_equal_no_winner(self):
        self.run.proposals[1].metrics = self.run.proposals[0].metrics
        self.run.result = type("Choice", (), {"plan_id": "A"})()
        result = final_report(self.run, [dict(plan_id=i, score=55) for i in "AB"], [], self.weights)
        self.assertTrue(result["alternative"]["equal_score"])
        self.assertEqual(result["strengths"], [])
        self.assertEqual(result["weaknesses"], [])
        self.assertIsNone(result["tradeoff"])
        self.assertIsNone(result["adaptation"])
