"""S6.3 MCP entry point: python -m mcp_db.server."""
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
    def create_run(scenario_id: str, rules_version: str, proposals: list[dict[str, Any]], actor_role: str, mode: str = "standard", creation_id: str | None = None, actor_ref: str | None = None, exercise_id: str | None = None, weights: dict[str, Any] | None = None) -> dict[str, Any]:
        """Validate initial A/B proposals and persist an independent run."""
        return store.create_run(scenario_id, rules_version, proposals, actor_role, validate_initial_plans, mode=mode, creation_id=creation_id, actor_ref=actor_ref, exercise_id=exercise_id, weights=weights)

    @mcp.tool()
    def get_exercise_conditions(exercise_id: str, actor_ref: str, actor_role: str) -> dict[str, Any]:
        """Read assigned private conditions for a trusted authenticated actor."""
        return store.get_exercise_conditions(exercise_id, actor_ref, actor_role)

    @mcp.tool()
    def get_creation(creation_id: str, actor_ref: str, actor_role: str) -> dict[str, Any]:
        """Recover the current run for a trusted authenticated actor's creation key."""
        return store.get_creation(creation_id, actor_ref, actor_role)

    @mcp.tool()
    def get_run(run_id: str, actor_ref: str | None = None) -> dict[str, Any]:
        """Read a saved run without changing its revision."""
        run = store.get_run(run_id, actor_ref=actor_ref)
        return {"ok": True, "run": run} if run is not None else {"ok": False, "error": "not_found"}

    @mcp.tool()
    def get_manual_draft(run_id: str, actor_role: str, actor_ref: str | None = None) -> dict[str, Any]:
        """Read the private draft for the trusted coordinator's head role."""
        return store.get_manual_draft(run_id, actor_role, actor_ref=actor_ref)

    @mcp.tool()
    def save_manual_draft(run_id: str, actor_role: str, expected_revision: int,
                          expected_draft_revision: int, source: str,
                          assignments: list[dict[str, Any]], actor_ref: str | None = None) -> dict[str, Any]:
        """Validate and save the complete private draft."""
        return store.save_manual_draft(run_id, actor_role, expected_revision,
                                       expected_draft_revision, source, assignments, actor_ref=actor_ref)

    @mcp.tool()
    def finalize_manual_plan(run_id: str, actor_role: str, expected_revision: int,
                             expected_draft_revision: int,
                             candidate: dict[str, Any], actor_ref: str | None = None) -> dict[str, Any]:
        """Atomically publish the saved D and reveal the agent plans."""
        return store.finalize_manual_plan(run_id, actor_role, expected_revision,
                                          expected_draft_revision, candidate, actor_ref=actor_ref)

    @mcp.tool()
    def get_dialogue(run_id: str, actor_role: str, actor_ref: str | None = None) -> dict[str, Any]:
        """Read private negotiation history for the trusted coordinator's head role."""
        return store.get_dialogue(run_id, actor_role, actor_ref=actor_ref)

    @mcp.tool()
    def append_turn(run_id: str, expected_revision: int, actor_role: str,
                    turn_id: str, input: dict[str, Any],
                    replies: list[dict[str, Any]], dialogue_state: dict[str, Any],
                    candidate: dict[str, Any] | None, actor_ref: str | None = None) -> dict[str, Any]:
        """Persist a structured dialogue turn and optionally publish C atomically."""
        return store.append_turn(run_id, expected_revision, actor_role, turn_id,
                                 input, replies, dialogue_state, candidate, actor_ref=actor_ref)

    @mcp.tool()
    def save_recommendation(run_id: str, expected_revision: int, plan_id: str,
                            reason: str, actor_role: str, actor_ref: str | None = None) -> dict[str, Any]:
        """Save only the trusted coordinator's caller-role recommendation."""
        return store.save_recommendation(run_id, expected_revision, plan_id, reason, actor_role, actor_ref=actor_ref)

    @mcp.tool()
    def commit_turn(run_id: str, expected_revision: int, plan_id: str,
                    reason: str, actor_role: str, actor_ref: str | None = None) -> dict[str, Any]:
        """Approve one published plan for the trusted coordinator's head role."""
        return store.commit_turn(run_id, expected_revision, plan_id, reason, actor_role, actor_ref=actor_ref)

    @mcp.tool()
    def get_analysis_context(run_id: str, actor_ref: str, actor_role: str) -> dict[str, Any]:
        """Read the permitted published scoring snapshot for the coordinator."""
        return store.get_analysis_context(run_id, actor_ref, actor_role)

    @mcp.tool()
    def preview_event(run_id: str, expected_revision: int, event_code: str,
                      actor_ref: str, actor_role: str) -> dict[str, Any]:
        return store.preview_event(run_id, expected_revision, event_code, actor_ref, actor_role)

    @mcp.tool()
    def create_event_run(run_id: str, expected_revision: int, event_code: str,
                         actor_ref: str, actor_role: str, creation_id: str,
                         event_version: str, proposals: list[dict[str, Any]]) -> dict[str, Any]:
        return store.create_event_run(run_id, expected_revision, event_code, actor_ref,
                                      actor_role, creation_id, event_version, proposals, validate_initial_plans)

    @mcp.tool()
    def get_event(run_id: str, actor_ref: str, actor_role: str) -> dict[str, Any]:
        return store.get_event(run_id, actor_ref, actor_role)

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
