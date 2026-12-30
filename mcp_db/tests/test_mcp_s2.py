"""T03: real MCP stdio round trip and persistence across restart."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_db.validators import calculate_metrics

ROOT = Path(__file__).resolve().parents[2]


async def call(session, name, arguments=None):
    result = await session.call_tool(name, arguments or {})
    assert not result.isError, name
    payload = result.structuredContent
    assert isinstance(payload, dict), name
    assert payload.get("ok") is True, name
    return payload


def proposals(scenario):
    plans = []
    for pid, pairs in [
        ("A", "C1:P1 C2:P2 C3:P3 C4:P4 M1:P1 M2:P2 R3:P5"),
        ("B", "R1:P1 R2:P2 R3:P4 M1:P3 M2:P2"),
    ]:
        assignments = [
            {"task_id": t, "staff_id": p, "window": 1}
            for t, p in (pair.split(":") for pair in pairs.split())
        ]
        plans.append({"plan_id": pid, "title": pid, "reason": "Контрольний план",
                      "assignments": assignments,
                      "metrics": calculate_metrics(scenario, assignments), "notes": []})
    return plans


class MCPIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_restart(self):
        with tempfile.TemporaryDirectory(prefix="department-t03-") as tmp:
            params = StdioServerParameters(
                command=sys.executable, args=["-m", "mcp_db.server"],
                cwd=str(ROOT), env={**os.environ, "DEPARTMENT_PG_HOME": str(Path(tmp) / "cluster")},
            )
            saved = []
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertEqual({t.name for t in tools.tools}, {"list_scenarios","get_scenario","create_run","get_run","get_manual_draft","save_manual_draft","finalize_manual_plan","get_dialogue","append_turn","save_recommendation","commit_turn","get_creation","get_exercise_conditions","get_analysis_context","preview_event","create_event_run","get_event"})
                    catalog = (await call(session, "list_scenarios"))["scenarios"]
                    self.assertEqual([s["id"] for s in catalog], ["course-01","grant-01","week-01"])
                    scenario = (await call(session, "get_scenario", {"scenario_id":"week-01"}))["scenario"]
                    self.assertEqual((len(scenario["staff"]),len(scenario["tasks"]),scenario["budget"]), (5,9,14))
                    plans = proposals(scenario)
                    self.assertEqual([p["metrics"]["spent"] for p in plans], [12,14])
                    self.assertEqual([sum(sum(v.values()) for v in p["metrics"]["hours"].values()) for p in plans], [28,22])
                    for _ in range(2):
                        run = (await call(session, "create_run", {"scenario_id":"week-01","rules_version":"2.0","proposals":plans,"actor_role":"head"}))["run"]
                        self.assertEqual(run["revision"], 0)
                        self.assertEqual(run["scenario"], scenario)
                        saved.append(run)
                    self.assertNotEqual(saved[0]["run_id"], saved[1]["run_id"])
                    for run in saved:
                        self.assertEqual((await call(session,"get_run",{"run_id":run["run_id"]}))["run"],run)
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    self.assertEqual((await call(session,"list_scenarios"))["scenarios"],catalog)
                    for run in saved:
                        self.assertEqual((await call(session,"get_run",{"run_id":run["run_id"]}))["run"],run)


if __name__ == "__main__":
    unittest.main()
