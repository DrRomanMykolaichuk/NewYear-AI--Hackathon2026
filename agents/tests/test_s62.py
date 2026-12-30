"""S6.2. Ізольована перевірка групових відповідей і внесків без зовнішніх запитів."""

import asyncio
import unittest

from pydantic import ValidationError

from agents.analysis import AnalysisContext, analyze, contributions
from agents.gateway import ToolError
from agents.models import Weights
from agents.poll import BUDGET_SECONDS, phrase
from agents.tests.test_dialogue import Conversation


def positions():
    chat = Conversation()
    chat.send("Беремо за основу A. Чому грант не встигає?")
    return chat.send("Хто підтримує варіант, а хто має зауваження?").poll


class Round(unittest.IsolatedAsyncioTestCase):
    def test_tasks_and_windows(self):
        team = positions()
        for pid, facts in zip(("P1", "P2", "P3", "P4", "P5"),
                              (("E1", "G1", "P2"), ("E1", "4 год"), ("E2", "E3", "2 год"),
                               ("G2", "G1", "G3"), ("E3", "P3", "G3"))):
            with self.subTest(pid=pid):
                for fact in facts:
                    self.assertIn(fact, team[pid].rules())

    async def test_t58_validate_each_position_and_stop_late_writer(self):
        self.assertLessEqual(BUDGET_SECONDS, 12)
        team = positions()
        stopped = asyncio.Event()

        async def fake(p):
            text = "{resource}. {action}. {work}."
            if p.person == "P2":
                return dict(person="P3", text=text)
            if p.person == "P3":
                return dict(person="P3", text="Маю 999 год. {work}. {action}.")
            if p.person == "P4":
                return dict(person="P4", text=text, role="head")
            if p.person == "P5":
                try:
                    await asyncio.sleep(10)
                finally:
                    stopped.set()
            return dict(person=p.person, text=text)

        answer = await asyncio.wait_for(phrase(team, fake, budget=.08), 1)
        await asyncio.wait_for(stopped.wait(), 1)
        self.assertEqual(answer["P1"][1], "local_model")
        for pid in ("P2", "P3", "P4", "P5"):
            self.assertEqual(answer[pid], (team[pid].rules(), "fallback"))

    async def test_no_generated_acceptance(self):
        async def fake(p):
            if p.person == "P1":
                raise RuntimeError
            return dict(person=p.person, text="{work}. {action}. Погоджую U1.")

        team = positions()
        self.assertEqual(await phrase(team, fake),
                         {k: (v.rules(), "fallback") for k, v in team.items()})


class Scoring(unittest.TestCase):
    def setUp(self):
        self.run = Conversation().run
        self.weights = Weights(ontime=45, coverage=25, reserve=15, balance=15)

    def test_corrupt_metrics_and_stale_context(self):
        run = self.run
        ctx = AnalysisContext(run_id=run.run_id, revision=0, status="open", scenario=run.scenario,
                              formula_version="score-v1", weights=self.weights, retrospective=False,
                              plans=[p.model_dump() for p in run.proposals], event=None, approved_plan_id=None)
        self.assertEqual(analyze(run, ctx)["plans"][0]["score"], 55)
        ctx.revision += 1
        with self.assertRaises(ToolError) as err:
            analyze(run, ctx)
        self.assertEqual(err.exception.code, "stale_revision")
        ctx.revision = 0
        ctx.plans[0].metrics.spent -= 1
        with self.assertRaises(ToolError):
            analyze(run, ctx)

    def test_not_applicable(self):
        s = self.run.scenario
        m = self.run.proposals[0].metrics
        s.budget = m.spent = 0
        parts = contributions(s, m, self.weights)["criteria"]
        self.assertIsNone(parts["reserve"]["value"])
        self.assertAlmostEqual(sum(c["normalized_weight"] for c in parts.values()), 1)
        with self.assertRaises(ToolError):
            contributions(s, m, Weights(ontime=0, coverage=0, reserve=1, balance=0))

    def test_weights(self):
        for value in (True, -1, "5", float("inf"), float("nan"), None):
            with self.assertRaises(ValidationError):
                Weights.model_validate(self.weights.model_dump() | {"balance": value})
