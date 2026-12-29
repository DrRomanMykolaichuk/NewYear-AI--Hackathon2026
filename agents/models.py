"""Дані S3.1 на межі HTTP і MCP. Приватні поля не входять у відповідь."""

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

# Контракт визначає склад груп. Ресурси, строки й порядок кандидатів дає MCP.
SCENARIO_WINDOWS = {"week-01": (1,), "grant-01": (1, 2), "course-01": (1, 2)}
GROUPS = {
    "week-01": {},
    "grant-01": {"E": ("E1", "E2", "E3"), "G": ("G1", "G2", "G3")},
    "course-01": {"N": ("N1", "N2", "N3"), "S": ("S1", "S2", "S3")},
}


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
    hours: Number = Field(gt=0)
    cost: Number
    eligible: list[Name] = Field(min_length=1)
    due: Number
    priority: bool


class Scenario(CatalogItem):
    budget: Number
    windows: list[Number]
    staff: list[Staff]
    tasks: list[Task] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_scenario(self):
        if tuple(self.windows) != SCENARIO_WINDOWS.get(self.id):
            raise ValueError("Unknown scenario or incorrect window order")
        ids = {p.id for p in self.staff}
        if ids != {"P1", "P2", "P3", "P4", "P5"} or len(self.staff) != 5:
            raise ValueError("Expected five distinct staff members")
        windows = {str(w) for w in self.windows}
        if any(set(p.capacity) != windows for p in self.staff):
            raise ValueError("Missing or unexpected capacity window")
        if len({t.id for t in self.tasks}) != len(self.tasks):
            raise ValueError("Duplicate task")
        required = {tid for group in GROUPS[self.id].values() for tid in group}
        if required and {t.id for t in self.tasks if t.priority} != required:
            raise ValueError("Incomplete or unexpected priority group")
        for t in self.tasks:
            candidates = set(t.eligible)
            if t.due not in self.windows or not candidates <= ids or len(candidates) != len(t.eligible):
                raise ValueError("Invalid deadline or eligibility")
        return self


class Assignment(Model):
    model_config = ConfigDict(extra="forbid")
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
    grant_ready: bool | None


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
            raise ValueError("Unexpected initial revision or rules")
        if [p.plan_id for p in self.proposals] != ["A", "B"]:
            raise ValueError("Expected A and B")
        expected = "explain_only" if self.scenario.id == "week-01" else "ready"
        if self.negotiation.status != expected:
            raise ValueError("Unexpected initial negotiation state")
        return self


class RunView(Run):
    my_role: Role
    active_roles: list[Role]
