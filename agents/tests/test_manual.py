"""Межа HTTP S3.2 без PostgreSQL. Перевірка відмов до підключення модулів."""

import unittest
from unittest.mock import AsyncMock
from uuid import uuid4

from agents.gateway import ToolError
from agents.manual import require_plans_visible
from agents.models import Run
from agents.planner import make_plan
from agents.tests.test_api import RUNS, browser
from agents.tests.test_s31 import example


class ManualBoundaryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.scenario = example("grant-01")
        self.run = {
            "run_id": str(uuid4()), "revision": 0, "status": "open", "rules_version": "2.0",
            "scenario": self.scenario.model_dump(), "mode": "human_first", "plans_visible": False,
            "manual": {"status": "pending", "source": None}, "proposals": [],
            "recommendations": [], "result": None,
            "negotiation": {"base_plan_id": None, "status": "ready", "summary": "", "accepted_count": 0},
        }
        self.plans = [make_plan(self.scenario, key).model_dump() for key in ("A", "B")]
        self.tools = AsyncMock()
        self.url = f"{RUNS}/{self.run['run_id']}"

    def test_gate_and_partial_visibility_metadata(self):
        with self.assertRaises(ToolError) as rejected:
            require_plans_visible(Run.model_validate(self.run))
        self.assertEqual(rejected.exception.code, "manual_required")
        visible = dict(self.run, mode="standard", plans_visible=True, proposals=self.plans)
        require_plans_visible(Run.model_validate(visible))
        del visible["mode"]
        with self.assertRaises(ValueError):
            Run.model_validate(visible)

    async def test_get_rejects_accidental_release(self):
        async with browser(self.tools) as c:
            for fields in (
                {"proposals": self.plans},
                {"plans_visible": True, "proposals": self.plans},
                {"mode": "standard"},
                {"manual": {"status": "pending", "source": "B"}},
                {"negotiation": {**self.run["negotiation"], "summary": "secret"}},
            ):
                self.tools.call.return_value = {**self.run, **fields}
                response = await c.get(self.url)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"detail": "mcp_unavailable"})

    async def test_create_cannot_silently_downgrade_mode(self):
        wrong = dict(self.run, mode="standard", plans_visible=True, proposals=self.plans)
        self.tools.call.side_effect = [self.run["scenario"], wrong]
        async with browser(self.tools) as c:
            response = await c.post(RUNS, json={"scenario_id": "grant-01", "mode": "human_first"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "mcp_unavailable"})
            self.assertEqual(self.tools.call.call_args.kwargs["mode"], "human_first")

    async def test_invalid_mode_is_rejected_before_mcp(self):
        async with browser(self.tools) as c:
            for mode in ("mock", "A", None, False):
                response = await c.post(RUNS, json={"scenario_id": "grant-01", "mode": mode})
                self.assertEqual(response.status_code, 422)
        self.tools.call.assert_not_awaited()

    async def test_no_private_fields_or_role_override(self):
        self.tools.call.return_value = dict(self.run, draft_revision=12, draft={"source": "B"})
        async with browser(self.tools, "education") as c:
            public = await c.get(self.url + "?mode=standard")
            self.assertNotIn("draft", public.json())
            self.assertNotIn("draft_revision", public.json())
            self.assertEqual(public.json()["proposals"], [])
            response = await c.get(self.url + "/manual?role=head", headers={"X-Role": "head"})
            self.assertEqual(response.status_code, 403)
            self.tools.call.assert_awaited_once()

    async def test_preview_uses_only_the_run_and_client_choices(self):
        self.tools.call.return_value = self.run
        async with browser(self.tools) as c:
            url = self.url + "/manual/preview"
            body = {"assignments": [], "source": "blank"}
            r = await c.post(url, json=body)
            self.assertEqual(r.status_code, 200)
            m = r.json()["metrics"]
            self.assertEqual((m["spent"], m["priority_total"], m["priority_ontime"]), (0, 6, 0))
            self.assertEqual(m["groups"]["G"], {"total": 3, "ontime": 0})
            self.assertFalse(m["grant_ready"])
            self.assertFalse(r.json()["can_finalize"])
            self.tools.call.assert_awaited_once_with("get_run", "run", run_id=self.run["run_id"])
            for item in [
                {"task_id": "G1", "staff_id": "P1", "window": True},
                {"task_id": "G1", "staff_id": "P1", "window": 1, "hours": 0},
            ]:
                self.assertEqual((await c.post(url, json={**body, "assignments": [item]})).status_code, 422)
