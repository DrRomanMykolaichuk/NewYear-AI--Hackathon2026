"""Окремий прогін після підключення mcp_db S3.1. Потрібен PostgreSQL 17."""

import tempfile
import unittest
from pathlib import Path
from uuid import UUID

from agents.gateway import StdioTools, server_parameters
from agents.models import Run
from agents.tests.test_api import API, RUNS, browser
from agents.tests.test_s31 import check_reference


class IntegratedRunTest(unittest.IsolatedAsyncioTestCase):
    async def test_create_read_and_restart(self):
        with tempfile.TemporaryDirectory(prefix="agents-s31-") as tmp:
            # Не підключаємося до робочої БД, навіть якщо її вказано в оточенні.
            params = server_parameters()
            params.env["DEPARTMENT_PG_HOME"] = str(Path(tmp) / "pg")
            snapshots = {}
            async with browser(StdioTools(params, timeout=60)) as client:
                catalog = await client.get(API + "/scenarios")
                self.assertEqual(catalog.status_code, 200, catalog.text)
                self.assertCountEqual(
                    [s["id"] for s in catalog.json()], ["week-01", "grant-01", "course-01"]
                )
                for sid in ("week-01", "grant-01", "course-01", "week-01"):
                    response = await client.post(RUNS, json={"scenario_id": sid})
                    self.assertEqual(response.status_code, 201, response.text)
                    snapshot = response.json()
                    run = Run.model_validate(snapshot)
                    self.assertEqual(run.scenario.id, sid)
                    self.assertNotIn(run.run_id, snapshots)
                    self.assertEqual(snapshot["rules_version"], 2)
                    self.assertEqual([p.plan_id for p in run.proposals], ["A", "B"])
                    if sid == "week-01":
                        summary = [(p.metrics.priority_ontime, p.metrics.spent) for p in run.proposals]
                        self.assertEqual(summary, [(7, 12), (5, 14)])
                    else:
                        for plan in run.proposals:
                            check_reference(self, sid, plan)
                    snapshots[run.run_id] = snapshot
                    self.assertEqual((await client.get(f"{RUNS}/{run.run_id}")).json(), snapshot)

            # Новий застосунок, процес MCP і повторний старт того самого тестового кластера.
            async with browser(StdioTools(params, timeout=60)) as client:
                for uid, snapshot in snapshots.items():
                    response = await client.get(f"{RUNS}/{uid}")
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(UUID(response.json()["run_id"]), uid)
                    self.assertEqual(response.json(), snapshot)
