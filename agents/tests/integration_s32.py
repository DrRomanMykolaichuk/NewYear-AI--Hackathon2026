"""T25–T32 через FastAPI та справжній MCP S3.2 з ізольованим PostgreSQL 17."""

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agents.gateway import StdioTools, ToolError, server_parameters
from agents.tests.test_api import RUNS, browser


def task(tid, pid, window=1):
    return {"task_id": tid, "staff_id": pid, "window": window}


def versions(draft, shared=0):
    return {"expected_revision": shared, "expected_draft_revision": draft}


def edit(assignments, source="blank"):
    return {"source": source, "assignments": assignments}


WEEK_D = [
    task("C1", "P1"), task("C3", "P3"), task("C4", "P4"), task("M1", "P1"),
    task("M2", "P2"), task("R2", "P2"), task("R3", "P5"),
]


class ManualIntegration(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(prefix="agents-s32-")
        self.addCleanup(home.cleanup)
        params = server_parameters()
        params.env["DEPARTMENT_PG_HOME"] = str(Path(home.name) / "private-pg")
        self.tools = StdioTools(params, timeout=60)

    async def request(self, client, method, url, body=None, status=200, code=None):
        resp = await client.request(method, url, json=body)
        self.assertEqual(resp.status_code, status, resp.text[:180])
        self.assertEqual(resp.headers.get("cache-control"), "no-store")
        if code:
            self.assertEqual(resp.json(), {"detail": code})
        return resp.json()

    async def start(self, client, sid, mode=None):
        body = {"scenario_id": sid}
        if mode:
            body["mode"] = mode
        run = await self.request(client, "POST", RUNS, body, 201)
        path = f"{RUNS}/{run['run_id']}"
        self.assertEqual(run["mode"], mode or "standard")
        self.assertEqual(run["manual"], {"status": "pending", "source": None})
        self.assertEqual(run["revision"], 0)
        self.assertEqual(run["plans_visible"], mode != "human_first")
        self.assertEqual(run, await self.request(client, "GET", path))
        self.assertEqual([p["plan_id"] for p in run["proposals"]],
                         [] if mode == "human_first" else ["A", "B"])
        return path, run

    def check_fixed(self, run, source):
        self.assertEqual(run["manual"], {"status": "fixed", "source": source})
        self.assertEqual((run["status"], run["revision"], run["result"]), ("open", 1, None))
        self.assertTrue(run["plans_visible"])
        self.assertEqual([p["plan_id"] for p in run["proposals"]], ["A", "B", "D"])

    async def test_t25_t32_standard(self):
        async with browser(self.tools) as c:
            for sid, source in [("week-01", "A"), ("week-01", "B"),
                                ("course-01", "B"), ("grant-01", "A")]:
                path, run = await self.start(c, sid, None if source == "A" else "standard")
                url = path + "/manual"
                items = run["proposals"][0 if source == "A" else 1]["assignments"]
                if sid == "week-01" and source == "A":
                    after = [item for item in items if item["task_id"] != "C2"]
                    for choices, spent in [(items, 12), (after, 10), (WEEK_D, 14)]:
                        result = await self.request(c, "POST", url + "/preview", edit(choices, source))
                        self.assertEqual(result["metrics"]["spent"], spent)
                    items = WEEK_D
                saved = await self.request(c, "PUT", url, {**versions(0), **edit(items, source)})
                self.assertEqual((saved["revision"], saved["draft_revision"]), (0, 1))
                self.assertEqual(await self.request(c, "GET", path), run)
                result = await self.request(c, "POST", url + "/finalize", versions(1))
                self.check_fixed(result, source)
                self.assertEqual(result["proposals"][:2], run["proposals"])
                self.assertEqual(result["proposals"][2]["metrics"], saved["metrics"])
                self.assertEqual(await self.request(c, "GET", path), result)

    async def test_t26_t27_preview_and_t28_validation(self):
        async with browser(self.tools) as c:
            path, hidden = await self.start(c, "grant-01", "human_first")
            url = path + "/manual"
            original = await self.request(c, "GET", url)
            for source in ("A", "B"):
                await self.request(c, "POST", url + "/preview", edit([], source), 422, "invalid_input")
                await self.request(c, "PUT", url, {**versions(0), **edit([], source)}, 422, "invalid_input")
            for w, late in ((1, []), (2, ["G1"])):
                data = edit([task("G1", "P1", w)])
                out = await self.request(c, "POST", url + "/preview", data)
                self.assertTrue(out["can_finalize"])
                self.assertEqual((out["metrics"]["late"], out["metrics"]["spent"]), (late, 3))
                self.assertEqual(out["metrics"]["hours"]["P1"][str(w)], 4)
            await self.request(c, "POST", url + "/preview", edit([task("G1", "P2")]), 422, "ineligible")
            empty = await self.request(c, "POST", url + "/preview", edit([]))
            self.assertFalse(empty["can_finalize"])
            self.assertEqual(empty["metrics"], original["metrics"])
            self.assertEqual(await self.request(c, "GET", url), original)
            self.assertEqual(await self.request(c, "GET", path), hidden)

            path, _ = await self.start(c, "week-01")
            url = path + "/manual"
            draft = await self.request(c, "PUT", url, {**versions(0), **edit([])})
            await self.request(c, "POST", url + "/finalize", versions(1), 422, "empty_plan")
            c1, r1 = task("C1", "P1"), task("R1", "P1")
            for code, choices in [
                ("duplicate_task", [c1, c1]),
                ("unknown_id", [task("C10", "P1")]),
                ("ineligible", [task("C1", "P5")]),
                ("invalid_window", [task("C1", "P1", 2)]),
                ("hours_exceeded", [r1, task("M1", "P1")]),
                ("budget_exceeded", [r1, task("R2", "P2"), task("R3", "P5"),
                                     task("C3", "P3"), task("M2", "P2")]),
            ]:
                await self.request(c, "PUT", url, {**versions(1), **edit(choices)}, 422, code)
            for forbidden in ({"metrics": {}}, {"actor_role": "head"}, {"mode": "standard"}):
                await self.request(c, "PUT", url, {**versions(1), **edit([c1]), **forbidden},
                                   422, "invalid_input")
            self.assertEqual(await self.request(c, "GET", url), draft)
            await self.request(c, "PUT", url, {**versions(1), **edit([c1])})
            await self.request(c, "POST", url + "/finalize", {**versions(2), **edit([r1])},
                               422, "invalid_input")
            fixed = await self.request(c, "POST", url + "/finalize", versions(2))
            self.assertEqual(fixed["proposals"][2]["assignments"], [c1])
            self.assertEqual(len(fixed["proposals"][2]["metrics"]["deferred"]), 8)

    async def test_t29_private_draft_survives_restart(self):
        async with browser(self.tools) as c:
            path, hidden = await self.start(c, "course-01", "human_first")
            url = path + "/manual"
            for version, pid, w in ((0, "P2", 2), (1, "P1", 1)):
                data = {**versions(version), **edit([task("N1", pid, w)])}
                saved = await self.request(c, "PUT", url, data)
                self.assertEqual(saved["metrics"]["late"], ["N1"] if w == 2 else [])
            self.assertEqual((saved["revision"], saved["draft_revision"]), (0, 2))
        for role in ("research", "education"):
            async with browser(self.tools, role) as c:
                public = await self.request(c, "GET", path)
                self.assertEqual(public, {**hidden, "my_role": role, "active_roles": [role]})
                for method, suffix, body in [
                    ("GET", "", None), ("POST", "/preview", edit([])),
                    ("PUT", "", {**versions(2), **edit([])}), ("POST", "/finalize", versions(2)),
                ]:
                    await self.request(c, method, url + suffix, body, 403, "forbidden")
        async with browser(self.tools) as c:
            self.assertEqual(await self.request(c, "GET", url), saved)
            self.assertEqual(await self.request(c, "GET", path), hidden)

    async def test_t30_conflicting_writes(self):
        async with browser(self.tools) as c:
            path, _ = await self.start(c, "week-01", "human_first")
            url = path + "/manual"
            await self.request(c, "PUT", url, {**versions(0, 1), **edit([])}, 409, "stale_revision")
            writes = await asyncio.gather(*(
                c.put(url, json={**versions(0), **edit([assignment])}) for assignment in WEEK_D[:2]
            ))
            self.assertCountEqual([r.status_code for r in writes], [200, 409])
            saved = next(r.json() for r in writes if r.status_code == 200)
            await self.request(c, "POST", url + "/finalize", versions(0), 409, "stale_draft")
            results = await asyncio.gather(*(c.post(url + "/finalize", json=versions(1)) for _ in range(2)))
            self.assertCountEqual([r.status_code for r in results], [200, 409])
            fixed = await self.request(c, "GET", path)
            self.check_fixed(fixed, "blank")
            self.assertEqual(fixed["proposals"][2]["assignments"], saved["assignments"])
            await self.request(c, "PUT", url, {**versions(1, 1), **edit([])}, 409, "manual_fixed")
            await self.request(c, "POST", url + "/finalize", versions(1, 1), 409, "manual_fixed")

    async def test_t31_atomic_publication(self):
        call = self.tools.call

        async def interrupt(name, field, **kwargs):
            if name == "finalize_manual_plan":
                raise ToolError()
            return await call(name, field, **kwargs)

        async with browser(self.tools) as c:
            for sid, choices in [
                ("week-01", WEEK_D), ("grant-01", [task("G1", "P1", 2)]),
                ("course-01", [task("N1", "P1")]),
            ]:
                path, hidden = await self.start(c, sid, "human_first")
                url = path + "/manual"
                saved = await self.request(c, "PUT", url, {**versions(0), **edit(choices)})
                with patch.object(self.tools, "call", interrupt):
                    await self.request(c, "POST", url + "/finalize", versions(1), 503, "mcp_unavailable")
                self.assertEqual(await self.request(c, "GET", path), hidden)
                self.assertEqual(await self.request(c, "GET", url), saved)
                result = await self.request(c, "POST", url + "/finalize", versions(1))
                self.check_fixed(result, "blank")
                self.assertEqual(await self.request(c, "GET", path), result)
                plan = result["proposals"][2]
                self.assertEqual(plan["assignments"], choices)
                self.assertEqual(plan["metrics"], saved["metrics"])
                if sid == "week-01":
                    m = plan["metrics"]
                    self.assertEqual((m["priority_ontime"], m["spent"], m["deferred"]), (7, 14, ["C2", "R1"]))
                    self.assertEqual(m["completed"], {"teaching": 3, "research": 2, "mentoring": 2})
                    self.assertEqual(sum(h["1"] for h in m["hours"].values()), 28)
                    self.assertAlmostEqual(m["spread_pp"], 100/3)
                new_path, _ = await self.start(c, sid, "human_first")
                fresh = await self.request(c, "GET", new_path + "/manual")
                self.assertEqual((fresh["assignments"], fresh["draft_revision"]), ([], 0))
