"""Synthetic sessions with real stdio and PostgreSQL. No external provider."""

import asyncio
import unittest
from uuid import uuid4

from agents.tests.integration_s32 import edit, task, versions
from agents.tests.integration_s4 import message
from agents.tests.integration_s5 import RUNS, Sessions
from agents.tests.integration_s61 import Isolated, RECOVER
from agents.tests.integration_s62 import POLL, vote
from agents.tests.test_api import browser


def headers():
    return {"Idempotency-Key": str(uuid4())}


def event(code, rev=1):
    return dict(event_code=code, expected_revision=rev)


async def fix(c, path):
    data = versions(0) | edit([task("E2", "P4", 2)])
    saved = await c.put(path+"/manual", json=data)
    saved.raise_for_status()
    fixed = await c.post(path+"/manual/finalize", json=versions(1))
    fixed.raise_for_status()
    return fixed.json()


async def send(c, path, text, rev):
    r = await c.post(path+"/chat/messages", json=message(text, rev))
    r.raise_for_status()
    return r.json()


class Changes(Sessions, unittest.IsolatedAsyncioTestCase):
    async def start(self, **more):
        r = await self.head.post(RUNS, json=dict(scenario_id="grant-01", **more))
        self.assertEqual(r.status_code, 201)
        return RUNS + "/" + r.json()["run_id"]

    async def test_t45_t47_t59(self):
        for code, pid, fact in [("alert", "P1", "ліміт — 3"), ("outage", "P3", "Взяти E3"),
                                ("absence", "P5", "Лише я маю допуск до G3"),
                                ("budget_cut", "P5", "Бюджет 10"), ("urgent_task", "P2", "X1")]:
            with self.subTest(code=code):
                path = await self.start(mode="human_first")
                await fix(self.head, path)
                await send(self.head, path, "Беремо за основу A. Чому грант не встигає?", 1)
                initial = await send(self.head, path, POLL, 2)
                for rev, text in enumerate(("Погоджую U1", "Запропонуйте варіант для G3",
                                            "Погоджую U2", "Завершую переговори"), 3):
                    await send(self.head, path, text, rev)
                original = await self.read_together(path)
                self.assertEqual(original["proposals"][-1]["plan_id"], "C")
                r = await self.head.post(path+"/events", headers=headers(), json=event(code, 7))
                self.assertEqual(r.status_code, 201, r.text[:150])
                child = RUNS + "/" + r.json()["run_id"]
                state = await self.read_together(child)
                self.assertEqual((state["proposals"], state["revision"], state["negotiation"]["accepted_count"]),
                                 ([], 0, 0))
                link = (await self.head.get(path+"/event")).json()
                self.assertEqual(link["event_code"], code)
                for c in self.clients:
                    self.assertEqual((await c.get(child+"/event")).json(), link)
                    self.assertEqual((await c.get(child+"/analysis")).json(), {"detail": "manual_required"})
                self.assertEqual((await self.head.get(child+"/chat")).status_code, 409)
                self.assertEqual((await self.head.get(child+"/manual")).json()["assignments"], [])
                fixed = await fix(self.head, child)
                self.assertEqual([p["plan_id"] for p in fixed["proposals"]], list("ABD"))
                self.assertEqual((await self.head.get(child+"/chat")).json()["messages"], [])
                await send(self.head, child, "Обираю A", 1)
                poll = await send(self.head, child, POLL, 2)
                who = lambda result: next(m["text"] for m in result["messages"][-5:] if m["author"] == pid)
                self.assertNotEqual(who(initial), who(poll))
                self.assertIn(fact, who(poll))
                r = await self.research.get(child+"/analysis")
                self.assertEqual(r.status_code, 200, r.text[:100])
                report = r.json()
                self.assertIsNone(report["summary"])
                by_id = {p["plan_id"]: p for p in report["adaptation"]}
                a = by_id["A"]
                metrics = a["revised_after"]["metrics"]
                self.assertEqual(report["baseline_revision"], 7)
                self.assertIsNone(by_id["C"]["revised_after"])
                if code == "budget_cut":
                    self.assertEqual((metrics["priority_ontime"], metrics["priority_assigned"], metrics["spent"]),
                                     (4, 5, 10))
                    self.assertAlmostEqual(a["revised_after"]["score"], 50.8333333, places=5)
                    self.assertEqual(a["unchanged_after"]["violations"][0]["excess"], 2)
                    self.assertIsNone(a["adaptation_gain"])
                    self.assertTrue(a["restored_admissibility"])
                    self.assertEqual(a["changed_task_ids"], ["G3"])
                elif code == "outage":
                    self.assertEqual((a["adaptation_gain"], a["changed_count"]), (0, 0))
                    self.assertEqual(by_id["C"]["unchanged_after"]["violations"][0]["staff_id"], "P3")
                elif code == "absence":
                    self.assertTrue(all("G3" in p["metrics"]["deferred"] for p in fixed["proposals"]))
                    self.assertFalse(metrics["grant_ready"])
                elif code == "urgent_task":
                    self.assertEqual(metrics["priority_total"], 7)
                    self.assertEqual(a["added_task_ids"], ["X1"])
                    self.assertEqual(a["common_priority"]["total"], 6)
                    self.assertEqual([group["total"] for group in metrics["groups"].values()], [3, 3])
                else:
                    self.assertFalse(metrics["grant_ready"])
                self.assertEqual(await self.read_together(path), original)

    async def test_t46_t48(self):
        profile = dict(ontime=50, coverage=20, balance=10, reserve=20)
        path = await self.start(weights=profile)
        url = path + "/events"
        key = headers()
        self.assertEqual((await self.head.get(path+"/event")).status_code, 404)
        self.assertEqual((await self.head.post(url, json=event("alert"))).status_code, 422)
        for c in self.clients[1:]:
            self.assertEqual((await c.post(url, headers=key, json=event("alert", 0))).status_code, 403)
        for body, code in [(event("alert", 0), "manual_required"), (event("unknown"), "invalid_event"),
                           (event("alert", 9), "stale_revision")]:
            self.assertEqual((await self.head.post(url, headers=key, json=body)).json(), {"detail": code})
        await fix(self.head, path)
        await send(self.head, path, "Обираю A", 1)
        self.assertEqual((await self.head.post(url, headers=key, json=event("alert", 2))).json(),
                         {"detail": "chat_open"})
        await send(self.head, path, "Завершую переговори", 2)
        self.assertEqual((await self.head.post(path+"/turns", json=vote(3))).status_code, 200)
        original = await self.read_together(path)
        replies = await asyncio.gather(*(self.head.post(url, headers=key, json=event("budget_cut", 4))
                                         for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in replies), [200, 201])
        self.assertEqual(replies[0].json(), replies[1].json())
        child = RUNS + "/" + replies[0].json()["run_id"]
        for route, h, data, error in [(url, key, event("outage", 4), "creation_conflict"),
                                       (url, headers(), event("alert", 4), "event_exists"),
                                       (child+"/events", headers(), event("alert", 0), "event_exists")]:
            r = await self.head.post(route, headers=h, json=data)
            self.assertEqual((r.status_code, r.json()), (409, {"detail": error}))
        await fix(self.head, child)
        self.assertEqual((await self.head.post(child+"/turns", json=vote(1))).status_code, 200)
        report = (await self.head.get(child+"/analysis")).json()
        self.assertEqual(report["weights"], profile)
        self.assertTrue(report["summary"]["adaptation"]["restored_admissibility"])
        self.assertNotIn("Ураховано строки", str(report))
        self.assertNotIn("C", [p["plan_id"] for p in report["adaptation"]])
        trial = await self.head.post(child+"/analysis/preview", json={"weights": dict.fromkeys(profile, 1)})
        self.assertIsNone(trial.json()["summary"])
        await self.tools.close()
        for c in self.clients:
            self.assertEqual((await c.get(child+"/analysis")).json(), report)
        self.assertEqual(await self.read_together(path), original)


class Recovery(Isolated):
    async def test_t46_crash_after_commit(self):
        async with browser(self.tools) as c:
            rid = (await c.post(RUNS, json={"scenario_id": "grant-01"})).json()["run_id"]
            path = RUNS + "/" + rid
            await fix(c, path)
            key = headers()
            for after in (False, True):
                with self.interrupt("create_event_run", after=after):
                    lost = await c.post(path+"/events", headers=key, json=event("urgent_task"))
                    self.assertEqual(lost.status_code, 503)
                recovered = await c.get(RECOVER, headers=key)
                self.assertEqual(recovered.status_code, 200 if after else 404)
            again = await c.post(path+"/events", headers=key, json=event("urgent_task"))
            self.assertEqual((again.status_code, again.json()), (200, recovered.json()))
