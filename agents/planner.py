"""Детерміновані стратегії week-01. Кожен прохід має власних працівників."""

from dataclasses import dataclass
from fractions import Fraction

from .models import Assignment, Metrics, Note, Plan, PlanId, Scenario, Task

ORDERS = {
    "A": ("teaching", "mentoring", "research"),
    "B": ("research", "mentoring", "teaching"),
}


@dataclass
class Employee:
    staff_id: str
    available: int

    def consider(self, task: Task) -> Note:
        if self.staff_id not in task.eligible:
            return Note(
                task_id=task.id,
                staff_id=self.staff_id,
                code="ineligible",
                text="Немає допуску до завдання.",
            )
        if self.available < task.hours:
            return Note(
                task_id=task.id,
                staff_id=self.staff_id,
                code="insufficient_hours",
                text=f"Маю {self.available} год, потрібно {task.hours} год.",
            )
        self.available -= task.hours
        return Note(
            task_id=task.id,
            staff_id=self.staff_id,
            code="accepted",
            text=f"Беру {task.hours} год. Залишається {self.available} год.",
        )


def measure(scenario: Scenario, assignments: list[Assignment]) -> Metrics:
    tasks = {t.id: t for t in scenario.tasks}
    hours = {p.id: {"1": 0} for p in scenario.staff}
    completed = {"teaching": 0, "research": 0, "mentoring": 0}
    assigned = set()
    late = []
    spent = qualified = priority_assigned = priority_ontime = 0
    for item in assignments:
        task = tasks[item.task_id]
        assigned.add(task.id)
        hours[item.staff_id][str(item.window)] += task.hours
        completed[task.area] += 1
        spent += task.cost
        qualified += item.staff_id in task.eligible
        priority_assigned += task.priority
        if item.window > task.due:
            late.append(task.id)
        elif task.priority:
            priority_ontime += 1

    # Порівнюємо частки до округлення. Працівник без призначень теж входить.
    loads = []
    overloaded = 0
    for p in scenario.staff:
        used, capacity = hours[p.id]["1"], p.capacity["1"]
        overloaded += used > capacity
        loads.append(Fraction(used, capacity) if capacity else Fraction(0))
    return Metrics(
        spent=spent,
        hours=hours,
        completed=completed,
        priority_total=sum(t.priority for t in scenario.tasks),
        priority_assigned=priority_assigned,
        priority_ontime=priority_ontime,
        late=late,
        deferred=[t.id for t in scenario.tasks if t.id not in assigned],
        qualified_count=qualified,
        overloaded_count=overloaded,
        spread_pp=float(100 * (max(loads) - min(loads))),
        groups={},
        grant_ready=None,
    )


class EmptyPlan(ValueError):
    """Немає жодного допустимого призначення."""


def make_plan(scenario: Scenario, plan_id: PlanId) -> Plan:
    team = {p.id: Employee(p.id, p.capacity["1"]) for p in scenario.staff}
    remaining = scenario.budget
    assignments, notes = [], []
    for area in ORDERS[plan_id]:
        for task in scenario.tasks:
            if task.area != area:
                continue
            if task.cost > remaining:
                notes.append(
                    Note(
                        task_id=task.id,
                        staff_id=None,
                        code="insufficient_budget",
                        text=f"Відкладено. Є {remaining} од., потрібно {task.cost} од.",
                    )
                )
                continue

            for staff_id in task.eligible:
                reply = team[staff_id].consider(task)
                notes.append(reply)
                if reply.code == "accepted":
                    assignments.append(Assignment(task_id=task.id, staff_id=staff_id, window=1))
                    remaining -= task.cost
                    break
            else:
                notes.append(
                    Note(
                        task_id=task.id,
                        staff_id=None,
                        code="deferred",
                        text="Відкладено. Немає доступного виконавця з допуском.",
                    )
                )

    if not assignments:
        raise EmptyPlan(plan_id)
    return Plan(
        plan_id=plan_id,
        title="Спочатку навчання" if plan_id == "A" else "Спочатку наука",
        reason=(
            "Курси, потім консультації та дослідження."
            if plan_id == "A"
            else "Дослідження, потім консультації та курси."
        ),
        assignments=assignments,
        notes=notes,
        metrics=measure(scenario, assignments),
    )
