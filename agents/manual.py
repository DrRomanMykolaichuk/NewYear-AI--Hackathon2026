"""Ручні призначення завідувача. Жодних порад чи автоматичних перестановок."""

from .evaluation import InvalidPlan, measure, validate_metrics
from .gateway import ToolError
from .models import Draft, ManualInput, Note, Plan, Preview, Run, Versions


def require_plans_visible(run: Run) -> None:
    """Спільна передумова для переговорів, рекомендацій і остаточного рішення."""
    if not run.plans_visible:
        raise ToolError("manual_required")


def check_versions(run: Run, draft: Draft, expected: Versions) -> None:
    if run.revision != expected.expected_revision:
        raise ToolError("stale_revision")
    if draft.draft_revision != expected.expected_draft_revision:
        raise ToolError("stale_draft")


def preview(run: Run, data: ManualInput) -> Preview:
    if run.mode == "human_first" and data.source != "blank":
        # T26: стороннє джерело в запиті до ручної дошки — некоректне поле.
        raise ToolError("invalid_input")
    try:
        metrics = measure(run.scenario, data.assignments, allow_empty=True)
    except InvalidPlan as exc:
        raise ToolError(str(exc)) from exc
    return Preview(metrics=metrics, can_finalize=bool(data.assignments))


def verify_draft(run: Run, draft: Draft) -> Draft:
    """Не передавати у HTTP невідповідну чернетку або неперевірені підсумки."""
    if draft.run_id != run.run_id or draft.revision != run.revision:
        raise ToolError()
    if run.mode == "human_first" and draft.source != "blank":
        raise ToolError()
    if draft.draft_revision == 0 and (draft.assignments or draft.source != "blank"):
        raise ToolError()
    try:
        actual = measure(run.scenario, draft.assignments, allow_empty=True)
        validate_metrics(actual, draft.metrics)
    except InvalidPlan as exc:
        raise ToolError() from exc
    return draft


def manual_plan(run: Run, draft: Draft) -> Plan:
    """Сформувати D винятково з перевіреної збереженої версії."""
    if not draft.assignments:
        raise ToolError("empty_plan")
    assigned = {a.task_id: a for a in draft.assignments}
    notes = []
    for task in run.scenario.tasks:
        item = assigned.get(task.id)
        if item is None:
            notes.append(Note(task_id=task.id, staff_id=None, code="deferred",
                              text="Завідувач залишив завдання без виконавця."))
            continue
        late = item.window > task.due
        timing = f"Пізніше строку (вікно {task.due})." if late else "Вчасно."
        notes.append(Note(
            task_id=task.id,
            staff_id=item.staff_id,
            code="late" if late else "assigned",
            text=f"Завідувач призначив {item.staff_id}, вікно {item.window}. {timing}",
        ))
    origin = "з порожньої дошки" if draft.source == "blank" else f"з копії плану {draft.source}"
    return Plan(
        plan_id="D",
        title="Мій план D",
        reason=f"Завідувач почав {origin}. Призначено {len(assigned)} із {len(notes)} завдань.",
        assignments=draft.assignments,
        metrics=measure(run.scenario, draft.assignments),
        notes=notes,
    )
