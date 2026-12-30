"""T50: eight concurrent Store calls and injected pre-commit failure."""
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier
from unittest.mock import patch
from mcp_db.cluster import running_cluster
from mcp_db.database import Store
from mcp_db.validators import validate_initial_plans
from test_manual import reference


def race(pg, operation):
    barrier = Barrier(8)
    connect = pg.connect
    backends = set()

    @contextmanager
    def synchronized(*args, **kwargs):
        with connect(*args, **kwargs) as conn:
            backends.add(conn.info.backend_pid)
            barrier.wait(timeout=20)
            yield conn

    with patch.object(pg, "connect", synchronized), ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: operation(), range(8)))
    if len(backends) != 8:
        raise AssertionError("Expected eight simultaneous PostgreSQL connections")
    return results


class AtomicityTests(unittest.TestCase):
    def test_three_catalogs(self):
        with tempfile.TemporaryDirectory() as tmp:
            with running_cluster(Path(tmp)/"cluster") as pg:
                store = Store(pg)
                store.initialize()
                for sid in ("week-01","grant-01","course-01"):
                    with self.subTest(scenario=sid):
                        scenario = store.get_scenario(sid)
                        plans = reference(scenario)
                        run = store.create_run(sid,"2.0",plans,"head",
                            validate_initial_plans,mode="human_first")["run"]
                        rid = run["run_id"]
                        assignments = plans[0]["assignments"]
                        saved = race(pg, lambda: store.save_manual_draft(
                            rid,"head",0,0,"blank",assignments))
                        self.assertEqual(sum(r["ok"] for r in saved),1)
                        self.assertEqual([r["error"] for r in saved if not r["ok"]],
                                         ["stale_draft"]*7)
                        draft = store.get_manual_draft(rid,"head")["draft"]
                        self.assertEqual((draft["revision"],draft["draft_revision"]),(0,1))
                        candidate = {**plans[0],"plan_id":"D"}
                        def finalize():
                            return store.finalize_manual_plan(rid,"head",0,1,candidate)
                        # _run is called after the SQL mutations, before context commit.
                        with patch.object(store,"_run",side_effect=RuntimeError("injected rollback")):
                            with self.assertRaisesRegex(RuntimeError,"injected rollback"):
                                finalize()
                        self.assertEqual(store.get_run(rid),run)
                        self.assertEqual(store.get_manual_draft(rid,"head")["draft"],draft)
                        results = race(pg, finalize)
                        self.assertEqual(sum(r["ok"] for r in results),1)
                        self.assertEqual(sum(not r["ok"] for r in results),7)
                        final = store.get_run(rid)
                        self.assertEqual(final["revision"],1)
                        self.assertTrue(final["plans_visible"])
                        self.assertEqual([p["plan_id"] for p in final["proposals"]].count("D"),1)
