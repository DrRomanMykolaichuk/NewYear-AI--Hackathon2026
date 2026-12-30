"""S6.2. Три сесії з імітацією OAuth, справжній MCP stdio та окрема PostgreSQL 17."""

import asyncio
import unittest
from unittest.mock import patch
from uuid import uuid4

from agents.tests.integration_s32 import edit, task, versions
from agents.tests.integration_s4 import message
from agents.tests.integration_s5 import RUNS, Sessions

WEIGHTS = dict(ontime=45, coverage=25, reserve=15, balance=15)
POLL = "Нехай кожен скаже, що заважає вкластися у строк і що він може взяти на себе."


def vote(rev, plan="A"):
    return dict(expected_revision=rev, plan_id=plan, reason="  Ураховано строки  ")


def scores(result):
    return {p["plan_id"]: round(p["score"], 1) for p in result["plans"]}


class Decisions(Sessions, unittest.IsolatedAsyncioTestCase):
    async def start(self, **extra):
        result = await self.head.post(RUNS, json=dict(scenario_id="grant-01", **extra))
        self.assertEqual(result.status_code, 201, result.text[:70])
        return RUNS + "/" + result.json()["run_id"]

    async def test_t16_t18_t20(self):
        path = await self.start()
        rec, final = path+"/recommendation", path+"/turns"
        self.assertEqual((await self.head.put(rec, json=vote(0))).status_code, 403)
        self.assertEqual((await self.education.post(final, json=vote(0))).status_code, 403)
        forged = await self.education.put(rec, json=vote(0) | {"actor_role": "research"})
        self.assertEqual(forged.status_code, 422)
        clients = self.clients[1:]
        results = await asyncio.gather(*(c.put(rec, json=vote(0, p)) for c, p in zip(clients, "AB")))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        lost = next(i for i, r in enumerate(results) if r.status_code == 409)
        rev = (await self.read_together(path))["revision"]
        retry = await clients[lost].put(rec, json=vote(rev, "AB"[lost]))
        self.assertEqual(retry.status_code, 200)
        board = await self.read_together(path)
        self.assertEqual({r["role"]: r["plan_id"] for r in board["recommendations"]},
                         {"education": "A", "research": "B"})
        results = await asyncio.gather(*(self.head.post(final, json=vote(2, p)) for p in "AB"))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        state = await self.read_together(path)
        self.assertEqual((state["status"], state["revision"]), ("approved", 3))
        self.assertEqual(state["result"]["reason"], "Ураховано строки")
        summary = (await self.research.get(path+"/analysis")).json()["summary"]
        self.assertEqual(summary["plan_id"], state["result"]["plan_id"])
        self.assertEqual((await self.head.post(final, json=vote(3))).status_code, 409)
        self.assertEqual((await self.education.put(rec, json=vote(3))).status_code, 409)
        await self.tools.close()
        self.assertEqual(await self.read_together(path), state)
        self.assertNotEqual(await self.start(), path)

    async def test_t42_t43_t44_t56_t57(self):
        path = await self.start(mode="human_first", weights=WEIGHTS)
        url, chat = path+"/analysis", path+"/chat/messages"
        trial = url+"/preview"
        for r in (await self.head.get(url), await self.research.post(trial, json={"weights": WEIGHTS}),
                  await self.head.post(path+"/turns", json=vote(0)),
                  await self.research.put(path+"/recommendation", json=vote(0))):
            self.assertEqual(r.status_code, 409)
        body = versions(0) | edit([task("E1", "P2")])
        self.assertEqual((await self.head.put(path+"/manual", json=body)).status_code, 200)
        fixed = (await self.head.post(path+"/manual/finalize", json=versions(1))).json()
        self.assertEqual(list(scores((await self.head.get(url)).json())), list("ABD"))
        rev = 1

        async def send(text, recipient="all"):
            nonlocal rev
            body = message(text, rev, recipient)
            r = await self.head.post(chat, json=body)
            self.assertEqual(r.status_code, 200, r.text[:60])
            rev += 1
            self.assertEqual(r.json()["revision"], rev)
            self.assertEqual((await self.head.post(chat, json=body)).json(), r.json())
            return [m for m in r.json()["messages"] if m["turn_id"] == body["turn_id"]][1:]

        await send("Беремо за основу A. Чому грант не встигає?")
        blocked = await self.head.post(path+"/turns", json=vote(rev))
        self.assertEqual(blocked.json(), {"detail": "chat_open"})
        first = await send(POLL)
        self.assertEqual([r["author"] for r in first], ["P1", "P2", "P3", "P4", "P5"])
        self.assertTrue(all(r["kind"] == "answer" and r["source"] == "rules" for r in first))
        for text in ("Так", "«Погоджую U1»", "Хто підтримує варіант, а хто має зауваження?"):
            await send(text)
            self.assertEqual((await self.read_together(path))["negotiation"]["accepted_count"], 0)
        await send("Погоджую U1")
        second = await send(POLL)
        self.assertNotEqual(first[1]["text"], second[1]["text"])
        self.assertIn("E1", second[1]["text"])
        directed = await send(POLL, "P4")
        self.assertEqual([r["author"] for r in directed], ["P4"])
        self.assertIn("G2", directed[0]["text"])
        for text in ("Запропонуйте варіант для G3", "Погоджую U2", "Завершую переговори"):
            await send(text)
        board = await self.read_together(path)
        self.assertEqual(board["proposals"][:3], fixed["proposals"])
        self.assertNotIn("messages", board)
        result = (await self.education.get(url)).json()
        self.assertEqual(list(scores(result)), list("ABDC"))
        a = result["plans"][0]
        for pid, hours in (("P1", 4), ("P2", 0)):
            self.assertEqual((a["hours"][pid]["1"], a["capacity"][pid]["1"]), (hours, 4))
        double = {k: v*2 for k, v in WEIGHTS.items()}
        for weights, expected in ((WEIGHTS, [55, 39.2, 80]), (double, [55, 39.2, 80]),
                                  (dict.fromkeys(WEIGHTS, 0) | {"ontime": 100}, [66.7, 50, 100])):
            reply = await self.head.post(trial, json={"weights": weights})
            values = scores(reply.json())
            self.assertEqual([values[p] for p in "ABC"], expected)
            self.assertIsNone(reply.json()["summary"])
        for invalid in (dict.fromkeys(WEIGHTS, 0), {"ontime": 2}, None,
                        WEIGHTS | {"reserve": -1}, WEIGHTS | {"balance": True}):
            r = await self.head.post(trial, json={"weights": invalid})
            self.assertEqual((r.status_code, r.json()["detail"]), (422, "invalid_weights"))
        self.assertEqual((await self.head.get(url)).json(), result)
        self.assertEqual(await self.read_together(path), board)
        self.assertEqual((await self.head.post(path+"/turns", json=vote(rev, "C"))).status_code, 200)
        self.assertEqual((await self.head.get(url)).json()["summary"]["score"], 80)
        dialogue = (await self.head.get(path+"/chat")).json()
        await self.tools.close()
        self.assertEqual((await self.head.get(path+"/chat")).json(), dialogue)

    async def test_t19_stale_response(self):
        path = await self.start()
        started, release = asyncio.Event(), asyncio.Event()

        async def pause(*args):
            started.set()
            await release.wait()
            return "rules"

        with patch("agents.app.suggest_question", pause):
            pending = asyncio.create_task(self.head.post(path+"/chat/messages", json=message("Обираю A", 0)))
            try:
                await asyncio.wait_for(started.wait(), timeout=5)
                self.assertEqual((await self.read_together(path))["revision"], 0)
                update = await self.education.put(path+"/recommendation", json=vote(0))
                self.assertEqual(update.status_code, 200)
            finally:
                release.set()
            self.assertEqual((await pending).status_code, 409)
        self.assertEqual((await self.head.get(path+"/chat")).json()["messages"], [])

    async def test_profile_recovery(self):
        headers = {"Idempotency-Key": str(uuid4())}
        data = dict(scenario_id="grant-01", weights=WEIGHTS | {"reserve": 42})
        created = await self.head.post(RUNS, headers=headers, json=data)
        self.assertEqual(created.status_code, 201)
        retry = await self.head.post(RUNS, headers=headers, json=data)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(created.json()["run_id"], retry.json()["run_id"])
        changed = await self.head.post(RUNS, headers=headers, json=data | {"weights": WEIGHTS})
        self.assertEqual(changed.status_code, 409)
        url = RUNS + "/" + created.json()["run_id"] + "/analysis"
        self.assertEqual((await self.research.get(url)).json()["weights"], data["weights"])
