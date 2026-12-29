"""Тестовий процес MCP без PostgreSQL. Запускається виключно тестами."""

import json
import os
import sys
from pathlib import Path
from uuid import uuid4

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import Settings

# У SDK 1.29 тип lifespan посилається на FastMCP до оголошення класу.
Settings.model_rebuild()
server = FastMCP("agents-s2-test", log_level="WARNING")
scratch = Path(sys.argv[1])
catalog = Path(__file__).resolve().parents[2] / "mcp_db/data/week-01.json"
week = json.loads(catalog.read_text(encoding="utf-8"))


def record(tool):
    with (scratch / "calls").open("a", encoding="utf-8") as out:
        print(os.getpid(), tool, file=out)
    if (scratch / "disconnect").exists():
        os._exit(1)  # Імітація аварійного завершення дочірнього процесу.


@server.tool()
def list_scenarios() -> dict:
    record("list_scenarios")
    return {"ok": True, "scenarios": [{k: week[k] for k in ("id", "title", "event")}]}


@server.tool(structured_output=False)
def get_scenario(scenario_id: str) -> str:
    record("get_scenario")
    if scenario_id != week["id"]:
        return json.dumps({"ok": False, "error": "not_found"})
    return json.dumps({"ok": True, "scenario": week})


@server.tool()
def create_run(scenario_id: str, rules_version: str, proposals: list[dict], actor_role: str) -> dict:
    record("create_run")
    if actor_role != "head":
        return {"ok": False, "error": "forbidden"}
    if (
        scenario_id != week["id"]
        or rules_version != "2.0"
        or [p["plan_id"] for p in proposals] != ["A", "B"]
    ):
        return {"ok": False, "error": "invalid_input"}
    run = {
        "run_id": str(uuid4()),
        "revision": 0,
        "status": "open",
        "rules_version": rules_version,
        "scenario": week,
        "proposals": proposals,
        "result": None,
        "recommendations": [],
        "negotiation": {
            "base_plan_id": None,
            "status": "explain_only",
            "summary": "",
            "accepted_count": 0,
        },
    }
    (scratch / run["run_id"]).write_text(json.dumps(run), encoding="utf-8")
    if (scratch / "lost_reply").exists():
        os._exit(1)  # Імітація аварійного завершення дочірнього процесу.
    return {"ok": True, "run": run}


@server.tool()
def get_run(run_id: str) -> dict:
    record("get_run")
    path = scratch / run_id
    if not path.is_file():
        return {"ok": False, "error": {"code": "not_found"}}
    run = json.loads(path.read_text(encoding="utf-8"))
    # Навмисно зайві поля для перевірки межі HTTP.
    run["messages"] = ["private"]
    run["negotiation"]["messages"] = ["private"]
    return {"ok": True, "run": run}


if __name__ == "__main__":
    server.run(transport="stdio")
