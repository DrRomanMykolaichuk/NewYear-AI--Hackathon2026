"""S2 MCP entry point: python -m mcp_db.server."""
import logging
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from .cluster import running_cluster
from .database import Store
from .validators import validate_initial_plans

logger = logging.getLogger(__name__)


def build_server(store: Store) -> FastMCP:
    mcp = FastMCP("virtual-department-data")

    @mcp.tool()
    def list_scenarios() -> dict[str, Any]:
        """Return the available scenario catalog."""
        return {"ok": True, "scenarios": store.list_scenarios()}

    @mcp.tool()
    def get_scenario(scenario_id: str) -> dict[str, Any]:
        """Read the complete initial conditions of a scenario."""
        scenario = store.get_scenario(scenario_id)
        return {"ok": True, "scenario": scenario} if scenario is not None else {"ok": False, "error": "not_found"}

    @mcp.tool()
    def create_run(scenario_id: str, rules_version: str, proposals: list[dict[str, Any]], actor_role: str) -> dict[str, Any]:
        """Validate initial A/B proposals and persist an independent run."""
        return store.create_run(scenario_id, rules_version, proposals, actor_role, validate_initial_plans)

    @mcp.tool()
    def get_run(run_id: str) -> dict[str, Any]:
        """Read a saved run without changing its revision."""
        run = store.get_run(run_id)
        return {"ok": True, "run": run} if run is not None else {"ok": False, "error": "not_found"}

    return mcp


def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    try:
        with running_cluster() as pg:
            store = Store(pg)
            store.initialize()
            build_server(store).run(transport="stdio")
    except Exception as exc:
        logger.error("Data server stopped (%s)", type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
