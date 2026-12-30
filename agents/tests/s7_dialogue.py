"""T60 synthetic corpus. Check facts and transitions independently of the response generator."""

import asyncio
import os
import statistics
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from agents.gateway import StdioTools, server_parameters
from agents.tests.integration_s4 import message
from agents.tests.test_api import RUNS, browser
from mcp_db.cluster import DATABASE, running_cluster
from mcp_db.database import Store

CASES = (
    ("grant-01", "all", "Які ваші позиції щодо плану A?"),
    ("grant-01", "all", "Кожен поясніть свої можливості й обмеження в поточному плані."),
    ("grant-01", "all", "Які ваші позиції після погодженого U1?"),
    ("grant-01", "all", "Поясніть актуальне навантаження після обміну."),
    ("grant-01", "P3", "Чи можеш виконати E3?"),
    ("grant-01", "P3", "Поясни можливість призначення E3 тобі."),
    ("course-01", "P1", "Як прискорити N1 без затримки S1?"),
    ("course-01", "P1", "Запропонуйте варіант для N1."),
    ("week-01", "P5", "Поясни призначення R3."),
    ("week-01", "P5", "Які умови виконання R3 для тебе?"),
)

# Facts and reasons are checked separately. No production planner as the reference.
PRE = {
    "P1": (("E1 у вікні 1 (4 год)", "G1 у вікні 2"), ("G1", "E1 має взяти P2 у вікні 1")),
    "P2": (("вікно 1 · 4 год",), ("допуск до E1", "у вікні 1 за 4 год")),
    "P3": (("E2 у вікні 1 (3 год)", "вікно 2 · 3 год"), ("допуск до E3", "у вікні 2 за 2 год")),
    "P4": (("G2 у вікні 1 (3 год)",), ("Не маю допуску до G1, G3", "строк G2")),
    "P5": (("E3 у вікні 1 (2 год)", "G3 у вікні 2"), ("допуск до G3", "E3 має взяти P3 у вікні 2")),
}
POST = PRE | {
    "P1": (("G1 у вікні 1", "вікно 1 · 0 год"), ("Не маю допуску до G3", "строк G1")),
    "P2": (("E1 у вікні 1", "вікно 1 · 0 год"), ("Не маю допуску до G3", "строк E1")),
    "P4": (("G2 у вікні 1",), ("Не маю допуску до G3", "строк G2")),
}
SINGLE = {
    "P3": (("вікно 2 — 3 год", "E3 потребує 2 год"), ("Маю допуск", "Часу вистачає")),
    "P1": (("S3",), ("Немає допустимого обміну", "Порушили б строк")),
    "P5": (("R3 потребує 4 год", "було 4 год і 5 од."), ("Маю допуск", "0 год і 2 од.")),
}


async def run(home):
    # The early S3 variant is only in this temporary database.
    with running_cluster(home) as pg:
        Store(pg).initialize()
        with pg.connect(DATABASE) as conn:
            assert conn.execute("UPDATE tasks SET due=1 WHERE scenario_id='course-01' AND id='S3'").rowcount == 1
    params = server_parameters()
    params.env["DEPARTMENT_PG_HOME"] = str(home)
    tools = StdioTools(params, timeout=60)
    delays = []
    facts = actions = received = 0
    async with browser(tools) as client:
        for i, (scenario, who, text) in enumerate(CASES, 1):
            created = await client.post(RUNS, json={"scenario_id": scenario})
            created.raise_for_status()
            url = RUNS+"/"+created.json()["run_id"]+"/chat"
            prep = []
            if scenario == "grant-01":
                prep = ["Беремо за основу A. Чому грант не встигає?"]
                if i in (3, 4):
                    prep.append("Погоджую U1")
            elif scenario == "course-01":
                prep = ["Обираю B"]
            for rev, intro in enumerate(prep):
                (await client.post(url+"/messages", json=message(intro, rev))).raise_for_status()
            before = (await client.get(url)).json()
            body = message(text, len(prep), who)
            start = perf_counter()
            response = await client.post(url+"/messages", json=body)
            delays.append((perf_counter()-start)*1000)
            response.raise_for_status()
            after = response.json()
            assert after["revision"] == before["revision"] + 1
            assert all(before[k] == after[k] for k in ("negotiation", "pending", "working_plan"))
            rows = [m for m in after["messages"] if m["turn_id"] == body["turn_id"] and m["author"] != "head"]
            required = (PRE if i < 3 else POST) if who == "all" else {who: SINGLE[who]}
            assert len({m["author"] for m in rows}) == len(rows)
            actual = {m["author"]: m for m in rows}
            missing = []
            for pid, (checks, reason) in required.items():
                m = actual.get(pid, {})
                line = m.get("text", "")
                valid = m.get("source") == "rules" and m.get("recipient") == "head"
                correct = valid and all(t in line for t in checks)
                justified = valid and all(t in line for t in reason) and m["kind"] == (
                    "reject" if scenario == "course-01" else "answer")
                facts += correct
                actions += justified
                received += pid in actual
                if not (correct and justified):
                    missing.append(pid)
            print(i, "missing or incorrect", missing, "ms", round(delays[-1], 2))
    print("requests", len(delays), "employee responses", received, "facts", facts, "reasons", actions)
    print("first/median/max ms", *(round(x, 2) for x in (delays[0], statistics.median(delays), max(delays))))
    assert received == facts == actions == 26


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, AGENTS_CHAT_PROVIDER="rules"):
        asyncio.run(run(Path(folder)/"pg"))
