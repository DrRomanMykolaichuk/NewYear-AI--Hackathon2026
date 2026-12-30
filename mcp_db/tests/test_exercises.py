"""T38 database-side regression; private synthetic fixture."""
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from psycopg.types.json import Jsonb
from mcp_db.cluster import running_cluster, DATABASE
from mcp_db.database import Store
from mcp_db.validators import validate_initial_plans
from test_mcp_s2 import proposals


class ExerciseTests(unittest.TestCase):
    def test_private_variant(self):
        with tempfile.TemporaryDirectory() as tmp:
            with running_cluster(Path(tmp)/"cluster") as pg:
                store = Store(pg)
                store.initialize()
                scenario = store.get_scenario("week-01")
                eid = uuid4()
                actor = "synthetic-owner"
                with pg.connect(DATABASE) as conn:
                    conn.execute("INSERT INTO exercise_variants VALUES (%s,%s,%s)",
                                 ("private-test","1",Jsonb(scenario)))
                    conn.execute("""INSERT INTO exercise_assignments
                        (exercise_id,actor_ref,variant_id,variant_version,mode,presentation_order)
                        VALUES (%s,%s,%s,%s,%s,%s)""",
                        (eid,actor,"private-test","1","human_first",1))
                self.assertEqual(store.get_exercise_conditions(eid,"other","head")["error"],"not_found")
                self.assertTrue(store.get_exercise_conditions(eid,actor,"head")["ok"])
                args = dict(sid="week-01",rules_version="2.0",proposals=proposals(scenario),
                            actor_role="head",validate=validate_initial_plans,mode="human_first",
                            creation_id=str(uuid4()),actor_ref=actor,exercise_id=eid)
                self.assertEqual(store.create_run(**{**args,"mode":"standard"})["error"],"exercise_locked")
                run = store.create_run(**args)["run"]
                rid = run["run_id"]
                self.assertFalse(run["plans_visible"])
                self.assertEqual(run["proposals"],[])
                self.assertIsNone(store.get_run(rid))
                self.assertIsNone(store.get_run(rid,"other"))
                self.assertEqual(store.get_run(rid,actor),run)
                self.assertEqual(store.create_run(**args)["run"],run)
                self.assertEqual(store.create_run(**{**args,"creation_id":str(uuid4())})["error"],"exercise_locked")
                draft = store.save_manual_draft(rid,"head",0,0,"blank",args["proposals"][0]["assignments"],actor_ref=actor)["draft"]
                candidate = {**args["proposals"][0],"plan_id":"D"}
                fixed = store.finalize_manual_plan(rid,"head",0,draft["draft_revision"],candidate,actor_ref=actor)["run"]
                self.assertTrue(fixed["plans_visible"])
                with pg.connect(DATABASE) as conn:
                    stages = conn.execute("SELECT stage FROM exercise_exposures WHERE exercise_id=%s",(eid,)).fetchall()
                    self.assertEqual({r[0] for r in stages},{"conditions","manual_fixed","plans_visible"})
                    self.assertEqual(len(stages),3)
