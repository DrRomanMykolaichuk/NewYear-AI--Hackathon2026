"""T16/T18/T20 database-side checks using independent connections."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
from mcp_db.cluster import running_cluster, DATABASE
from mcp_db.database import Store
from mcp_db.validators import validate_initial_plans
from test_mcp_s2 import proposals


def race(*operations):
    gate = Barrier(len(operations))
    def invoke(op):
        gate.wait(timeout=10)
        return op()
    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        futures = [pool.submit(invoke, op) for op in operations]
        return [f.result(timeout=30) for f in futures]


class ConcurrentWrites(unittest.TestCase):
    def test_recommendations_and_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)/"cluster"
            with running_cluster(home) as pg:
                store = Store(pg)
                store.initialize()
                scenario = store.get_scenario("week-01")
                run = store.create_run("week-01","2.0",proposals(scenario),
                                       "head",validate_initial_plans)["run"]
                rid = run["run_id"]
                roles = ("education","research")
                outcomes = race(
                    lambda: store.save_recommendation(rid,0,"A","Teaching",roles[0]),
                    lambda: store.save_recommendation(rid,0,"B","Research",roles[1]))
                self.assertEqual(sum(r["ok"] for r in outcomes),1)
                loser = next(i for i,r in enumerate(outcomes) if not r["ok"])
                self.assertEqual(outcomes[loser]["error"],"stale_revision")
                current = store.get_run(rid)
                self.assertEqual(current["revision"],1)
                self.assertEqual(len(current["recommendations"]),1)
                retry = store.save_recommendation(rid,1,("A","B")[loser],"Confirmed",roles[loser])
                self.assertTrue(retry["ok"])
                self.assertEqual(len(retry["run"]["recommendations"]),2)
                outcomes = race(
                    lambda: store.commit_turn(rid,2,"A","Decision A","head"),
                    lambda: store.commit_turn(rid,2,"B","Decision B","head"))
                self.assertEqual(sum(r["ok"] for r in outcomes),1)
                self.assertEqual(next(r["error"] for r in outcomes if not r["ok"]),"stale_revision")
                approved = store.get_run(rid)
                self.assertEqual((approved["status"],approved["revision"]),("approved",3))
                self.assertEqual(store.save_recommendation(rid,3,"A","Late","education")["error"],"finished")
                self.assertEqual(store.commit_turn(rid,3,"B","Late","head")["error"],"finished")
                with pg.connect(DATABASE) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM decisions WHERE run_id=%s",(rid,)).fetchone()[0],1)
                    self.assertEqual(conn.execute("SELECT count(*) FROM recommendation_history WHERE run_id=%s",(rid,)).fetchone()[0],2)
            with running_cluster(home) as pg:
                store = Store(pg)
                store.initialize()
                self.assertEqual(store.get_run(rid),approved)
