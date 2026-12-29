"""Детерміновані стратегії A/B. У кожному проході власні ліміти за вікнами."""

from dataclasses import dataclass

from .evaluation import measure
from .models import Assignment, Note, Plan, PlanId, Scenario, Task

ORDERS = {
    "A": ("teaching", "mentoring", "research"),
    "B": ("research", "mentoring", "teaching"),
}


@dataclass
class Employee:
    """Ресурс одного виконавця в одному вікні."""

    staff_id: str
    available: int
    window: int | None = None

    def consider(self, task: Task) -> Note:
        prefix = f"Вікно {self.window}. " if self.window is not None else ""
        if self.staff_id not in task.eligible:
            return Note(
                task_id=task.id,
                staff_id=self.staff_id,
                code="ineligible",
                text=prefix + "Немає допуску до завдання.",
            )
        if self.available < task.hours:
            return Note(
                task_id=task.id,
                staff_id=self.staff_id,
                code="insufficient_hours",
                text=prefix + f"Маю {self.available} год, потрібно {task.hours} год.",
            )
        self.available -= task.hours
        late = ""
        if self.window is not None and self.window > task.due:
            late = f" Запізнення. Строк — вікно {task.due}."
        return Note(
            task_id=task.id,
            staff_id=self.staff_id,
            code="accepted",
            text=prefix + f"Беру {task.hours} год. Залишається {self.available} год." + late,
        )


class EmptyPlan(ValueError):
    """Немає жодного допустимого призначення."""


def offer(task: Task, team: dict[int, dict[str, Employee]], notes: list[Note]) -> Assignment | None:
    # Раннє вікно другого кандидата має перевагу над пізнім вікном першого.
    for window, staff in team.items():
        for staff_id in task.eligible:
            reply = staff[staff_id].consider(task)
            notes.append(reply)
            if reply.code == "accepted":
                return Assignment(task_id=task.id, staff_id=staff_id, window=window)
    notes.append(
        Note(
            task_id=task.id,
            staff_id=None,
            code="deferred",
            text="Відкладено. Немає доступного виконавця з допуском.",
        )
    )
    return None


def make_plan(scenario: Scenario, plan_id: PlanId) -> Plan:
    multi = len(scenario.windows) > 1
    team = {
        w: {p.id: Employee(p.id, p.capacity[str(w)], w if multi else None) for p in scenario.staff}
        for w in scenario.windows
    }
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

            assignment = offer(task, team, notes)
            if assignment is not None:
                assignments.append(assignment)
                remaining -= task.cost

    if not assignments:
        raise EmptyPlan(plan_id)
    reasons = {
        "A": "Курси, потім консультації та дослідження.",
        "B": "Дослідження, потім консультації та курси.",
    }
    if multi:
        reasons = {
            "A": "Спочатку навчальні завдання, потім дослідження.",
            "B": "Спочатку дослідження, потім навчальні завдання.",
        }
    return Plan(
        plan_id=plan_id,
        title="Спочатку навчання" if plan_id == "A" else "Спочатку наука",
        reason=reasons[plan_id],
        assignments=assignments,
        notes=notes,
        metrics=measure(scenario, assignments),
    )
