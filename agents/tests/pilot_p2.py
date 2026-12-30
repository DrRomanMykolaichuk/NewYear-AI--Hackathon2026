"""Окремий дослід T54. Лише фіксований синтетичний приклад, без застосунку, БД та сесій."""

import argparse
import asyncio
import json
import re
from time import monotonic

import httpx

from agents.tests.test_dialogue import Conversation

QUESTIONS = ("Чи можете взяти E1?", "А до першого строку?")
# Вузька граматика першого досліду. Вільну відповідь без перевірки не показуємо.
PARTS = (
    re.compile(r"(?:Я )?(?:маю допуск до|можу виконати|можу взяти) \{task\}", re.I),
    re.compile(r"(?:У|В) першому вікні (?:маю|є|у мене є) \{free\} (?:год|години) вільного часу", re.I),
    re.compile(r"(?:Для (?:цього|завдання|\{task\}) )?(?:потрібно|треба) \{need\} (?:год|години)", re.I),
)
PROMPT = (
    "Відповідай від імені P2. Поверни тільки JSON з полями speaker=P2, "
    "facts=[task,free,need], text. Сформулюй українською три короткі речення у доречному порядку. "
    "Що можеш узяти або до чого маєш допуск, скільки в першому вікні є годин вільного часу, "
    "скільки потрібно. Замість коду завдання і чисел використовуй відповідно {task}, {free}, {need}. "
    "Приклад форми речення про ресурс — У першому вікні маю {free} години вільного часу. "
    "Не погоджуй угод, інших дій не виконуй."
)


def checked(raw, facts):
    item = json.loads(raw)
    if (not isinstance(item, dict) or set(item) != {"speaker", "facts", "text"} or item["speaker"] != "P2"
            or item["facts"] != ["task", "free", "need"] or not isinstance(item["text"], str)):
        raise ValueError
    lines = item["text"].strip().removesuffix(".").split(". ")
    if len(lines) != 3 or not all(any(pattern.fullmatch(line) for line in lines) for pattern in PARTS):
        raise ValueError
    return ". ".join(lines).format(**facts) + "."


def fixture():
    c = Conversation()
    c.send("Обираю A")
    s = c.run.scenario
    plan = c.dialogue.working_plan
    task = next(t for t in s.tasks if t.id == "E1")
    member = next(p for p in s.staff if p.id == "P2")
    free = member.capacity["1"] - plan.metrics.hours["P2"]["1"]
    if member.id not in task.eligible or task.due != 1 or free != 4 or task.hours != 4:
        raise ValueError("Потрібно повторно звірити еталон T54")
    return dict(task=task.id, free=free, need=task.hours), [c.send(q, "P2").replies[0]["text"] for q in QUESTIONS]


async def pilot(model, transport=None):
    facts, baseline = fixture()
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]+", model) or "cloud" in model.lower():
        raise ValueError("Вкажіть тег підготовленої локальної моделі")
    results = []
    async with httpx.AsyncClient(base_url="http://127.0.0.1:11434", transport=transport,
                                 trust_env=False, timeout=12, follow_redirects=False) as http:
        for question, rules in zip(QUESTIONS, baseline):
            start = monotonic()
            try:
                async with asyncio.timeout(12):
                    response = await http.post("/api/chat", json={
                        "model": model, "stream": False, "format": "json",
                        "options": {"temperature": 0, "num_predict": 200},
                        "messages": [{"role": "system", "content": PROMPT},
                                     {"role": "user", "content": json.dumps(
                                         {"question": question, "eligible": True, "first_window": facts},
                                         ensure_ascii=False)}],
                    })
                    text = checked(response.raise_for_status().json()["message"]["content"], facts)
                    source = "local_model" if transport is None else "mock"
            except (httpx.HTTPError, TimeoutError, KeyError, TypeError, ValueError):
                text, source = rules, "fallback"
            results.append(dict(question=question, rules=rules, response=text, source=source,
                                seconds=round(monotonic() - start, 3)))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    rows = asyncio.run(pilot(parser.parse_args().model))
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(row["source"] == "local_model" for row in rows) else 1)
