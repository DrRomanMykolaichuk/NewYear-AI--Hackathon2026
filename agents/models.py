"""Дані S2 на межі HTTP і MCP. Приватні поля не входять у відповідь."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Number = Annotated[int, Field(strict=True, ge=0)]
Name = Annotated[str, Field(min_length=1)]
Area = Literal["teaching", "research", "mentoring"]
PlanId = Literal["A", "B"]
Role = Literal["head", "education", "research"]
RULES_VERSION = 2
MCP_RULES_VERSION = f"{RULES_VERSION}.0"


class Model(BaseModel):
    model_config = ConfigDict(strict=True)


class CreateRun(Model):
    model_config = ConfigDict(extra="forbid")
    scenario_id: Name


class CatalogItem(Model):
    id: Name
    title: Name
    event: str


class Staff(Model):
    id: Name
    name: Name
    capacity: dict[str, Number]


class Task(Model):
    id: Name
    title: Name
    area: Area
    hours: Number
    cost: Number
    eligible: list[Name]
    due: Number
    priority: bool


class Scenario(CatalogItem):
    budget: Number
    windows: list[Number]
    staff: list[Staff]
    tasks: list[Task] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_week(self):
        if self.id != "week-01" or self.windows != [1]:
            raise ValueError("S2 supports week-01 only")
        ids = {p.id for p in self.staff}
        if ids != {"P1", "P2", "P3", "P4", "P5"} or len(self.staff) != 5:
            raise ValueError("Expected five distinct staff members")
        if any(set(p.capacity) != {"1"} for p in self.staff):
            raise ValueError("Missing or unexpected capacity window")
        if len({t.id for t in self.tasks}) != len(self.tasks):
            raise ValueError("Duplicate task")
        for t in self.tasks:
            if t.due != 1 or not set(t.eligible) <= ids or len(set(t.eligible)) != len(t.eligible):
                raise ValueError("Invalid deadline or eligibility")
        return self


class Assignment(Model):
    task_id: Name
    staff_id: Name
    window: Number


class Note(Model):
    task_id: Name
    staff_id: str | None
    code: Name
    text: Name


class Metrics(Model):
    spent: Number
    hours: dict[str, dict[str, Number]]
    completed: dict[Area, Number]
    priority_total: Number
    priority_assigned: Number
    priority_ontime: Number
    late: list[str]
    deferred: list[str]
    qualified_count: Number
    overloaded_count: Number
    spread_pp: float = Field(ge=0, le=100)
    groups: dict[str, dict[str, Number]]
    grant_ready: None


class Plan(Model):
    plan_id: PlanId
    title: Name
    reason: Name
    assignments: list[Assignment] = Field(min_length=1)
    metrics: Metrics
    notes: list[Note]


class Negotiation(Model):
    base_plan_id: PlanId | None
    status: Literal["explain_only", "ready"]
    summary: str
    accepted_count: Number


class Run(Model):
    run_id: UUID = Field(strict=False)
    revision: Number
    status: Literal["open"]
    rules_version: Number
    scenario: Scenario
    proposals: list[Plan]
    negotiation: Negotiation
    recommendations: list[dict] = Field(max_length=0)
    result: None

    @field_validator("rules_version", mode="before")
    @classmethod
    def rules_from_mcp(cls, value):
        # mcp_db S2 зберігає версію правил як текст, HTTP v2 очікує ціле.
        return RULES_VERSION if value == MCP_RULES_VERSION else value

    @model_validator(mode="after")
    def validate_initial_state(self):
        if self.revision != 0 or self.rules_version != RULES_VERSION:
            raise ValueError("Unexpected S2 revision or rules")
        if [p.plan_id for p in self.proposals] != ["A", "B"]:
            raise ValueError("Expected A and B")
        return self


class RunView(Run):
    my_role: Role
    active_roles: list[Role]
