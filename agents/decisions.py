"""Серверні межі рекомендацій та одноразового затвердження."""

from .gateway import ToolError
from .manual import require_plans_visible
from .models import Choice, Role, Run


def check_choice(run: Run, body: Choice, *, approve: bool):
    require_plans_visible(run)
    if run.revision != body.expected_revision:
        raise ToolError("stale_revision")
    if run.status != "open":
        raise ToolError("finished")
    if approve and run.negotiation.status in ("discussing", "awaiting_confirmation"):
        raise ToolError("chat_open")
    if body.plan_id not in {plan.plan_id for plan in run.proposals}:
        raise ToolError("unknown_plan")


def check_write(before: Run, after: Run, body: Choice, role: Role):
    if (after.revision != before.revision + 1 or after.mode != before.mode
            or after.scenario != before.scenario or after.manual != before.manual
            or after.negotiation != before.negotiation or after.proposals != before.proposals):
        raise ToolError()
    if role == "head":
        if after.recommendations != before.recommendations:
            raise ToolError()
        recorded = after.result
    else:
        old = {v.role: v for v in before.recommendations if v.role != role}
        new = {v.role: v for v in after.recommendations}
        recorded = new.pop(role, None)
        if old != new or after.status != "open":
            raise ToolError()
    if not recorded or (recorded.plan_id, recorded.reason) != (body.plan_id, body.reason):
        raise ToolError()
