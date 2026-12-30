"""S6.1. Реальні HTTP → stdio → PostgreSQL 17, дані в окремому тимчасовому каталозі."""

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from agents.gateway import StdioTools, ToolError, server_parameters
from agents.tests.integration_s32 import edit, task, versions
from agents.tests.integration_s4 import message
from agents.tests.test_api import RUNS, browser

RECOVER = "/api/v2/run-creations/current"


class Isolated(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory(prefix="agents-s61-"))
        params = server_parameters()
        params.env["DEPARTMENT_PG_HOME"] = str(Path(home) / "pg")
        self.tools = StdioTools(params, timeout=60)
        self.enterContext(patch.dict("os.environ", AGENTS_CHAT_PROVIDER="rules"))

    def interrupt(self, name, after):
        # Завершуємо власний MCP безпосередньо перед викликом або після
        # підтвердження транзакції. HTTP не одержує результату запису.
        call = self.tools.call

        async def once(tool, field, **args):
            if tool != name:
                return await call(tool, field, **args)
            if after:
                await call(tool, field, **args)
            await self.tools.close()
            raise ToolError()

        return patch.object(self.tools, "call", side_effect=once)


class Regression(Isolated):
    async def test_t37(self):
        async with browser(self.tools) as c:
            run = (await c.post(RUNS, json={"scenario_id": "grant-01", "mode": "human_first"})).json()
            url = RUNS + "/" + run["run_id"] + "/manual"
            before = (await c.get(url)).json()
            for w, draft, status, code in [(-1, 1, 422, "invalid_input"), (0, 1, 409, "stale_draft"),
                                           (0, 0, 422, "invalid_window")]:
                r = await c.put(url, json=edit([task("E1", "P2", w)]) | versions(draft))
                self.assertEqual((r.status_code, r.json()["detail"]), (status, code))
            self.assertEqual((await c.get(url)).json(), before)
        async with browser(self.tools, "education") as c:
            self.assertEqual((await c.put(url, json={"role": "head"})).status_code, 403)

    async def test_t53_t54_and_t55_recovery(self):
        async with browser(self.tools) as c:
            run = (await c.post(RUNS, json={"scenario_id": "grant-01"})).json()
            url = RUNS + "/" + run["run_id"]
            chat = url + "/chat"
            send = chat + "/messages"
            initial = "Беремо за основу A. Чому грант не встигає?"
            for index, (text, recipient) in enumerate([
                (f"Наприклад, «{initial}»", "all"), ("Напишіть кожен свої пропозиції", "all"),
                (initial, "all"), ("Маєте допуск до E1?", "P2"), ("А до першого строку?", "P2"),
            ]):
                data = message(text, index, recipient)
                if index in (2, 4):
                    with self.interrupt("append_turn", after=index == 4) as fault:
                        self.assertEqual((await c.post(send, json=data)).status_code, 503)
                        self.assertEqual(sum(a.args[0] == "append_turn" for a in fault.await_args_list), 1)
                    restored = (await c.get(chat)).json()
                    self.assertEqual(restored["revision"], index + int(index == 4))
                saved = await c.post(send, json=data)
                self.assertEqual(saved.status_code, 200, saved.text[:90])
                d = saved.json()
                self.assertEqual(d["revision"], index + 1)
                if index < 2:
                    self.assertIsNone(d["working_plan"])
                if index == 2:
                    self.assertEqual(d["pending"]["offer_id"], "U1")
                if index == 4:
                    self.assertEqual(d, restored)
                    self.assertIn("E1", d["messages"][-1]["text"])
                    self.assertEqual(d["messages"][-1]["author"], "P2")
            changed = await c.post(send, json=data | {"text": "Інший текст"})
            self.assertEqual((changed.status_code, changed.json()["detail"]), (409, "duplicate_turn"))
            self.assertEqual([m["seq"] for m in d["messages"]], list(range(1, len(d["messages"]) + 1)))
            self.assertEqual(sum(m["author"] == "head" for m in d["messages"]), 5)
            self.assertEqual((await c.get(url)).json()["proposals"], run["proposals"])
            self.assertEqual((await c.get(chat)).json(), d)


class Legacy(Isolated):
    """Тільки для перевірки сумісності з базовим MCP S5."""

    async def test_key_never_downgrades_to_unkeyed_create(self):
        async with browser(self.tools) as c:
            headers = {"Idempotency-Key": str(uuid4())}
            data = {"scenario_id": "grant-01"}
            for r in (await c.post(RUNS, json=data, headers=headers), await c.get(RECOVER, headers=headers)):
                self.assertEqual((r.status_code, r.json()), (503, {"detail": "mcp_unavailable"}))
            self.assertEqual((await c.post(RUNS, json=data)).status_code, 201)


class Creation(Isolated):
    """Запускати тільки з mcp_db S6.1. За відсутності контракту тест мусить впасти."""

    async def test_t33_t34_persistent_mapping(self):
        headers = {"Idempotency-Key": str(uuid4())}
        data = {"scenario_id": "grant-01", "mode": "human_first"}
        async with browser(self.tools) as c:
            for after in (False, True):
                with self.interrupt("create_run", after):
                    self.assertEqual((await c.post(RUNS, json=data, headers=headers)).status_code, 503)
                result = await c.get(RECOVER, headers=headers)
                self.assertEqual(result.status_code, 200 if after else 404)
            run = result.json()
            self.assertEqual(run["proposals"], [])
            url = RUNS + "/" + run["run_id"] + "/manual"
            self.assertEqual((await c.put(url, json=edit([task("E1", "P2")]) | versions(0))).status_code, 200)
            fixed = await c.post(url + "/finalize", json=versions(1))
            self.assertEqual(fixed.status_code, 200)
        async with browser(self.tools) as c:
            replay = await c.post(RUNS, json=data, headers=headers)
            self.assertEqual(replay.status_code, 200)
            self.assertEqual(replay.json(), fixed.json())
            changed = await c.post(RUNS, json=data | {"scenario_id": "course-01"}, headers=headers)
            self.assertEqual((changed.status_code, changed.json()["detail"]), (409, "creation_conflict"))
            new = {"Idempotency-Key": str(uuid4())}
            results = await asyncio.gather(*(c.post(RUNS, json=data, headers=new) for _ in range(4)))
            self.assertEqual(sorted(r.status_code for r in results), [200, 200, 200, 201])
            self.assertEqual(len({r.json()["run_id"] for r in results}), 1)
            self.assertNotEqual(results[0].json()["run_id"], run["run_id"])
            self.assertEqual((await c.post(RUNS, json=data)).status_code, 201)

    async def test_t55_persisted_sources(self):
        async with browser(self.tools) as c:
            run = (await c.post(RUNS, json={"scenario_id": "grant-01"})).json()
            chat = RUNS + "/" + run["run_id"] + "/chat"
            data = message("Обираю A", 0)
            result = (await c.post(chat + "/messages", json=data)).json()
            await self.tools.close()
            self.assertEqual((await c.get(chat)).json(), result)
            self.assertEqual(result["messages"][1].get("source"), "rules")
