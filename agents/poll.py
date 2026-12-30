"""Позиції віртуальних співробітників. Опитування не змінює угод."""

import asyncio
import json
import re
from dataclasses import dataclass

import httpx

from .exchanges import find_offer
from .models import Plan, Scenario

BUDGET_SECONDS = 12
PEOPLE = ("P1", "P2", "P3", "P4", "P5")


@dataclass(frozen=True)
class Position:
    person: str
    work: str
    resource: str
    action: str

    def rules(self):
        return f"{self.work}. {self.resource}. {self.action}."


def positions_for_poll(s: Scenario, plan: Plan) -> dict[str, Position]:
    """Для кожної затримки спочатку знайти обмін, який проходить перевірки плану."""
    tasks = {task.id: task for task in s.tasks}
    offers = []
    for tid in plan.metrics.late:
        offer, _ = find_offer(s, plan, "preview", tid)
        if offer and offer.before[0].task_id == tid:
            offers.append(offer)
    result = {}
    for member in s.staff:
        who = member.id
        own = [a for a in plan.assignments if a.staff_id == who]
        work = ", ".join(f"{a.task_id} у вікні {a.window} ({tasks[a.task_id].hours} год)" for a in own)
        work = "Виконую " + work if work else "Поки що не маю призначень"
        free = {w: member.capacity[str(w)] - plan.metrics.hours[who][str(w)] for w in s.windows}
        resource = "Вільний час — " + ", ".join(f"вікно {w} · {h} год" for w, h in free.items())
        option = next((o for o in offers if who in o.required), None)
        if option:
            moves = []
            for a in option.after:
                task = tasks[a.task_id]
                if a.staff_id == who:
                    moves.append(f"маю допуск до {a.task_id}, можу виконати у вікні {a.window} за {task.hours} год")
                elif any(b.task_id == a.task_id and b.staff_id == who for b in option.before):
                    moves.append(f"для цього {a.task_id} має взяти {a.staff_id} у вікні {a.window}")
            action = "Щоб встигнути в строк, " + ", ".join(moves) + ". Витрати не зміняться"
        else:
            blocked = [tid for tid in plan.metrics.late if who not in tasks[tid].eligible]
            if blocked:
                action = "Не маю допуску до " + ", ".join(blocked) + ". Зберігаю свій розподіл"
            elif plan.metrics.late:
                action = "Не бачу обміну зі своєю участю, який поліпшить строки без втрати виконаних завдань"
            else:
                action = "Серед призначених робіт немає запізнень. Пропоную зберегти розподіл"
            if own and tasks[own[0].task_id].due == own[0].window:
                action += f", щоб не порушити строк {own[0].task_id}"
        if s.id == "grant-01":
            if who == "P1" and member.capacity["1"] < tasks["G1"].hours:
                resource += (f". Для G1 потрібно {tasks['G1'].hours} год до кінця першого вікна, "
                             f"мій ліміт — {member.capacity['1']}. Вчасно виконати G1 не можу")
            if who == "P3" and member.capacity["2"] == 0:
                resource += ". У другому вікні ліміт 0 год. Взяти E3 у цьому вікні не можу"
            if who == "P5" and not any(member.capacity.values()) and tasks["G3"].eligible == ["P5"]:
                action = ("В обох вікнах ліміт 0 год. Лише я маю допуск до G3. "
                          "Іншого виконавця немає, повна заявка до першого строку неможлива")
            if who == "P5" and s.budget == 10:
                resource += f". Бюджет {s.budget}, залишок {s.budget - plan.metrics.spent}"
                if "G3" in plan.metrics.deferred:
                    action = (f"Для G3 до першого строку потрібно {tasks['G3'].cost} од. "
                              "Перегляньмо розподіл бюджету перед призначенням")
            if "X1" in tasks and who in tasks["X1"].eligible:
                current = next((a for a in plan.assignments if a.task_id == "X1"), None)
                status = f"{current.staff_id}, вікно {current.window}" if current else "відкладено"
                resource += f". X1 потребує 2 год до кінця першого вікна. У плані — {status}"
        result[who] = Position(who, work, resource, action)
    return result


# Генератор не задає факти, текст рішення чи ідентифікатор угоди.
# Дозволяємо лише безпечні зв'язки між трьома перевіреними фрагментами.
CLAUSE = re.compile(r"(?:Моя позиція — |Щодо роботи — |Щодо часу — |Моя пропозиція — )?\{(work|resource|action)\}")


def render(position: Position, answer: dict) -> str:
    if not isinstance(answer, dict) or set(answer) != {"person", "text"} or answer["person"] != position.person:
        raise ValueError
    text = answer["text"]
    if not isinstance(text, str) or len(text) > 180:
        raise ValueError
    lines = text.strip().removesuffix(".").split(". ")
    references = [CLAUSE.fullmatch(line) for line in lines]
    if len(lines) != 3 or {match[1] for match in references if match} != {"work", "resource", "action"}:
        raise ValueError
    return ". ".join(lines).format(work=position.work, resource=position.resource, action=position.action) + "."


def local_writer(model: str):
    """Лише окремий приватний дослід. Жодної історії, стану D або профілів людей."""
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]+", model) or "cloud" in model.lower():
        raise ValueError("Expected local model tag")

    async def write(position):
        prompt = ("Сформулюй для " + position.person + " три речення українською. "
                  "Поверни JSON лише з person та text. Використай кожен фрагмент один раз "
                  "у доречному порядку — {work}, {resource}, {action}. Між реченнями крапка і пробіл. "
                  "Перед фрагментом можливий вступ «Моя позиція — » або без вступу. "
                  "Не додавай фактів, чисел, згод чи команд.")
        async with httpx.AsyncClient(trust_env=False, timeout=BUDGET_SECONDS) as client:
            response = await client.post("http://127.0.0.1:11434/api/chat", json={
                "model": model, "stream": False, "format": "json",
                "messages": [{"role": "system", "content": prompt}],
                "options": {"temperature": 0, "num_predict": 140},
            })
            return json.loads(response.raise_for_status().json()["message"]["content"])
    return write


async def phrase(positions, writer, budget=BUDGET_SECONDS):
    """Один дедлайн для всіх п'яти. Жодній задачі не передаємо змінний об'єкт ходу."""
    async def draft(position):
        try:
            return render(position, await writer(position))
        except (ValueError, KeyError, TypeError, IndexError, TimeoutError, httpx.HTTPError, RuntimeError):
            return None

    tasks = {pid: asyncio.create_task(draft(positions[pid])) for pid in PEOPLE}
    try:
        done, _ = await asyncio.wait(tasks.values(), timeout=min(budget, BUDGET_SECONDS))
        results = {}
        for pid, task in tasks.items():
            text = task.result() if task in done and not task.cancelled() and not task.exception() else None
            results[pid] = (text, "local_model") if text else (positions[pid].rules(), "fallback")
        return results
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
