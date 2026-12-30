"""Один локальний процес stdio на застосунок. Після збою жодних повторів запису."""

import asyncio
import json
import os
import sys
from contextlib import suppress
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult, TextContent

ROOT = Path(__file__).resolve().parents[1]
DB_ENV = {"DEPARTMENT_PG_HOME", "PORTABLE_PG_BIN"}


def server_parameters() -> StdioServerParameters:
    # Не передаємо дочірньому процесу роль користувача або токени Codespaces.
    env = {key: value for key, value in os.environ.items() if key in DB_ENV}
    return StdioServerParameters(
        command=sys.executable,
        args=["-B", "-X", "utf8", "-m", "mcp_db.server"],
        cwd=ROOT,
        env=env,
    )


class ToolError(Exception):
    def __init__(self, code: str = "mcp_unavailable"):
        super().__init__(code)
        self.code = code


def unpack(result: CallToolResult, field: str | tuple[str, ...]):
    payload = result.structuredContent
    if payload is None and len(result.content) == 1 and isinstance(result.content[0], TextContent):
        try:
            payload = json.loads(result.content[0].text)
        except ValueError:
            raise ToolError() from None
    if not isinstance(payload, dict):
        raise ToolError()
    if payload.get("ok") is False:
        error = payload.get("error")
        if isinstance(error, dict):
            error = error.get("code")
        if isinstance(error, str):
            raise ToolError(error)
        raise ToolError()
    fields = (field,) if isinstance(field, str) else field
    if result.isError or payload.get("ok") is not True or not all(key in payload for key in fields):
        raise ToolError()
    return payload[field] if isinstance(field, str) else {k: payload[k] for k in fields}


class StdioTools:
    def __init__(self, params: StdioServerParameters, timeout: float = 10):
        self.params = params
        self.timeout = timeout
        self._lock = asyncio.Lock()
        self._owner: asyncio.Task | None = None

    async def _own_session(self, ready: asyncio.Future, stop: asyncio.Event):
        # Обидва контексти SDK мають відкриватися й закриватися в тій самій задачі.
        try:
            async with stdio_client(self.params) as streams, ClientSession(*streams) as session:
                await session.initialize()
                schema = await session.list_tools()
                self._parameters = {t.name: set(t.inputSchema.get("properties", {})) for t in schema.tools}
                if not ready.done():
                    ready.set_result(session)
                    await stop.wait()
        except Exception:
            if not ready.done():
                ready.set_exception(ToolError())

    async def close(self):
        if self._owner is not None:
            self._stop.set()
            if not self._ready.done() or self._ready.cancelled():
                self._owner.cancel()
            with suppress(asyncio.CancelledError):
                await self._owner
            self._owner = None

    async def call(self, name: str, field: str | tuple[str, ...], *, _caller=None, **arguments):
        async with self._lock:
            if self._owner is None or self._owner.done():
                self._ready = asyncio.get_running_loop().create_future()
                self._stop = asyncio.Event()
                self._owner = asyncio.create_task(self._own_session(self._ready, self._stop))
            try:
                async with asyncio.timeout(self.timeout):
                    session = await self._ready
                    params = self._parameters.get(name, set())
                    if "weights" in arguments and "weights" not in params:
                        raise ToolError()
                    if name == "get_creation" or "creation_id" in arguments:
                        # Старий MCP може проігнорувати зайві параметри. Не допустити
                        # створення без ключа, навіть якщо інструменти оновлено частково.
                        required = {"actor_ref", "creation_id", "actor_role"}
                        if not all(required <= self._parameters.get(tool, set())
                                   for tool in ("create_run", "get_creation")):
                            raise ToolError()
                    if "exercise_id" in arguments:
                        if ("exercise_id" not in self._parameters.get("create_run", set())
                                or not {"exercise_id", "actor_ref", "actor_role"} <=
                                self._parameters.get("get_exercise_conditions", set())):
                            raise ToolError()
                    if _caller and "actor_ref" in params:
                        arguments.setdefault("actor_ref", _caller[0])
                        if "actor_role" in params:
                            arguments.setdefault("actor_role", _caller[1])
                    if name == "append_turn" and "get_creation" not in self._parameters:
                        # S5 не зберігає походження. Обираємо формат ДО єдиного запису.
                        arguments["replies"] = [{k: v for k, v in reply.items() if k != "source"}
                                                for reply in arguments["replies"]]
                    result = await session.call_tool(name, arguments)
            except ToolError:
                raise
            except asyncio.CancelledError:
                await self.close()
                raise
            except Exception as exc:
                await self.close()
                raise ToolError() from exc
            return unpack(result, field)
