"""Приватна звірка T04 через запущений HTTP API. З UUID виконує лише читання."""

import argparse
from uuid import UUID

import httpx


def check(client: httpx.Client, run_id: UUID | None) -> UUID:
    def read(response, expected=200):
        if response.status_code != expected:
            raise SystemExit(f"HTTP {response.status_code}: {response.text[:120]}")
        return response.json()

    created = None
    if run_id is None:
        catalog = read(client.get("/api/v2/scenarios"))
        if "week-01" not in [row["id"] for row in catalog]:
            raise SystemExit("У каталозі немає week-01.")
        created = read(client.post("/api/v2/runs", json={"scenario_id": "week-01"}), 201)
        run_id = UUID(created["run_id"])
        print(f"Спробу створено. Повторне читання: python -m agents.check_s2 {run_id}")

    run = read(client.get(f"/api/v2/runs/{run_id}"))
    if created and any(created[key] != run[key] for key in ("scenario", "revision", "proposals")):
        raise SystemExit("Після читання змінилися початкові умови, версія або плани.")
    if (run["run_id"], run["scenario"]["id"], run["revision"], run["status"]) != (
        str(run_id),
        "week-01",
        0,
        "open",
    ):
        raise SystemExit("UUID, сценарій або стан відрізняються від очікуваних у S2.")
    results = []
    for plan in run["proposals"]:
        m = plan["metrics"]
        hours = sum(person["1"] for person in m["hours"].values())
        results.append((plan["plan_id"], m["priority_ontime"], hours, m["spent"]))
    if results != [("A", 7, 28, 12), ("B", 5, 22, 14)]:
        raise SystemExit(f"Розбіжність з еталонами week-01: {results}")
    print(f"Перевірено {run_id} · A 7/9, 28 год, 12 од. · B 5/9, 22 год, 14 од.")
    return run_id


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", nargs="?", type=UUID, help="UUID для повторного читання")
    args = parser.parse_args()
    try:
        with httpx.Client(base_url="http://127.0.0.1:8000", timeout=30, trust_env=False) as client:
            check(client, args.run_id)
    except httpx.HTTPError as exc:
        raise SystemExit("Перевірте локальний сервер. Запит автоматично не повторено.") from exc
