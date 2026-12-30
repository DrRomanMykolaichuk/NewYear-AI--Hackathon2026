"""Один хід завідувача. Джерело попередніх угод і версії — MCP."""

import re
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from .evaluation import InvalidPlan, validate_plan
from .exchanges import Offer, changes, find_offer, positions, revise, score
from .gateway import ToolError
from .poll import PEOPLE, Position, positions_for_poll
from .intents import POLL, Intent, parse, task_ids
from .models import Input, Model, Negotiation, Number, Plan, Run, Scenario

Recipient = Literal["all", "P1", "P2", "P3", "P4", "P5"]
CLOSED = {"agreed", "no_agreement"}


class Submission(Input):
    expected_revision: Number
    turn_id: str = Field(min_length=1, max_length=128)
    recipient: Recipient
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text", "turn_id", mode="before")
    @classmethod
    def clean(cls, value):
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError("Invalid text")
        return value.strip()


class Message(Model):
    seq: Number
    turn_id: str
    author: Literal["head", "P1", "P2", "P3", "P4", "P5", "coordinator"]
    recipient: str
    text: str
    created_at: str
    kind: str
    offer_id: str | None
    source: Literal["rules", "local_model", "fallback"] | None = None


class Dialogue(Model):
    run_id: UUID = Field(strict=False)
    revision: Number
    messages: list[Message]
    negotiation: Negotiation
    working_plan: Plan | None
    pending: Offer | None

    def verify(self, run: Run):
        if self.run_id != run.run_id:
            raise ToolError()
        if self.revision != run.revision:
            raise ToolError("stale_revision")
        if (self.negotiation != run.negotiation
                or (self.working_plan is None) != (self.negotiation.base_plan_id is None)
                or bool(self.pending) != (self.negotiation.status == "awaiting_confirmation")
                or any(m.seq != i for i, m in enumerate(self.messages, 1))):
            raise ToolError()
        if self.working_plan:
            plan = self.working_plan
            base = next(p for p in run.proposals if p.plan_id == self.negotiation.base_plan_id)
            if (plan.plan_id != base.plan_id or positions(base).keys() != positions(plan).keys()
                    or (not self.negotiation.accepted_count and positions(base) != positions(plan))):
                raise ToolError()
            if self.pending and (self.pending.confirmation_seq is not None
                                 or not re.fullmatch("U[1-9][0-9]{0,8}", self.pending.offer_id)):
                raise ToolError()
            try:
                validate_plan(run.scenario, plan)
                if self.pending:
                    revise(run.scenario, plan, self.pending)
            except InvalidPlan as exc:
                raise ToolError("invalid_agreement") from exc
        return self

    def repeated(self, body: Submission) -> bool:
        for m in self.messages:
            if m.author == "head" and m.turn_id == body.turn_id:
                if (m.recipient, m.text) != (body.recipient, body.text):
                    raise ToolError("duplicate_turn")
                return True
        if self.negotiation.status in CLOSED:
            raise ToolError("finished")
        if self.revision != body.expected_revision:
            raise ToolError("stale_revision")
        return False


def recommended(plans: list[Plan]) -> Plan:
    def key(plan):
        m = plan.metrics
        return (-m.priority_ontime, -len(plan.assignments), m.spread_pp, m.spent, plan.plan_id)
    return min(plans[:2], key=key)


def explain(s: Scenario, plan: Plan, person: str, focus: str | None) -> str:
    staff = next(p for p in s.staff if p.id == person)
    tasks = {t.id: t for t in s.tasks}
    own = [a for a in plan.assignments if a.staff_id == person]
    free = {w: staff.capacity[str(w)] - plan.metrics.hours[person][str(w)] for w in s.windows}
    hours = ", ".join(f"вікно {w} — {h} год" for w, h in free.items())
    result = [f"Маю вільний час ({hours})."]
    if own:
        result.append("Мої завдання — " + ", ".join(f"{a.task_id}·{a.window}" for a in own) + ".")
    if focus:
        t = tasks[focus]
        a = positions(plan).get(focus)
        result.append(f"{focus} потребує {t.hours} год і {t.cost} од. Строк — вікно {t.due}.")
        if person not in t.eligible:
            result.append("Не маю допуску. Можуть виконати " + ", ".join(t.eligible) + ".")
        elif a and a.staff_id == person:
            result.append(f"Маю допуск. Робота у вікні {a.window}.")
            if a.window > t.due:
                result.append("Є запізнення.")
            elif s.id == "week-01":
                prior = plan.assignments[:plan.assignments.index(a)]
                available = s.budget - sum(tasks[x.task_id].cost for x in prior)
                start = staff.capacity["1"] - sum(tasks[x.task_id].hours for x in prior if x.staff_id == person)
                result.append(f"До призначення було {start} год і {available} од., "
                              f"відразу після — {start - t.hours} год і {available - t.cost} од.")
        else:
            fits = any(h >= t.hours for w, h in free.items() if w <= t.due)
            result.append("Маю допуск. " + ("Часу вистачає." if fits else "До строку бракує годин."))
            result.append(f"Зараз виконує {a.staff_id}." if a else "Завдання відкладено.")
    return " ".join(result)


def reason_for_consent(s: Scenario, plan: Plan, person: str, offer: Offer) -> str:
    tasks = {t.id: t for t in s.tasks}
    member = next(p for p in s.staff if p.id == person)
    released = {a.task_id: a for a in offer.before if a.staff_id == person}
    result = []
    for a in offer.after:
        if a.staff_id != person:
            if a.task_id in released:
                result.append(f"Передаю {a.task_id} колезі {a.staff_id}.")
            continue
        t = tasks[a.task_id]
        w = str(a.window)
        free = member.capacity[w] - plan.metrics.hours[person][w]
        freed = sum(tasks[x.task_id].hours for x in released.values() if x.window == a.window)
        result.append(f"Маю допуск до {t.id}. У вікні {w} доступно {free} год"
                      + (f" + {freed} год після обміну" if freed else "")
                      + f", потрібно {t.hours}. Строк — вікно {t.due}.")
    return " ".join(result)


@dataclass
class Turn:
    state: Dialogue
    replies: list[dict] = field(default_factory=list)
    candidate: Plan | None = None
    poll: dict[str, Position] = field(default_factory=dict)

    def say(self, text, author="coordinator", kind="answer", offer=None):
        self.replies.append(dict(author=author, recipient="head", text=text, kind=kind, offer_id=offer, source="rules"))

    def arguments(self, body: Submission) -> dict:
        state = self.state.model_dump(mode="json", include={"working_plan", "negotiation", "pending"})
        # MCP відновлює угоду з попереднього pending та події agreement координатора.
        return dict(run_id=str(self.state.run_id), actor_role="head", turn_id=body.turn_id,
                    expected_revision=body.expected_revision, input={"recipient": body.recipient, "text": body.text},
                    replies=self.replies, dialogue_state=state,
                    candidate=self.candidate.model_dump(mode="json") if self.candidate else None)

    def decide(self, s: Scenario, base: Plan, intent: Intent):
        d = self.state
        offer = d.pending
        n = d.negotiation
        if not offer or intent.offer_id != offer.offer_id:
            self.say("Ця пропозиція неактивна. Уточніть номер поточного обміну.", kind="clarify")
            return
        if intent.action == "reject":
            self.say(f"{offer.offer_id} відхилено. Робочий план без змін.", kind="reject", offer=offer.offer_id)
        else:
            # Перевіряємо також фактичні події, а не лише список згод у пропозиції.
            votes = {m.author: m.kind for m in d.messages
                     if m.offer_id == offer.offer_id and m.kind in ("accept", "reject", "counter")}
            if any(votes.get(pid) != "accept" for pid in offer.required):
                raise ToolError("invalid_agreement")
            try:
                working = revise(s, d.working_plan, offer)
            except InvalidPlan as exc:
                raise ToolError("invalid_agreement") from exc
            d.working_plan = working
            n.accepted_count += 1
            n.summary = f"Відносно {base.plan_id} — {changes(base.assignments, working.assignments)}. {score(working)}"
            self.say(f"Погоджено {offer.offer_id}. {score(working)} Для публікації C завершіть переговори.",
                     kind="agreement", offer=offer.offer_id)
        d.pending = None
        n.status = "discussing"

    def close(self, base: Plan):
        d = self.state
        n = d.negotiation
        if d.pending:
            self.say(f"Спочатку погодьте або відхиліть {d.pending.offer_id}.", kind="clarify")
        elif n.accepted_count:
            n.status = "agreed"
            self.candidate = d.working_plan.model_copy(update={
                "plan_id": "C", "title": "План C після переговорів",
                "reason": f"Основа {base.plan_id}. Угод — {n.accepted_count}. {n.summary}",
            })
            self.say(f"План C опубліковано. {n.summary} Остаточний вибір залишається на дошці.", kind="close")
        else:
            n.status = "no_agreement"
            self.say("Завершено без угод. План C не створено.", kind="close")

    def propose(self, s: Scenario, intent: Intent, recipient: str):
        d = self.state
        if d.pending and intent.action != "move":
            self.say(f"Уже є пропозиція {d.pending.offer_id}. Уточніть її або запропонуйте заміну.",
                     kind="clarify")
            return
        last = max((int(m.offer_id[1:]) for m in d.messages
                    if m.offer_id and re.fullmatch("U[0-9]{1,9}", m.offer_id)), default=0)
        focus = intent.focus
        if not focus and recipient != "all":
            focus = next((a.task_id for a in d.working_plan.assignments if a.staff_id == recipient
                          and a.task_id in d.working_plan.metrics.late), None)
        offer, why = find_offer(s, d.working_plan, f"U{last+1}", focus,
                                intent.person if intent.action == "move" else None)
        author = "coordinator" if recipient == "all" else recipient
        if not offer:
            self.say(why, author, "reject")
            return
        if d.pending and d.pending.after == offer.after:
            self.say(f"Це ті самі умови, що в {d.pending.offer_id}.", kind="clarify")
            return
        preview = revise(s, d.working_plan, offer)
        oid = offer.offer_id
        lead = offer.before[0].staff_id if recipient == "all" else recipient
        late = offer.before[0]
        due = next(t.due for t in s.tasks if t.id == late.task_id)
        self.say(f"{late.task_id} запізнюється. Строк — вікно {due}, призначено на {late.window}. "
                 f"Пропоную {oid}. {changes(offer.before, offer.after)}. Після обміну — {score(preview)}",
                 lead, "proposal", oid)
        for pid in sorted(offer.required, key=lambda p: p == lead):
            if any(a.staff_id == pid and a.window > 1 for a in offer.after):
                occupied = [a.task_id for a in d.working_plan.assignments
                            if a.staff_id == pid and a.window == 1]
                why = f"У першому вікні працюю над {', '.join(occupied)}. " if occupied else ""
                self.say(why + "Пропоную друге вікно в межах строку.", pid, "counter", oid)
            self.say(f"Погоджую {oid}. " + reason_for_consent(s, d.working_plan, pid, offer),
                     pid, "accept", oid)
        d.pending = offer
        d.negotiation.status = "awaiting_confirmation"


def previous_task(dialogue: Dialogue, recipient: str) -> str | None:
    """Лише неперервна серія запитань одному адресату з тієї самої спроби."""
    if recipient == "all":
        return None
    answered = False
    for msg in reversed(dialogue.messages):
        if msg.author != "head":
            if msg.author != recipient or msg.kind != "answer":
                return None
            answered = True
            continue
        if not answered or msg.recipient != recipient:
            return None
        intent = parse(msg.text)
        if intent.action == "follow_up":
            answered = False
            continue
        if intent.action == "facts" and len(task_ids(msg.text)) == 1:
            return intent.focus
        return None
    return None


def first_deadline(scenario: Scenario, plan: Plan, person: str, focus: str) -> str:
    task = next(t for t in scenario.tasks if t.id == focus)
    member = next(p for p in scenario.staff if p.id == person)
    assigned = positions(plan).get(focus)
    if person not in task.eligible:
        return f"Не можу взяти {focus} до першого строку. Немає допуску."
    if assigned and (assigned.staff_id, assigned.window) == (person, 1):
        return f"Так, {focus} уже в моєму першому вікні. Маю допуск, на роботу відведено {task.hours} год."
    free = member.capacity["1"] - plan.metrics.hours[person]["1"]
    if free < task.hours:
        return (f"Маю допуск до {focus}, але до першого строку вільно {free} год. "
                f"Потрібно {task.hours} год, спершу треба звільнити час.")
    if not assigned and plan.metrics.spent + task.cost > scenario.budget:
        return f"Маю допуск до {focus} та {free} год у першому вікні, але бракує бюджету."
    return (f"Так, до першого строку встигаю. Маю допуск до {focus}. "
            f"Вільний час на вікно 1 — {free} год, потрібно {task.hours} год. "
            "Поки що розподіл не змінився.")


def conflict(s: Scenario, plan: Plan) -> str:
    """Які роботи займають час виконавців запізнілих завдань у першому вікні."""
    by_id = positions(plan)
    tasks = {t.id: t for t in s.tasks}
    capacity = {p.id: p.capacity["1"] for p in s.staff}
    pairs = []
    for task in plan.metrics.late:
        person = by_id[task].staff_id
        occupied = [a.task_id for a in plan.assignments if a.staff_id == person and a.window == 1]
        if (tasks[task].due == 1 and occupied
                and capacity[person] - plan.metrics.hours[person]["1"] < tasks[task].hours):
            pairs.append(f"{person} виконує {', '.join(occupied)}, бракує часу на {task}")
    return " У першому вікні " + ", а ".join(pairs) + "." if pairs else ""


def opening(turn: Turn, text: str, plans: list[Plan]):
    last = turn.state.messages[-1].text if turn.state.messages else None
    best = recommended(plans)
    if POLL.search(text.casefold()):
        tip = ("Щоб запитати команду, спочатку виберіть спільну основу. "
               "Напишіть «Обираю A» або «Обираю B», потім запитайте «Хто підтримує варіант?».")
    else:
        tip = f"Рекомендую основу {best.plan_id}. {score(best)} Напишіть «Обираю A» або «Обираю B»."
    if last == tip:
        tip = f"Поки що бракує вибору плану. Почніть окремим повідомленням «Обираю {best.plan_id}»."
    turn.say(tip, kind="clarify")


def respond(run: Run, previous: Dialogue, body: Submission) -> Turn:
    d = previous.model_copy(deep=True)
    turn = Turn(d)
    n, s = d.negotiation, run.scenario
    intent = parse(body.text)
    if intent.action == "example":
        turn.say("Це приклад. Виберіть «Вставити приклад», перевірте текст без лапок і надішліть його.",
                 kind="clarify")
        return turn
    if intent.action == "ambiguous":
        turn.say("Вкажіть одну основу окремим повідомленням — «Обираю A» або «Обираю B».", kind="clarify")
        return turn
    if intent.action == "follow_up":
        focus = previous_task(d, body.recipient)
        if not focus or not d.working_plan:
            turn.say("Уточніть код завдання та адресата, щоб перевірити перший строк.", kind="clarify")
            return turn
        turn.say(first_deadline(s, d.working_plan, body.recipient, focus), body.recipient)
        return turn
    recipient = intent.person if intent.action == "facts" and body.recipient == "all" else body.recipient
    recipient = recipient or "all"
    staff = {p.id for p in s.staff}
    if ((intent.focus and intent.focus not in {t.id for t in s.tasks})
            or (intent.person and intent.person not in staff)):
        turn.say("Уточніть код роботи або співробітника за даними дошки.", kind="clarify")
        return turn
    week = s.id == "week-01"
    if week:
        base = run.proposals[1 if intent.base == "B" or re.search(r"\b[ВB]\b", body.text) else 0]
        if intent.action not in ("base", "facts"):
            turn.say("Контрольний тиждень допускає лише пояснення A і B. Запитайте про роботу чи години.")
            return turn
    else:
        if not n.base_plan_id and not intent.base:
            opening(turn, body.text, run.proposals)
            return turn
        if intent.base and intent.base != n.base_plan_id:
            if n.base_plan_id is not None:
                turn.say("Основа обміну вже визначена. Для іншої стратегії відкрийте нову спробу.",
                         kind="clarify")
                return turn
            n.base_plan_id = intent.base
            d.working_plan = run.proposals[0 if intent.base == "A" else 1].model_copy(deep=True)
            n.status = "discussing"
        base = run.proposals[0 if n.base_plan_id == "A" else 1]
    plan = d.working_plan or base
    if intent.action == "poll":
        opinions = positions_for_poll(s, plan)
        if recipient == "all":
            turn.poll = opinions
            for pid in PEOPLE:
                turn.say(opinions[pid].rules(), pid)
        else:
            turn.say(opinions[recipient].rules(), recipient)
        return turn
    if intent.action in ("accept", "reject"):
        turn.decide(s, base, intent)
    elif intent.action == "close":
        turn.close(base)
    elif intent.action in ("move", "suggest"):
        turn.propose(s, intent, recipient)
    elif intent.action == "clarify":
        tip = (f"Напишіть «Погоджую {d.pending.offer_id}» або «Відхиляю {d.pending.offer_id}»."
               if d.pending else "Запитайте про завдання або напишіть «Запропонуйте варіант».")
        turn.say("Уточніть намір. " + tip, kind="clarify")
    else:
        focus = intent.focus
        if recipient == "all" and focus and focus in positions(plan):
            recipient = positions(plan)[focus].staff_id
        if recipient != "all":
            answer = explain(s, plan, recipient, focus)
            if d.pending and recipient in d.pending.required:
                answer += " За умовами обміну. " + reason_for_consent(s, plan, recipient, d.pending)
            turn.say(answer, recipient)
        else:
            late = ", ".join(plan.metrics.late) or "немає"
            turn.say(f"Основа {base.plan_id}. {score(plan)} Запізнення — {late}." + conflict(s, plan))
        if intent.base and intent.action == "facts" and plan.metrics.late and not week and not d.pending:
            turn.propose(s, intent, recipient)
    return turn
