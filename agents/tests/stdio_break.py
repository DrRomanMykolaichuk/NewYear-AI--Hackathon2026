"""Розрив тестового stdio до передавання запиту або після запису, до доставки відповіді."""

import json
import os
import subprocess
import sys
from pathlib import Path


def forward(flag):
    # Не використовувати з БД користувачів. Сервер працює лише на тестовому кластері.
    if Path(os.environ["DEPARTMENT_PG_HOME"]) != flag.parent / "pg" or not flag.parent.name.startswith("agents-s61-"):
        raise ValueError("Expected isolated test directory")
    with subprocess.Popen([sys.executable, "-B", "-m", "mcp_db.server"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as backend:
        try:
            for raw in sys.stdin.buffer:
                request = json.loads(raw)
                op = request.get("params", {}).get("name")
                fault = flag.read_text().split() if flag.exists() else []
                if fault == [op, "before"]:
                    flag.unlink()
                    return
                backend.stdin.write(raw)
                backend.stdin.flush()
                if "id" not in request:
                    continue
                while line := backend.stdout.readline():
                    reply = json.loads(line)
                    final = reply.get("id") == request["id"]
                    if final and fault == [op, "after"]:
                        if reply.get("result", {}).get("structuredContent", {}).get("ok") is True:
                            flag.unlink()
                        return
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
                    if final:
                        break
                else:
                    # Передати EOF клієнту, якщо тестовий сервер зупинився раніше.
                    return
        finally:
            # Закриваємо канал реального MCP і чекаємо зупинки його PostgreSQL
            # до розриву каналу клієнта, щоб наступне читання могло стартувати.
            backend.stdin.close()
            backend.wait(timeout=20)


if __name__ == "__main__":
    forward(Path(sys.argv[1]))
