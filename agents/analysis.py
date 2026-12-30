"""S6.2 · Перевіряємо виданий MCP знімок і рахуємо внески незалежно від БД."""

from fractions import Fraction
from typing import Literal
from uuid import UUID

from pydantic import Field

from .evaluation import InvalidPlan, measure, validate_metrics
from .events import Event
from .report import adaptation, final_report
from .gateway import ToolError
from .manual import require_plans_visible
from .models import Assignment, Metrics, Model, Number, PublishedId, Run, Scenario, Weights


class Published(Model):
    plan_id: PublishedId
    assignments: list[Assignment]
    metrics: Metrics


class BaselinePlan(Model):
    plan_id: PublishedId
    assignments: list[Assignment] = Field(min_length=1)


class Baseline(Model):
    revision: Number
    scenario: Scenario
    plans: list[BaselinePlan]


class AnalysisContext(Model):
    run_id: UUID = Field(strict=False)
    revision: Number
    status: Literal["open", "approved"]
    scenario: Scenario
    formula_version: Literal["score-v1"]
    weights: Weights
    retrospective: bool
    plans: list[Published]
    event: Event | None
    baseline: Baseline | None = None
    adaptation: list[dict] = Field(default_factory=list)
    approved_plan_id: PublishedId | None


def contributions(s: Scenario, metrics: Metrics, profile: Weights) -> dict:
    """Для нульового знаменника вилучаємо критерій до нормування ваг."""
    total = metrics.priority_total
    loads = []
    for member in s.staff:
        capacity = sum(member.capacity.values())
        if capacity:
            loads.append(Fraction(sum(metrics.hours[member.id].values()), capacity))
    values = {
        "ontime": Fraction(metrics.priority_ontime, total) if total else None,
        "coverage": Fraction(metrics.priority_assigned, total) if total else None,
        "reserve": Fraction(s.budget - metrics.spent, s.budget) if s.budget else None,
        "balance": 1 - (max(loads) - min(loads)) if len(loads) > 1 else None,
    }
    weights = {key: Fraction(str(value)) for key, value in profile.model_dump().items()}
    denominator = sum(weights[key] for key, value in values.items() if value is not None)
    if not denominator:
        raise ToolError("invalid_weights")
    criteria, score = {}, Fraction(0)
    for key, value in values.items():
        if value is None:
            criteria[key] = dict(value=None, normalized_weight=0, contribution=None, reason="zero_denominator")
            continue
        weight = weights[key] / denominator
        points = weight * value * 100
        score += points
        criteria[key] = dict(value=float(value), normalized_weight=float(weight), contribution=float(points))
    return dict(criteria=criteria, score=float(score))


def analyze(run: Run, context: AnalysisContext, preview: Weights | None = None) -> dict:
    require_plans_visible(run)
    if context.run_id != run.run_id:
        raise ToolError()
    if context.revision != run.revision:
        raise ToolError("stale_revision")
    approved = run.result.plan_id if run.result else None
    if (context.status != run.status or context.scenario != run.scenario
            or context.approved_plan_id != approved
            or [p.plan_id for p in context.plans] != [p.plan_id for p in run.proposals]):
        raise ToolError()
    profile = preview or context.weights
    capacity = {p.id: p.capacity for p in run.scenario.staff}
    plans, summary = [], None
    for plan, public in zip(context.plans, run.proposals, strict=True):
        if plan.assignments != public.assignments:
            raise ToolError()
        try:
            actual = measure(run.scenario, plan.assignments)
            validate_metrics(actual, plan.metrics)
            validate_metrics(actual, public.metrics)
        except InvalidPlan as exc:
            raise ToolError("metrics_mismatch") from exc
        assessment = contributions(run.scenario, actual, profile)
        plans.append(dict(plan_id=plan.plan_id, **assessment, hours=actual.hours, capacity=capacity, violations=[]))
    comparisons = adaptation(run, context, profile, contributions)
    if approved and preview is None:
        summary = final_report(run, plans, comparisons, profile)
    return dict(run_id=str(run.run_id), revision=run.revision, formula_version=context.formula_version,
                weights=profile.model_dump(), retrospective=context.retrospective, plans=plans,
                event=context.event.model_dump(mode="json") if context.event else None,
                baseline_revision=context.baseline.revision if context.baseline else None,
                adaptation=comparisons, summary=summary)
