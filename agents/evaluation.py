"""Перевірка й оцінка призначень за знімком сценарію незалежно від стратегії."""

from fractions import Fraction
from math import isclose

from .models import GROUPS, Assignment, Metrics, Plan, Scenario


class InvalidPlan(ValueError):
    """Код помилки відповідає контракту API v2."""


def measure(scenario: Scenario, assignments: list[Assignment], *, allow_empty: bool = False) -> Metrics:
    if not assignments and not allow_empty:
        raise InvalidPlan("empty_plan")
    tasks = {t.id: t for t in scenario.tasks}
    staff = {p.id: p for p in scenario.staff}
    hours = {pid: {str(w): 0 for w in scenario.windows} for pid in staff}
    completed = {"teaching": 0, "research": 0, "mentoring": 0}
    assigned: dict[str, int] = {}
    spent = 0
    for item in assignments:
        tid, pid, window = item.task_id, item.staff_id, item.window
        if tid not in tasks or pid not in staff:
            raise InvalidPlan("unknown_id")
        if tid in assigned:
            raise InvalidPlan("duplicate_task")
        task = tasks[tid]
        if pid not in task.eligible:
            raise InvalidPlan("ineligible")
        if window not in scenario.windows:
            raise InvalidPlan("invalid_window")
        key = str(window)
        hours[pid][key] += task.hours
        if hours[pid][key] > staff[pid].capacity[key]:
            raise InvalidPlan("hours_exceeded")
        spent += task.cost
        if spent > scenario.budget:
            raise InvalidPlan("budget_exceeded")
        assigned[tid] = window
        completed[task.area] += 1

    # Порядок переліків — з каталогу, навіть якщо змінюється порядок призначень.
    ontime = {tid for tid, w in assigned.items() if w <= tasks[tid].due}
    priority = {t.id for t in scenario.tasks if t.priority}
    groups = {
        name: {"total": len(ids), "ontime": len(ontime.intersection(ids))}
        for name, ids in GROUPS[scenario.id].items()
    }
    grant_ready = None
    if "G" in groups:
        grant_ready = groups["G"]["ontime"] == groups["G"]["total"]

    loads = []
    for p in scenario.staff:
        capacity = sum(p.capacity.values())
        used = sum(hours[p.id].values())
        if capacity:
            loads.append(Fraction(used, capacity))
    return Metrics(
        spent=spent,
        hours=hours,
        completed=completed,
        priority_total=len(priority),
        priority_assigned=len(priority.intersection(assigned)),
        priority_ontime=len(priority & ontime),
        late=[tid for tid in tasks if tid in assigned and tid not in ontime],
        deferred=[tid for tid in tasks if tid not in assigned],
        qualified_count=len(assigned),
        overloaded_count=0,
        spread_pp=float(100 * (max(loads) - min(loads))) if loads else 0.0,
        groups=groups,
        grant_ready=grant_ready,
    )


def validate_metrics(actual: Metrics, supplied: Metrics) -> None:
    if not isclose(actual.spread_pp, supplied.spread_pp, rel_tol=0, abs_tol=1e-8):
        raise InvalidPlan("metrics_mismatch")
    if actual.model_dump(exclude={"spread_pp"}) != supplied.model_dump(exclude={"spread_pp"}):
        raise InvalidPlan("metrics_mismatch")


def validate_plan(scenario: Scenario, plan: Plan) -> None:
    """Перевірити збережені підсумки без повторного розподілу завдань."""
    validate_metrics(measure(scenario, plan.assignments), plan.metrics)
