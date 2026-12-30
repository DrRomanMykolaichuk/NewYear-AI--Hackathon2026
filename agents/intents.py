"""Обмежений український словник. Дії зі згодою вимагають цілої однозначної фрази."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Intent:
    action: str
    base: str | None = None
    focus: str | None = None
    person: str | None = None
    offer_id: str | None = None


DECISION = re.compile(
    r"(?P<verb>погоджую|погоджуюся на|підтверджую|приймаю|схвалюю|відхиляю|відмовляюся від|скасовую)"
    r"\s+(?:(?:обмін|угоду|пропозицію)\s+)?(?P<number>u[1-9]\d*)[.!]?"
)
BASE = re.compile(r"^(?:беремо|беру|обираю|обираємо|вибираю|починаємо з|працюймо з)"
                  r"\s+(?:за основу |основу |основою )?(?:план[уом]* )?([abав])(?=[.!,: ]|$)")
MOVE = re.compile(r"\b(?:переда\w*|переді\w*|передай\w*|доручи\w*|віддай\w*|замін\w*|признач(?:те|ити|аю|аємо)?)\b")
ASK = re.compile(r"альтернатив|варіант|запропону|як (?:можна )?(?:прискорити|встигнути|покращити)"
                 r"|що (?:можна )?зробити|обмін|звільни|перенес|заміна|поліпш|як вирішити")
FACT = re.compile(r"чому|поясн|навіщо|годин|навантаж|залиш|бюджет|строк|встиг|запізн|вільн"
                  r"|можете|ситуаці|розподіл|статус|термін|вистач|допуск|готов|стан\b")


POLL = re.compile(r"кож(?:ен|ний|на|ного)|хто підтрим|думк\w* (?:команди|усіх)|[ув]сі співробітники|опита(?:й|ти|ння)|позиці[їю] (?:команди|усіх)|хто має зауваж")
FOLLOW_UP = re.compile(
    r"(?:а |і |то )?(?:ви |чи )?(?:встигаєте |встигнете |зможете |можете |вистачить часу )?"
    r"(?:до першого (?:строку|терміну|дедлайну)|(?:у|в) першому вікні|до кінця першого вікна)"
    r"(?: встигнете| зможете| вистачить часу)?[?!.]*"
)


def task_ids(text: str) -> set[str]:
    return {v.upper() for v in re.findall(r"\b[a-z]\d+\b", text.lower()) if v[0] not in "pu"}


def parse(text: str) -> Intent:
    line = " ".join(text.casefold().split())
    # Цитата не повинна перетворитися на команду, навіть якщо містить «передай».
    if re.match(r"^(?:наприклад\b|приклад\b|[«“„\"])", line):
        return Intent("example")
    if FOLLOW_UP.fullmatch(line):
        return Intent("follow_up")
    if re.fullmatch(r"(?:завершую|закінчую|завершити|завершуємо) (?:переговори|обговорення)[.!]?", line):
        return Intent("close")
    decision = DECISION.fullmatch(line)
    if decision:
        reject = decision["verb"] in ("відхиляю", "відмовляюся від", "скасовую")
        return Intent("reject" if reject else "accept", offer_id=decision["number"].upper())
    # Згадки номера, цитати, заперечення і складені фрази ніколи не є згодою.
    if re.search(r"[«“„\"]", line):
        return Intent("clarify")
    # A request to explain the workload after an exchange addresses the team.
    # A named assignment or a single recipient still stays a directed question.
    if not task_ids(line) and re.search(r"навантаження (?:після|до) (?:обміну|угоди)", line):
        return Intent("poll")
    if POLL.search(line) or re.search(r"ваш[аі] (?:позиці|думк)|що (?:вам )?заважає", line):
        return Intent("poll")
    if re.search(r"погодж|приймаю|відхиля|підтвердж|заверш|схвал|скасовую|відмовляюся", line):
        return Intent("facts" if FACT.search(line) else "clarify")
    choice = BASE.match(line)
    base = None
    if choice:
        base = {"а": "A", "в": "B"}.get(choice[1], choice[1].upper())
        line = line[choice.end():].lstrip(".,!: ")
        other = "bв" if base == "A" else "aа"
        if (re.match(r"(?:чи\b|або\b|і\b|та\b|/|\?)", line)
                or re.search(rf"\b(?:[ab]|(?:план|основа|обираю|основу) [{other}])\b", line)):
            return Intent("ambiguous")
    tasks = re.findall(r"\b[a-z]\d+\b", line)
    ids = [x.upper() for x in tasks if x[0] not in "pu"]
    people = [x.upper() for x in tasks if x.startswith("p")]
    focus = ids[0] if ids else None
    if MOVE.search(line) and not re.search(r"\bне\s+(?:перед|замі|доруч|признач)", line):
        if len(ids) != 1 or len(people) != 1 or re.search(r"\bвікн\w*", line):
            return Intent("clarify", base)
        return Intent("move", base, focus, people[0])
    if ASK.search(line) and not re.search(r"чому|поясн|\bне\s+пропон|[«“\"]", line):
        if len(ids) > 1 and "без затримки" not in line:
            return Intent("clarify", base)
        return Intent("suggest", base, focus)
    if base and not line:
        return Intent("base", base)
    if FACT.search(line) or focus:
        return Intent("facts", base, focus, people[0] if len(people) == 1 else None)
    return Intent("clarify", base)
