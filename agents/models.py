"""Публічні дані спроби й приватна чернетка. Моделі чату відокремлені."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Number = Annotated[int, Field(strict=True, ge=0)]
Name = Annotated[str, Field(min_length=1)]
Area = Literal["teaching", "research", "mentoring"]
PlanId = Literal["A", "B"]
Mode = Literal["standard", "human_first"]
ManualSource = Literal["blank", "A", "B"]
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


class Input(Model):
    model_config = ConfigDict(extra="forbid")


class Weights(Input):
    ontime: int | float
    coverage: int | float
    reserve: int | float
    balance: int | float

    @field_validator("*", mode="before")
    @classmethod
    def finite_weight(cls, v):
        from math import isfinite
        if type(v) not in (int, float) or v < 0 or (type(v) is float and not isfinite(v)):
            raise ValueError("invalid_weights")
        return v

    @model_validator(mode="after")
    def positive(self):
        if not any(self.model_dump().values()):
            raise ValueError("invalid_weights")
        return self


class WeightPreview(Input):
    weights: Weights


class CreateRun(Input):
    scenario_id: Name
    mode: Mode = "standard"
    exercise_id: UUID | None = Field(default=None, strict=False)
    weights: Weights | None = None

    @field_validator("weights")
    @classmethod
    def explicit_profile(cls, value):
        if value is None:
            raise ValueError("invalid_weights")
        return value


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


URGENT_TASK = Task(
    id="X1", title="Підготувати термінову довідку", area="teaching",
    hours=2, cost=1, eligible=["P2", "P3"], due=1, priority=True,
)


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
        if any(t.id == "X1" for t in self.tasks):
            first = next((t for t in self.tasks if t.area == "teaching"), None)
            if self.id != "grant-01" or first != URGENT_TASK:
                raise ValueError("Unexpected X1 definition or order")
            required.add("X1")
        if required and {t.id for t in self.tasks if t.priority} != required:
            raise ValueError("Incomplete or unexpected priority group")
        for t in self.tasks:
            candidates = set(t.eligible)
            if t.due not in self.windows or not candidates <= ids or len(candidates) != len(t.eligible):
                raise ValueError("Invalid deadline or eligibility")
        return self


class Assignment(Input):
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
    plan_id: Literal["A", "B", "C", "D"]
    title: Name
    reason: Name
    assignments: list[Assignment] = Field(min_length=1)
    metrics: Metrics
    notes: list[Note]


class Negotiation(Model):
    base_plan_id: PlanId | None
    status: Literal["explain_only", "ready", "discussing", "awaiting_confirmation",
                    "agreed", "no_agreement"]
    summary: str
    accepted_count: Number


class ManualState(Model):
    status: Literal["pending", "fixed"]
    source: ManualSource | None


class ManualInput(Input):
    source: ManualSource
    assignments: list[Assignment]


class Versions(Input):
    expected_revision: Number
    expected_draft_revision: Number


class SaveDraft(ManualInput, Versions):
    pass


class Preview(Model):
    metrics: Metrics
    can_finalize: bool


class Draft(Model):
    run_id: UUID = Field(strict=False)
    revision: Number
    draft_revision: Number
    source: ManualSource
    assignments: list[Assignment]
    metrics: Metrics


PublishedId = Literal["A", "B", "C", "D"]


class Choice(Input):
    expected_revision: Number
    plan_id: PublishedId
    reason: str = Field(min_length=1, max_length=300)

    @field_validator("reason", mode="before")
    @classmethod
    def trim(cls, value):
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError("invalid_input")
        return value.strip()


class Recommendation(Model):
    role: Literal["education", "research"]
    plan_id: PublishedId
    reason: Name = Field(max_length=300)
    updated_at: Name


class Decision(Model):
    plan_id: PublishedId
    reason: Name = Field(max_length=300)
    approved_by: Literal["head"]
    approved_at: Name
    metrics: Metrics


class Run(Model):
    run_id: UUID = Field(strict=False)
    revision: Number
    status: Literal["open", "approved"]
    rules_version: Number
    scenario: Scenario
    proposals: list[Plan]
    negotiation: Negotiation
    recommendations: list[Recommendation] = Field(max_length=2)
    result: Decision | None
    mode: Mode = "standard"
    plans_visible: bool = True
    manual: ManualState = Field(default_factory=lambda: ManualState(status="pending", source=None))

    @field_validator("rules_version", mode="before")
    @classmethod
    def rules_from_mcp(cls, value):
        # mcp_db S2 зберігає версію правил як текст, HTTP v2 очікує ціле.
        return RULES_VERSION if value == MCP_RULES_VERSION else value

    @model_validator(mode="after")
    def validate_public_state(self):
        # Лише старий знімок S2/S3.1 може не мати всіх трьох полів одночасно.
        fields = {"mode", "plans_visible", "manual"}
        if self.model_fields_set & fields and not fields <= self.model_fields_set:
            raise ValueError("Incomplete visibility metadata")
        fixed = self.manual.status == "fixed"
        visible = self.mode == "standard" or fixed
        if self.rules_version != RULES_VERSION or (fixed and self.revision == 0):
            raise ValueError("Unexpected revision or rules")
        if self.plans_visible != visible or fixed != (self.manual.source is not None):
            raise ValueError("Inconsistent publication state")
        if self.mode == "human_first" and self.manual.source not in (None, "blank"):
            raise ValueError("Unexpected manual source")
        ids = ["A", "B"] if visible else []
        if fixed:
            ids.append("D")
        n = self.negotiation
        if n.status == "agreed":
            ids.append("C")
        if [p.plan_id for p in self.proposals] != ids:
            raise ValueError("Unexpected public plans")
        votes = self.recommendations
        if len({v.role for v in votes}) != len(votes) or any(v.plan_id not in ids for v in votes):
            raise ValueError("Unexpected recommendation")
        if (self.status == "approved") != (self.result is not None):
            raise ValueError("Inconsistent decision")
        if self.revision < len(votes) + int(fixed) + int(self.result is not None):
            raise ValueError("Inconsistent revision")
        if self.result:
            if self.result.plan_id not in ids or n.status in ("discussing", "awaiting_confirmation"):
                raise ValueError("Unexpected approval")
            if self.proposals[ids.index(self.result.plan_id)].metrics != self.result.metrics:
                raise ValueError("Mismatched approved metrics")
        expected = "explain_only" if self.scenario.id == "week-01" else "ready"
        if not visible or self.revision == 0 or expected == "explain_only" or n.status in ("ready", "explain_only"):
            if n.status != expected or n.base_plan_id is not None or n.summary or n.accepted_count:
                raise ValueError("Unexpected initial negotiation state")
        elif n.base_plan_id is None or (n.status == "agreed" and not n.accepted_count):
            raise ValueError("Missing base or agreement")
        elif n.status == "no_agreement" and n.accepted_count:
            raise ValueError("Conflicting negotiation state")
        return self


class RunView(Run):
    my_role: Role
    active_roles: list[Role]
