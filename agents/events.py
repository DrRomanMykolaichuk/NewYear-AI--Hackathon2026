"""Server-owned S6.3 transformations checked independently against the MCP preview."""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from .gateway import ToolError
from .models import URGENT_TASK, Input, Number, Scenario
from .planner import EmptyPlan, make_plan

EventCode = Literal["alert", "outage", "absence", "budget_cut", "urgent_task"]


class EventRequest(Input):
    expected_revision: Number
    event_code: EventCode


class Event(Input):
    parent_run_id: UUID = Field(strict=False)
    child_run_id: UUID = Field(strict=False)
    event_code: EventCode
    event_version: Literal["event-v1"]
    changes: dict

    @model_validator(mode="after")
    def distinct(self):
        if self.parent_run_id == self.child_run_id:
            raise ValueError("Self-referencing event")
        return self


class EventPreview(Input):
    scenario: Scenario
    event_version: Literal["event-v1"]
    changes: dict


def verify_change(before: Scenario, after: Scenario, code: EventCode, changes: dict):
    if before.id != "grant-01" or any(t.id == "X1" for t in before.tasks):
        raise ToolError("invalid_event")
    expected = before.model_copy(deep=True)
    delta = {}
    if code == "urgent_task":
        first = next(i for i, t in enumerate(expected.tasks) if t.area == "teaching")
        expected.tasks.insert(first, URGENT_TASK)
        delta["added_tasks"] = [URGENT_TASK.model_dump()]
    elif code == "budget_cut":
        if before.budget != 12:
            raise ToolError("invalid_event")
        expected.budget = 10
        delta["budget"] = dict(before=12, after=10)
    else:
        limits = []
        for p in expected.staff:
            for w in expected.windows:
                old = p.capacity[str(w)]
                if code == "alert" and w == 1:
                    new = max(0, old - 1)
                elif code == "outage" and p.id == "P3" and w == 2 and old == 3:
                    new = 0
                elif code == "absence" and p.id == "P5":
                    new = 0
                else:
                    continue
                p.capacity[str(w)] = new
                limits.append(dict(staff_id=p.id, window=w, before=old, after=new))
        if not limits:
            raise ToolError("invalid_event")
        delta["capacity"] = limits
    if expected != after or delta != changes:
        raise ToolError()


def replan(s: Scenario):
    try:
        return [make_plan(s, pid) for pid in ("A", "B")]
    except EmptyPlan as exc:
        # A heuristic failure is not a proof of infeasibility.
        possible = any(t.cost <= s.budget and p.id in t.eligible and max(p.capacity.values()) >= t.hours
                       for t in s.tasks for p in s.staff)
        raise ToolError("mcp_unavailable" if possible else "empty_plan") from exc
