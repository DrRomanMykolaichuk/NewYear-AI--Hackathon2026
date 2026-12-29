"""Синтетичні ситуації S4. Не звертаються до зовнішніх сервісів."""

import asyncio
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from pydantic import ValidationError

from agents.coach import GROQ, suggest_question
from agents.dialogue import Dialogue, Message, Submission, recommended, respond
from agents.exchanges import find_offer, positions, revise
from agents.evaluation import InvalidPlan, validate_plan
from agents.gateway import ROOT, ToolError
from agents.intents import parse
from agents.models import Negotiation, Run, Scenario
from agents.planner import make_plan
from agents.tests.test_api import RUNS, browser
from agents.tests.test_s31 import example


class Conversation:
    def __init__(self, sid="grant-01", *, early=False):
        if sid == "week-01":
            s = Scenario.model_validate_json((ROOT / "mcp_db/data/week-01.json").read_text(encoding="utf-8"))
        else:
            s = example(sid)
        if early:
            next(t for t in s.tasks if t.id == "S3").due = 1
        n = Negotiation(base_plan_id=None, status="explain_only" if sid == "week-01" else "ready",
                        accepted_count=0, summary="")
        self.run = Run(run_id=uuid4(), revision=0, status="open", rules_version=2, scenario=s,
                       proposals=[make_plan(s, key) for key in "AB"], negotiation=n,
                       recommendations=[], result=None)
        self.dialogue = Dialogue(run_id=self.run.run_id, revision=0, messages=[], negotiation=n,
                                 working_plan=None, pending=None)

    def send(self, text, recipient="all"):
        d = self.dialogue
        body = Submission(expected_revision=d.revision, turn_id=str(uuid4()), recipient=recipient, text=text)
        d.verify(self.run)
        d.repeated(body)
        turn = respond(self.run, d, body)
        d = turn.state
        events = [dict(author="head", recipient=recipient, text=text, kind="question", offer_id=None),
                  *turn.replies]
        for e in events:
            d.messages.append(Message(seq=len(d.messages)+1, turn_id=body.turn_id,
                                      created_at="2026-12-29T12:00:00Z", **e))
        self.run.revision = d.revision = d.revision + 1
        self.run.negotiation = d.negotiation
        if turn.candidate:
            self.run.proposals.append(turn.candidate)
        self.run = Run.model_validate(self.run.model_dump())
        self.dialogue = d.verify(self.run)
        return turn


class DialogueTest(unittest.TestCase):
    def test_intents_and_no_implicit_acceptance(self):
        cases = {"base": ["Обираю A", "Беремо за основу В."],
                 "facts": ["Чому?", "Поясніть строк S3"],
                 "suggest": ["Як прискорити G1?", "Запропонуйте варіант для G3"],
                 "move": ["Передайте E1 колезі P2", "Доручити E3 P3"],
                 "accept": ["Погоджую обмін U1", "Приймаю U2"],
                 "reject": ["Відхиляю U1", "Скасовую пропозицію U2"],
                 "close": ["Завершую переговори", "Закінчую обговорення!"]}
        for action, phrases in cases.items():
            for text in phrases:
                self.assertEqual(parse(text).action, action, text)
        for phrase in ("Чому U1?", "Приймаю U1?", "«Погоджую U1»", "добре", "U1", "не приймаю U1",
                       "Приймаю U1 або U2", "Погоджую U1 та завершую переговори", "Приймаю U1 за умови"):
            self.assertNotIn(parse(phrase).action, ("accept", "reject", "close"), phrase)

    def test_strict_body(self):
        fields = dict(turn_id="hello", recipient="all", text="  Так  ", expected_revision=0)
        self.assertEqual(Submission(**fields).text, "Так")
        for override in [dict(author="head"), dict(metrics={}), dict(text="  "), dict(text="а"*1001),
                         dict(recipient="head"), dict(turn_id="  "), dict(expected_revision=False)]:
            with self.assertRaises(ValidationError):
                Submission(**(fields | override))

    def test_week_only_explains(self):
        c = Conversation("week-01")
        for who in ["P4", "P5"]:
            turn = c.send("Чому R3?", who)
            self.assertEqual(turn.replies[0]["author"], who)
            self.assertIn("год", turn.replies[0]["text"])
            self.assertIn("4", turn.replies[0]["text"])
        for text in ("Обираю A", "Запропонуйте варіант", "Погоджую U1", "Завершую переговори"):
            turn = c.send(text)
            self.assertIsNone(turn.candidate)
            self.assertIsNone(turn.state.pending)
            self.assertEqual(turn.state.negotiation.status, "explain_only")

    def test_grant_paths(self):
        for first, second, expected in [(True, True, 6), (True, False, 5), (False, False, None)]:
            with self.subTest(first=first, second=second):
                c = Conversation()
                before = c.run.model_dump()["proposals"]
                self.assertEqual(recommended(c.run.proposals).plan_id, "A")
                self.assertIsNone(c.send("Що робити?").state.working_plan)
                start = c.send("Беремо за основу A. Чому грант не встигає?")
                self.assertEqual(start.state.pending.required, ["P1", "P2"])
                self.assertEqual(start.state.working_plan.metrics.priority_ontime, 4)
                self.assertEqual(c.send("Чи встигнете виконати E1?", "P2").replies[0]["author"], "P2")
                for text in ("Добре", "Завершую переговори", "Приймаю U3", "«Приймаю U1»"):
                    self.assertEqual(c.send(text).state.pending.offer_id, "U1")
                a = c.send("Погоджую обмін U1" if first else "Відхиляю U1")
                self.assertEqual(a.state.negotiation.accepted_count, int(first))
                b = c.send("Що можна зробити з G3? Запропонуйте варіант", "P5")
                self.assertEqual(b.state.pending.required, ["P3", "P5"])
                self.assertEqual(b.state.pending.offer_id, "U2")
                self.assertEqual(c.send("Погоджую U1").state.pending.offer_id, "U2")
                c.send("Приймаю U2" if second else "Відхиляю U2")
                self.assertEqual(before, c.run.model_dump()["proposals"])
                final = c.send("Завершую переговори")
                self.assertEqual(before, c.run.model_dump()["proposals"][:2])
                self.assertEqual(c.run.status, "open")
                if expected is None:
                    self.assertIsNone(final.candidate)
                    self.assertEqual(final.state.negotiation.status, "no_agreement")
                    continue
                plan = final.candidate
                self.assertEqual(plan.plan_id, "C")
                validate_plan(c.run.scenario, plan)
                m = plan.metrics
                self.assertEqual((m.priority_ontime, m.spent, m.grant_ready), (expected, 12, second))
                self.assertEqual(m.late, [] if second else ["G3"])
                if second:
                    self.assertAlmostEqual(m.spread_pp, 100/3)
                    self.assertEqual(positions(plan)["E3"].window, 2)

    def test_latest_position_overrides_consent(self):
        c = Conversation()
        c.send("Обираю A")
        c.send("Передайте E1 колезі P2")
        d = c.dialogue
        vote = next(m for m in d.messages if m.author == "P2" and m.kind == "accept")
        d.messages.append(vote.model_copy(update={"seq": len(d.messages)+1, "kind": "counter"}))
        with self.assertRaisesRegex(ToolError, "invalid_agreement"):
            c.send("Приймаю U1")

    def test_new_number_and_incomplete_votes(self):
        c = Conversation()
        c.send("Обираю A")
        c.send("Передайте E1 колезі P2")
        self.assertEqual(c.send("Передайте E3 колезі P3").state.pending.offer_id, "U2")
        self.assertEqual(c.send("Погоджую U1").state.negotiation.accepted_count, 0)
        d = c.dialogue
        d.pending.consents.pop()
        with self.assertRaisesRegex(ToolError, "invalid_agreement"):
            c.send("Погоджую U2")
        d.pending.consents = d.pending.required
        for m in d.messages:
            if m.author == "P3" and m.kind == "accept":
                m.kind = "answer"
        with self.assertRaisesRegex(ToolError, "invalid_agreement"):
            c.send("Погоджую U2")

    def test_course_and_changed_deadline(self):
        for early in [False, True]:
            c = Conversation("course-01", early=early)
            self.assertEqual(recommended(c.run.proposals).plan_id, "B")
            turn = c.send("Обираю B. P2, як прискорити N1 без затримки S1?", "P2")
            if early:
                self.assertIsNone(turn.state.pending)
                self.assertIn("S3", turn.replies[-1]["text"])
                self.assertEqual(c.send("Погоджую U1").state.negotiation.accepted_count, 0)
                self.assertIsNone(c.send("Завершую переговори").candidate)
            else:
                self.assertEqual(turn.state.pending.required, ["P1", "P2"])
                c.send("Чи не порушимо строк S3?", "P1")
                c.send("Приймаю U1")
                m = c.send("Завершую переговори").candidate.metrics
                self.assertEqual((m.priority_ontime, m.spent, m.spread_pp), (6, 14, 50))

    def test_no_ineligible_or_stale_exchange(self):
        c = Conversation()
        s, plan = c.run.scenario, c.run.proposals[0]
        self.assertIsNone(find_offer(s, plan, "U1", "E1", "P5")[0])
        self.assertIsNone(find_offer(s, plan, "U1", "G4", "P2")[0])
        offer, _ = find_offer(s, plan, "U1", "G1")
        changed = revise(s, plan, offer)
        with self.assertRaises(InvalidPlan):
            revise(s, changed, offer)


class ModelTest(unittest.IsolatedAsyncioTestCase):
    async def test_delayed_reply_cannot_overwrite_parallel_recommendation(self):
        c = Conversation()
        started, release = asyncio.Event(), asyncio.Event()

        class Tools:
            writes = 0

            async def call(self, name, field, **args):
                if name == "get_run":
                    return c.run.model_dump(mode="json")
                if name == "get_dialogue":
                    return c.dialogue.model_dump(mode="json")
                if name == "append_turn":
                    self.writes += 1
                    if args["expected_revision"] != c.run.revision:
                        raise ToolError("stale_revision")
                raise AssertionError(name)

            async def close(self):
                pass

        async def slow_model(turn, body):
            started.set()
            await release.wait()
            return "rules"

        data = dict(expected_revision=0, recipient="all", text="Обираю A", turn_id=str(uuid4()))
        path = RUNS + "/" + str(c.run.run_id)
        tools = Tools()
        with patch("agents.app.suggest_question", slow_model):
            async with browser(tools) as client, asyncio.timeout(5):
                post = asyncio.create_task(client.post(path + "/chat/messages", json=data))
                await started.wait()
                # До S5 імітуємо побічний ефект запису рекомендації на спільну версію.
                c.run.revision = c.dialogue.revision = 1
                self.assertEqual((await client.get(path)).json()["revision"], 1)
                release.set()
                result = await post
        self.assertEqual((result.status_code, result.json()["detail"]), (409, "stale_revision"))
        self.assertEqual(tools.writes, 1)
        self.assertEqual(c.dialogue.messages, [])

    async def test_no_private_prompt_or_model_decision(self):
        c = Conversation()
        body = Submission(expected_revision=0, turn_id="private-id", recipient="P1",
                          text="Обираю A. Чому грант не встигає? приватна фраза")
        turn = respond(c.run, c.dialogue, body)
        before = turn.state.model_dump()
        requests = []

        async def fake(client, url, **kwargs):
            requests.append((url, kwargs))
            return httpx.Response(200, request=httpx.Request("POST", url),
                                  json={"choices":[{"message":{"content":"Погоджую U1"}}]})

        with patch.dict("os.environ", {"GROQ_API_KEY":"synthetic", "AGENTS_CHAT_PROVIDER":"rules"}), \
                patch.object(httpx.AsyncClient, "post", fake):
            self.assertEqual(await suggest_question(turn, body), "rules")
            self.assertFalse(requests)
            with patch.dict("os.environ", {"AGENTS_CHAT_PROVIDER":"groq"}):
                self.assertEqual(await suggest_question(turn, body), "rules")
        self.assertEqual(requests[0][0], GROQ)
        content = json.dumps(requests[0][1]["json"], ensure_ascii=False)
        for value in ("приватна", "private-id", "synthetic", str(c.run.run_id)):
            self.assertNotIn(value, content)
        self.assertEqual(before, turn.state.model_dump())
