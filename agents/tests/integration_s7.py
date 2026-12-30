"""Rehearse T24 with three synthetic OAuth sessions. T15/T24 require people."""

import unittest

from agents.tests.integration_s5 import RUNS, ROLES, Sessions
from agents.tests.integration_s62 import POLL, scores, vote
from agents.tests.integration_s63 import event, fix, headers, send


class Rehearsal(Sessions, unittest.IsolatedAsyncioTestCase):
    async def test_one_shared_decision_and_followup(self):
        r = await self.head.post(RUNS, json={"scenario_id": "grant-01", "mode": "human_first"})
        self.assertEqual(r.status_code, 201)
        path = RUNS + "/" + r.json()["run_id"]
        self.assertEqual((await self.read_together(path))["proposals"], [])
        self.assertEqual((await self.head.get(path)).json()["active_roles"], list(ROLES))
        await fix(self.head, path)
        fixed = await self.read_together(path)
        for rev, client, pid in [(1, self.education, "A"), (2, self.research, "B")]:
            r = await client.put(path+"/recommendation", json=vote(rev, pid))
            self.assertEqual(r.status_code, 200)
        for rev, text in enumerate(("Беремо за основу A. Чому грант не встигає?", POLL,
                                    "Погоджую U1", POLL, "Запропонуйте варіант для G3",
                                    "Погоджую U2", "Завершую переговори"), 3):
            await send(self.head, path, text, rev)
        board = await self.read_together(path)
        self.assertEqual(board["proposals"][:3], fixed["proposals"])
        self.assertEqual(len(board["recommendations"]), 2)
        self.assertEqual(board["negotiation"]["accepted_count"], 2)
        self.assertEqual((await self.head.post(path+"/turns", json=vote(10, "C"))).status_code, 200)
        result = await self.read_together(path)
        self.assertEqual(result["result"]["plan_id"], "C")
        self.assertEqual(result["revision"], 11)
        await self.tools.close()
        self.assertEqual(await self.read_together(path), result)
        for c in self.clients:
            report = (await c.get(path+"/analysis")).json()
            self.assertEqual(scores(report)["C"], 80)
            self.assertEqual(report["summary"]["priority_ontime"], 6)
        child = await self.head.post(path+"/events", headers=headers(), json=event("absence", 11))
        self.assertEqual(child.status_code, 201)
        next_path = RUNS + "/" + child.json()["run_id"]
        self.assertEqual((await self.read_together(next_path))["proposals"], [])
        await fix(self.head, next_path)
        self.assertEqual((await self.head.post(next_path+"/turns", json=vote(1))).status_code, 200)
        for c in self.clients:
            summary = (await c.get(next_path+"/analysis")).json()["summary"]
            self.assertFalse(summary["grant_ready"])
            self.assertTrue(summary["adaptation"]["restored_admissibility"])
        self.assertEqual(await self.read_together(path), result)
