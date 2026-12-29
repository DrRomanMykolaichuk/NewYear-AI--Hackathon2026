"""Пошук одного обміну та повторна перевірка перед згодою завідувача."""

from itertools import product

from .evaluation import InvalidPlan, measure
from .models import Assignment, Model, Note, Number, Plan, Scenario, Staff, Task


class Offer(Model):
    offer_id: str
    before: list[Assignment]
    after: list[Assignment]
    required: list[str]
    consents: list[str]
    confirmation_seq: Number | None = None


def positions(plan: Plan) -> dict[str, Assignment]:
    return {item.task_id: item for item in plan.assignments}


def changes(before: list[Assignment], after: list[Assignment]) -> str:
    old = {a.task_id: a for a in before}
    return ", ".join(
        f"{a.task_id} {old[a.task_id].staff_id}·{old[a.task_id].window} → {a.staff_id}·{a.window}"
        for a in after if old.get(a.task_id) != a
    )


def score(plan: Plan) -> str:
    m = plan.metrics
    spread = f"{m.spread_pp:.1f}".replace(".", ",")
    return (
        f"Вчасно {m.priority_ontime} із {m.priority_total}, витрати {m.spent} од., "
        f"розмах {spread} в. п."
    )


def consents(person: Staff, hours: dict[str, int], release: list[Task],
             receive: list[Task], window: int) -> bool:
    """Працівник звіряє лише свої години, компетентності й строки у вікні."""
    free = person.capacity[str(window)] - hours[str(window)] + sum(t.hours for t in release)
    return (sum(t.hours for t in receive) <= free
            and all(person.id in t.eligible and t.due >= window for t in receive))


def agrees(person: Staff, plan: Plan, tasks: dict[str, Task], offer: Offer) -> bool:
    def own(items, window):
        return [tasks[a.task_id] for a in items if a.staff_id == person.id and a.window == window]

    return all(consents(person, plan.metrics.hours[person.id], own(offer.before, w),
                        own(offer.after, w), w) for w in map(int, person.capacity))


def revise(s: Scenario, plan: Plan, offer: Offer) -> Plan:
    """Відхилити весь обмін, якщо бракує хоч однієї згоди або втрачено строк."""
    current = positions(plan)
    delta = {a.task_id: a for a in offer.after}
    people = {a.staff_id for a in offer.before + offer.after}
    if (
        not delta or len(delta) != len(offer.after) or len(delta) != len(offer.before)
        or {a.task_id for a in offer.before} != delta.keys()
        or any(current.get(a.task_id) != a or delta[a.task_id] == a for a in offer.before)
        or sorted(people) != sorted(offer.required) or sorted(people) != sorted(offer.consents)
    ):
        raise InvalidPlan("invalid_agreement")
    assignment = [delta.get(a.task_id, a) for a in plan.assignments]
    metrics = measure(s, assignment)
    lost = set(metrics.late) - set(plan.metrics.late)
    if (metrics.priority_ontime <= plan.metrics.priority_ontime
            or any(t.priority and t.id in lost for t in s.tasks)):
        raise InvalidPlan("invalid_agreement")
    notes = [
        Note(task_id=a.task_id, staff_id=a.staff_id,
             code="late" if a.task_id in metrics.late else "assigned",
             text=f"{a.staff_id} · вікно {a.window}. " +
                  ("Після строку." if a.task_id in metrics.late else "У межах строку."))
        for a in assignment
    ]
    notes += [Note(task_id=tid, staff_id=None, code="deferred",
                   text="Залишається відкладеним за базовим планом.") for tid in metrics.deferred]
    return Plan(plan_id=plan.plan_id, title="Робоча копія", reason="Погоджені обміни.",
                assignments=assignment, metrics=metrics, notes=notes)


def find_offer(s: Scenario, plan: Plan, number: str, focus: str | None,
               requested: str | None = None) -> tuple[Offer | None, str]:
    """Перенести запізнілу роботу саму або звільнити для неї одне зайняте місце."""
    tasks = {t.id: t for t in s.tasks}
    current = positions(plan)
    if focus and focus not in current:
        return None, f"{focus} не призначено. Обмінювати можна лише призначені роботи."
    if requested and (not focus or requested not in tasks[focus].eligible):
        return None, f"{requested} не має допуску до {focus}. Зміни відхилено."
    blocked = set()
    for tid in plan.metrics.late:
        task = tasks[tid]
        if not task.priority:
            continue
        options = []
        for pid, window in product(task.eligible, s.windows):
            if window > task.due:
                continue
            moves = [Assignment(task_id=tid, staff_id=pid, window=window)]
            occupants = [a for a in current.values() if a.staff_id == pid and a.window == window]
            for prev in [None, *occupants]:
                choices = [(None, None)] if prev is None else product(tasks[prev.task_id].eligible, s.windows)
                for colleague, slot in choices:
                    after = moves.copy()
                    if prev:
                        if (colleague, slot) == (pid, window):
                            continue
                        after.append(Assignment(task_id=prev.task_id, staff_id=colleague, window=slot))
                    if focus and not any(a.task_id == focus and (not requested or a.staff_id == requested)
                                         for a in after):
                        continue
                    before = [current[a.task_id] for a in after]
                    if prev and slot > tasks[prev.task_id].due:
                        blocked.add(prev.task_id)
                        continue
                    people = sorted({a.staff_id for a in before + after})
                    offer = Offer(offer_id=number, before=before, after=after, required=people,
                                  consents=[])
                    offer.consents = [p.id for p in s.staff if p.id in people
                                      and agrees(p, plan, tasks, offer)]
                    try:
                        preview = revise(s, plan, offer)
                    except InvalidPlan:
                        continue
                    rank = (len(after), preview.metrics.spread_pp, -len(people), sum(a.window for a in after))
                    options.append((rank, offer))
        if options:
            return min(options, key=lambda x: x[0])[1], ""
    detail = " Порушили б строк " + ", ".join(sorted(blocked)) + "." if blocked else ""
    return None, ("Немає допустимого обміну, який збільшить кількість вчасних пріоритетних "
                  "робіт і збереже виконані строки." + detail)
