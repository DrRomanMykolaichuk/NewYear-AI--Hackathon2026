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
DB_ENV = {
    "DATABASE_URL",
    "PGHOST",
    "PGPORT",
    "PGUSER",
    "PGDATABASE",
    "PGPASSWORD",
    "PGPASSFILE",
    "PGSSLMODE",
}


def server_parameters() -> StdioServerParameters:
    # Не передаємо дочірньому процесу роль користувача або токени Codespaces.
    env = {
        key: value for key, value in os.environ.items() if key.startswith("MCP_DB_") or key in DB_ENV
    }
    return StdioServerParameters(
        command=sys.executable,
        args=["-B", "-m", "mcp_db.server"],
        cwd=ROOT,
        env=env,
    )


class ToolError(Exception):
    def __init__(self, code: str = "mcp_unavailable"):
        super().__init__(code)
        self.code = code


def unpack(result: CallToolResult, field: str):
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
    if result.isError or payload.get("ok") is not True or field not in payload:
        raise ToolError()
    return payload[field]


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

    async def call(self, name: str, field: str, **arguments):
        async with self._lock:
            if self._owner is None or self._owner.done():
                self._ready = asyncio.get_running_loop().create_future()
                self._stop = asyncio.Event()
                self._owner = asyncio.create_task(self._own_session(self._ready, self._stop))
            try:
                async with asyncio.timeout(self.timeout):
                    session = await self._ready
                    result = await session.call_tool(name, arguments)
            except asyncio.CancelledError:
                await self.close()
                raise
            except Exception as exc:
                await self.close()
                raise ToolError() from exc
            return unpack(result, field)
