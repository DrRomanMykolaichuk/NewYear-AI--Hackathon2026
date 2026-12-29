"""Необов'язкова модель обирає одне уточнення із перевірених варіантів."""

import asyncio
import json
import os
import re

import httpx

from .dialogue import CLOSED, Submission, Turn

GROQ = "https://api.groq.com/openai/v1/chat/completions"
OLLAMA = "http://127.0.0.1:11434/api/chat"


def provider() -> str:
    choice = os.getenv("AGENTS_CHAT_PROVIDER", "rules").strip().lower()
    if choice == "groq" and os.getenv("GROQ_API_KEY"):
        return choice
    if choice == "ollama" and os.getenv("AGENTS_OLLAMA_MODEL"):
        return choice
    return "rules"


async def suggest_question(turn: Turn, body: Submission) -> str:
    """Жодних повідомлень, назв сценарію, ID спроби або довільних рядків у запиті."""
    mode = provider()
    state = turn.state
    plan = state.working_plan
    if mode == "rules" or not plan or state.negotiation.status in CLOSED:
        return "rules"

    choices = ["Який стан розподілу?", "Який розмах навантаження?"]
    scope = state.pending.after if state.pending else plan.assignments
    ids = [a.task_id for a in scope if re.fullmatch("[EGNS][1-9]", a.task_id)
           and (body.recipient == "all" or a.staff_id == body.recipient)]
    for tid in ids:
        if tid in plan.metrics.late:
            choices.append(f"Чому {tid} запізнюється?")
        elif state.pending:
            choices.append(f"Чи не порушимо строк {tid}?")
    data = dict(recipient=body.recipient, ontime=plan.metrics.priority_ontime,
                total=plan.metrics.priority_total, pending=bool(state.pending),
                late=[tid for tid in ids if tid in plan.metrics.late], options=dict(enumerate(choices, 1)))
    messages = [
        {"role": "system", "content": "Вибери одне наступне запитання для завідувача. "
         "Насамперед уточни строк запізнілого завдання або ризик обміну. "
         "Поверни тільки номер варіанта цифрою."},
        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
    ]
    if mode == "groq":
        url = GROQ
        headers = {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]}
        payload = dict(model=os.getenv("AGENTS_GROQ_MODEL", "openai/gpt-oss-20b"),
                       messages=messages, temperature=0, max_completion_tokens=256)
    else:
        url = OLLAMA
        headers = {}
        payload = dict(model=os.environ["AGENTS_OLLAMA_MODEL"], messages=messages, stream=False,
                       options={"temperature": 0, "num_predict": 24})
    try:
        async with asyncio.timeout(6), httpx.AsyncClient(trust_env=False, timeout=5) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()
            message = result["choices"][0]["message"] if mode == "groq" else result["message"]
            choice = message["content"].strip()
            if choice not in {str(i) for i in data["options"]}:
                return "rules"
    except (TimeoutError, httpx.HTTPError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        return "rules"
    label = "Groq" if mode == "groq" else "Ollama"
    turn.say(f"{label} · Можна уточнити «{choices[int(choice) - 1]}»")
    return mode
