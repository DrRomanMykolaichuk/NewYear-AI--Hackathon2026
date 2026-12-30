"""S6.1. Перевірки логіки HTTP та переговорів без викликів зовнішніх служб."""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx

from agents.creation import pseudonym
from agents.dialogue import Message
from agents.gateway import ToolError
from agents.shared import SharedAccess, create_app
from agents.tests.integration_s61 import RECOVER
from agents.tests.pilot_p2 import checked, fixture, pilot
from agents.tests.test_api import RUNS, browser
from agents.tests.test_dialogue import Conversation
from agents.tests.test_shared import IDS, SETTINGS, Identity, browser as session

GRANT = {"scenario_id": "grant-01"}
EXAMPLE = "Беремо за основу A. Чому грант не встигає?"


class CreationBoundary(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.key = str(uuid4())
        self.headers = {"Idempotency-Key": self.key}
        self.tools = AsyncMock()

    async def test_access_and_input_before_storage(self):
        for role, expected in [(None, 401), ("education", 403), ("research", 403), ("head", 422)]:
            async with browser(self.tools, role) as c:
                for bad in (None, "", "broken", "0"*32, self.key.replace("-", "")):
                    headers = {"Idempotency-Key": bad} if bad is not None else {}
                    self.assertEqual((await c.get(RECOVER, headers=headers)).status_code, expected)
                    if bad is not None:
                        self.assertEqual((await c.post(RUNS, json=GRANT, headers=headers)).status_code, expected)
        async with browser(self.tools) as c:
            repeated = [("Idempotency-Key", self.key)] * 2
            self.assertEqual((await c.get(RECOVER, headers=repeated)).status_code, 422)
            for param in ("actor_ref", "actor_role", "creation_id"):
                result = await c.post(RUNS, json=GRANT | {param: self.key}, headers=self.headers)
                self.assertEqual(result.status_code, 422)
        self.tools.call.assert_not_awaited()

    async def test_replay_precedes_planning(self):
        convo = Conversation()
        convo.send("Обираю A")
        stored = convo.run.model_dump(mode="json")
        self.tools.call.return_value = stored
        async with browser(self.tools) as c:
            response = await c.post(RUNS, json=GRANT, headers=self.headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["revision"], 1)
            self.assertEqual(response.headers["cache-control"], "no-store")
            for changed in ({"scenario_id": "course-01"}, GRANT | {"mode": "human_first"}):
                r = await c.post(RUNS, json=changed, headers=self.headers)
                self.assertEqual((r.status_code, r.json()["detail"]), (409, "creation_conflict"))
            self.assertEqual((await c.get(RECOVER, headers=self.headers)).json(), response.json())
        self.assertEqual([a.args[0] for a in self.tools.call.await_args_list],
                         ["get_creation", "create_run", "get_creation", "get_creation", "get_creation"])
        self.assertEqual(self.tools.call.await_args_list[1].kwargs["proposals"], [])

    async def test_parallel_same_key_only_one_creation(self):
        run = Conversation().run.model_dump(mode="json")
        saved = {}

        async def fake(name, field, **args):
            await asyncio.sleep(0)
            if name == "get_scenario":
                return run["scenario"]
            pair = (args["actor_ref"], args["creation_id"])
            if name == "get_creation":
                if pair not in saved:
                    raise ToolError("not_found")
                return saved[pair]
            self.assertEqual(name, "create_run")
            if not args["proposals"]:
                return saved[pair]
            self.assertNotIn(pair, saved)
            saved[pair] = run
            return run

        self.tools.call.side_effect = fake
        async with browser(self.tools) as c:
            states = await asyncio.gather(*(c.post(RUNS, json=body, headers=self.headers)
                                            for body in (GRANT, GRANT | {"mode": "standard"}, GRANT)))
            self.assertEqual(sorted(r.status_code for r in states), [200, 200, 201])
            self.assertEqual(len({r.json()["run_id"] for r in states}), 1)

    async def test_no_silent_downgrade_or_private_data(self):
        async with browser(self.tools) as c:
            for code, status in (("exercise_locked", 409), ("forbidden", 403), ("mcp_unavailable", 503)):
                self.tools.call.reset_mock()
                self.tools.call.side_effect = ToolError(code)
                r = await c.post(RUNS, json=GRANT, headers=self.headers)
                self.assertEqual((r.status_code, r.json()), (status, {"detail": code}))
                self.tools.call.assert_awaited_once()
            self.tools.call.side_effect = None
            self.tools.call.return_value = Conversation().run.model_dump(mode="json") | {
                "mode": "human_first", "plans_visible": False, "actor_ref": "hidden"}
            r = await c.get(RECOVER, headers=self.headers)
            self.assertEqual((r.status_code, r.json()), (503, {"detail": "mcp_unavailable"}))

    async def test_logged_in_owner_across_sessions(self):
        identity = Identity()
        access = SharedAccess(SETTINGS, transport=httpx.MockTransport(identity.respond))
        app = create_app(access=access, tools=self.tools)
        self.tools.call.side_effect = ToolError("not_found")
        for uid, status in [(IDS[0], 404), (IDS[1], 403), (IDS[0], 404)]:
            async with session(app) as c:
                await identity.login(c, uid)
                r = await c.get(RECOVER + "?actor_ref=other", headers=self.headers | {"X-Role": "head"})
                self.assertEqual(r.status_code, status)
                self.assertEqual(r.headers["cache-control"], "no-store")
                self.assertNotIn(self.key, r.text)
        self.assertEqual(self.tools.call.await_count, 2)
        for call in self.tools.call.await_args_list:
            self.assertEqual(call.kwargs, {"actor_role": "head", "actor_ref": pseudonym(SETTINGS.client_id, IDS[0]),
                                           "creation_id": self.key})
        self.assertNotEqual(pseudonym("same", 1), pseudonym("same", 2))

    async def test_t38_private_assignment_and_replay(self):
        eid = str(uuid4())
        data = GRANT | {"mode": "human_first", "exercise_id": eid}
        scenario = Conversation().run.scenario.model_dump()
        scenario["title"] = "Synthetic variant"
        private = Conversation().run.model_dump(mode="json") | {
            "mode": "human_first", "plans_visible": False, "scenario": scenario, "proposals": []}
        assigned = {"mode": "human_first", "scenario": scenario}
        async with browser(self.tools) as c:
            self.assertEqual((await c.post(RUNS, json=data)).status_code, 422)
            self.tools.call.assert_not_awaited()
            self.tools.call.side_effect = [ToolError("not_found"), assigned]
            r = await c.post(RUNS, json=data | {"mode": "standard"}, headers=self.headers)
            self.assertEqual((r.status_code, r.json()), (409, {"detail": "exercise_locked"}))
            self.tools.call.reset_mock()
            self.tools.call.side_effect = [ToolError("not_found"), assigned, private]
            r = await c.post(RUNS, json=data, headers=self.headers)
            self.assertEqual((r.status_code, r.json()["proposals"]), (201, []))
            self.assertNotIn(eid, r.text)
            self.assertEqual([call.args[0] for call in self.tools.call.await_args_list],
                             ["get_creation", "get_exercise_conditions", "create_run"])
            self.assertEqual(self.tools.call.call_args.kwargs["exercise_id"], eid)
            for changed in (GRANT | {"mode": "human_first"}, data | {"exercise_id": str(uuid4())}):
                self.tools.call.side_effect = [private, ToolError("creation_conflict")]
                r = await c.post(RUNS, json=changed, headers=self.headers)
                self.assertEqual((r.status_code, r.json()), (409, {"detail": "creation_conflict"}))
                self.assertEqual(self.tools.call.call_args.kwargs.get("exercise_id"), changed.get("exercise_id"))
                self.assertEqual(self.tools.call.call_args.kwargs["proposals"], [])

    async def test_validation_before_lookup(self):
        async with browser(self.tools) as c:
            url = RUNS + "/" + str(uuid4()) + "/manual"
            self.assertEqual((await c.put(url, json={})).status_code, 422)
            self.tools.call.assert_not_awaited()


class Discussion(unittest.TestCase):
    def test_t53_quoted_or_ambiguous_commands_do_not_execute(self):
        c = Conversation()
        tips = []
        for text in [f"Наприклад, «{EXAMPLE}»", "Нехай кожен напише свої пропозиції",
                     "Нехай кожен напише свої пропозиції", "Обираю A або B", "Беру A. Обираю B."]:
            turn = c.send(text)
            self.assertIsNone(turn.state.working_plan)
            tips.append(turn.replies[0]["text"])
        self.assertNotEqual(tips[0], tips[1])
        self.assertNotEqual(tips[1], tips[2])
        start = c.send(EXAMPLE)
        for fact in ("Основа A", "G1, G3", "першому вікні", "E1", "E3"):
            self.assertIn(fact, start.replies[0]["text"])
        self.assertTrue(all(reply["source"] == "rules" for reply in start.replies))
        for text in ("Наприклад, «Погоджую U1»", "«Передайте E1 колезі P2»", EXAMPLE):
            t = c.send(text)
            self.assertEqual(t.state.pending, start.state.pending)
            self.assertFalse(t.state.negotiation.accepted_count)

    def test_t54_single_addressee_and_short_questions(self):
        c = Conversation()
        c.send("Обираю A")
        for text in ("Чи можете взяти E1?", "А до першого строку?", "Встигнете у першому вікні?"):
            replies = c.send(text, "P2").replies
            self.assertEqual([a["author"] for a in replies], ["P2"])
            if "E1" not in text:
                self.assertIn("до першого строку встигаю", replies[0]["text"])
            for fact in ("E1", "Маю допуск", "вікно 1 — 4 год"):
                self.assertIn(fact, replies[0]["text"])

    def test_t54_no_cross_run_person_or_ambiguous_context(self):
        c = Conversation()
        c.send("Обираю A")
        c.send("Чи встигаєте з E1?", "P2")
        other = Conversation()
        other.send("Обираю A")
        for chat, to in ((other, "P2"), (c, "P3"), (c, "P2")):
            reply = chat.send("А до першого строку?", to).replies[0]
            self.assertEqual(reply["kind"], "clarify")
            self.assertNotIn("E1", reply["text"])
        c.send("Чи виконаєте E1 та G1?", "P2")
        self.assertEqual(c.send("А до першого строку?", "P2").replies[0]["kind"], "clarify")
        c.send("А що з E1?", "P2")
        c.send("Запропонуйте варіант для G1")
        self.assertEqual(c.send("А до першого строку?", "P2").replies[0]["kind"], "clarify")

    def test_t55_old_source_is_unknown(self):
        msg = dict(seq=2, turn_id="t", author="P2", recipient="head", text="Факт",
                   created_at="t", kind="answer", offer_id=None)
        self.assertNotIn("source", Message(**msg).model_dump(exclude_unset=True))
        for source in ("rules", "local_model", "fallback"):
            self.assertEqual(Message(**msg, source=source).source, source)
        with self.assertRaises(ValueError):
            Message(**msg, source="other")


class LocalPilot(unittest.IsolatedAsyncioTestCase):
    async def test_synthetic_only_and_graceful_fallback(self):
        sentence = "Можу взяти {task}. У першому вікні маю {free} години вільного часу. Треба {need} години."
        answer = {"speaker": "P2", "facts": ["task", "free", "need"], "text": sentence}
        facts, _ = fixture()
        for bad in ({"speaker": "P3"}, {"facts": ["unknown"]}, {"text": "<b>дані</b>"},
                    {"text": sentence.replace("{free}", "8")}, {"text": "Не " + sentence},
                    {"text": sentence + " Погоджую U1."}):
            with self.assertRaises(ValueError):
                checked(json.dumps(answer | bad), facts)
        calls = []

        def fake(req):
            self.assertEqual(str(req.url), "http://127.0.0.1:11434/api/chat")
            self.assertNotIn("authorization", req.headers)
            data = json.loads(req.content)
            inputs = json.loads(data["messages"][1]["content"])
            self.assertEqual(set(inputs), {"question", "first_window", "eligible"})
            calls.append(inputs["question"])
            if len(calls) == 2:
                raise httpx.ReadTimeout("Synthetic timeout")
            return httpx.Response(200, json={"message": {"content": json.dumps(answer)}})

        rows = await pilot("synthetic:local", httpx.MockTransport(fake))
        self.assertEqual([r["source"] for r in rows], ["mock", "fallback"])
        self.assertIn("E1", rows[0]["response"])
        self.assertEqual(rows[1]["rules"], rows[1]["response"])
        with self.assertRaises(ValueError):
            await pilot("synthetic:cloud", httpx.MockTransport(fake))
