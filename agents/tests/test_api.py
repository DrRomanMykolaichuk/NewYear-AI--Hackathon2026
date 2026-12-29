import asyncio
import json
import sys
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from mcp import StdioServerParameters

from agents.app import create_app
from agents.gateway import ROOT, StdioTools, ToolError, server_parameters

API = "/api/v2"
RUNS = API + "/runs"
CREATE = {"scenario_id": "week-01"}


@asynccontextmanager
async def browser(tools, role="head"):
    app = create_app(role=role, tools=tools)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client


class ApiTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.tools = StdioTools(
            StdioServerParameters(
                command=sys.executable,
                args=["-B", str(Path(__file__).with_name("stdio_fixture.py")), temp.name],
            )
        )

    def calls(self):
        return (self.tmp / "calls").read_text().splitlines()

    def test_private_cluster_settings(self):
        env = {"DEPARTMENT_PG_HOME": str(self.tmp / "pg"), "PORTABLE_PG_BIN": "/bin"}
        with patch.dict("os.environ", dict(env, GITHUB_TOKEN="not-for-mcp", AGENTS_S2_ROLE="head")):
            params = server_parameters()
        self.assertEqual(params.env, env)
        self.assertEqual(params.args[-2:], ["-m", "mcp_db.server"])

    async def test_creation_and_reload_over_stdio(self):
        async with browser(self.tools) as client:
            self.assertEqual((await client.get(API + "/me")).json(), {"my_role": "head"})
            catalog = await client.get(API + "/scenarios")
            self.assertEqual(catalog.status_code, 200, catalog.text)
            self.assertEqual([s["id"] for s in catalog.json()], ["week-01"])
            response = await client.post(RUNS, json=CREATE)
            self.assertEqual(response.status_code, 201, response.text)
            run = response.json()
            uid = str(UUID(run["run_id"]))
            self.assertEqual(run["rules_version"], 2)
            stored = json.loads((self.tmp / uid).read_text(encoding="utf-8"))
            self.assertEqual(stored["rules_version"], "2.0")
            self.assertEqual([p["plan_id"] for p in run["proposals"]], ["A", "B"])
            self.assertEqual([p["metrics"]["spent"] for p in run["proposals"]], [12, 14])
            self.assertEqual(
                (run["revision"], run["status"], run["my_role"], run["active_roles"]),
                (0, "open", "head", ["head"]),
            )
            self.assertEqual((run["recommendations"], run["result"]), ([], None))
            page = await client.get("/?run=" + uid)
            self.assertEqual(page.content, (ROOT / "web/index.html").read_bytes())
            self.assertEqual((await client.get(f"{RUNS}/{uid}")).json(), run)
            self.assertEqual(len({line.split()[0] for line in self.calls()}), 1)
            self.assertEqual(
                [line.split()[1] for line in self.calls()],
                ["list_scenarios", "get_scenario", "create_run", "get_run"],
            )

    async def test_concurrent_runs_and_recovery(self):
        async with browser(self.tools) as client:
            responses = await asyncio.gather(*(client.post(RUNS, json=CREATE) for _ in range(2)))
            first, second = [r.json() for r in responses]
            self.assertNotEqual(first["run_id"], second["run_id"])
            self.assertEqual(first["proposals"], second["proposals"])
            url = RUNS + "/" + first["run_id"]
            marker = self.tmp / "disconnect"
            marker.touch()
            response = await client.get(url)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "mcp_unavailable"})
            marker.unlink()
            self.assertEqual((await client.get(url)).json(), first)
            self.assertEqual(len({line.split()[0] for line in self.calls()}), 2)
            self.assertEqual(sum(line.endswith(" create_run") for line in self.calls()), 2)

    async def test_no_write_retry_on_lost_response(self):
        (self.tmp / "lost_reply").touch()
        async with browser(self.tools) as client:
            response = await client.post(RUNS, json=CREATE)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "mcp_unavailable"})
            self.assertEqual(sum(line.endswith(" create_run") for line in self.calls()), 1)

    async def test_access_and_input(self):
        for role in (None, "education", "research"):
            async with browser(self.tools, role) as client:
                result = await client.post(
                    RUNS + "?role=head", json=CREATE, headers={"X-Role": "head"}
                )
                self.assertEqual(result.status_code, 403 if role else 401)
        async with browser(self.tools) as client:
            for body in (
                {},
                {**CREATE, "actor_role": "head"},
                {**CREATE, "proposals": []},
                {**CREATE, "metrics": {}},
                {"scenario_id": 1},
            ):
                response = await client.post(RUNS, json=body)
                self.assertEqual(
                    (response.status_code, response.json()), (422, {"detail": "invalid_input"})
                )
            self.assertEqual((await client.get(RUNS + "/invalid")).status_code, 422)
            self.assertEqual(
                (await client.post(RUNS, json={"scenario_id": "missing"})).status_code, 404
            )
            self.assertFalse((self.tmp / "calls").exists())

    async def test_not_found_and_malformed_snapshot(self):
        async with browser(self.tools, "education") as client:
            uid = str(uuid4())
            response = await client.get(f"{RUNS}/{uid}")
            self.assertEqual((response.status_code, response.json()), (404, {"detail": "not_found"}))
            (self.tmp / uid).write_text(json.dumps({"negotiation": {}, "run_id": uid}))
            response = await client.get(f"{RUNS}/{uid}")
            self.assertEqual(
                (response.status_code, response.json()), (503, {"detail": "mcp_unavailable"})
            )

    async def test_timeout(self):
        tools = StdioTools(
            StdioServerParameters(command=sys.executable, args=["-c", "import time; time.sleep(10)"]),
            timeout=0.2,
        )
        async with browser(tools) as client:
            result = await asyncio.wait_for(client.get(API + "/scenarios"), timeout=5)
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json(), {"detail": "mcp_unavailable"})

    async def test_s2_mcp_does_not_get_local_scenario_fallback(self):
        async with browser(self.tools) as client:
            for sid in ("grant-01", "course-01"):
                response = await client.post(RUNS, json={"scenario_id": sid})
                self.assertEqual((response.status_code, response.json()), (404, {"detail": "not_found"}))
            self.assertEqual([line.split()[1] for line in self.calls()], ["get_scenario"] * 2)

    async def test_corrupt_metrics_are_not_served(self):
        async with browser(self.tools) as client:
            run = (await client.post(RUNS, json=CREATE)).json()
            uid = run["run_id"]
            path = self.tmp / uid
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["proposals"][0]["metrics"]["spent"] += 1
            path.write_text(json.dumps(raw), encoding="utf-8")
            response = await client.get(f"{RUNS}/{uid}")
            self.assertEqual(
                (response.status_code, response.json()), (503, {"detail": "mcp_unavailable"})
            )
            self.assertEqual([line.split()[1] for line in self.calls()].count("create_run"), 1)

    async def test_wrong_scenario_cannot_start_a_run(self):
        class WrongCatalog:
            async def call(self, name, field, **arguments):
                week = json.loads((ROOT / "mcp_db/data/week-01.json").read_text(encoding="utf-8"))
                if name == "list_scenarios":
                    return [week, week]
                if name == "get_scenario":
                    return week
                raise AssertionError("Unexpected write")

            async def close(self):
                pass

        async with browser(WrongCatalog()) as client:
            self.assertEqual((await client.get(API + "/scenarios")).status_code, 503)
            response = await client.post(RUNS, json={"scenario_id": "grant-01"})
            self.assertEqual(response.status_code, 503)

    async def test_read_only_role_and_wrong_run(self):
        async with browser(self.tools) as client:
            original = (await client.post(RUNS, json=CREATE)).json()
        uid = original["run_id"]
        async with browser(self.tools, "research") as client:
            view = (await client.get(f"{RUNS}/{uid}")).json()
            self.assertEqual(view["my_role"], "research")
            self.assertEqual(view["proposals"], original["proposals"])
            self.assertNotIn("messages", view)
            wrong = str(uuid4())
            (self.tmp / wrong).write_bytes((self.tmp / uid).read_bytes())
            self.assertEqual((await client.get(f"{RUNS}/{wrong}")).status_code, 503)
            self.assertEqual(sum(line.endswith(" create_run") for line in self.calls()), 1)

    async def test_error_codes(self):
        class Reject(StdioTools):
            async def call(self, *args, **kwargs):
                raise ToolError(self.code)

        tools = Reject(self.tools.params)
        async with browser(tools) as client:
            for code, expected in [
                ("metrics_mismatch", 422),
                ("stale_revision", 409),
                ("private", 503),
            ]:
                tools.code = code
                result = await client.post(RUNS, json=CREATE)
                self.assertEqual(result.status_code, expected)
                self.assertEqual(
                    result.json(), {"detail": code if expected != 503 else "mcp_unavailable"}
                )
