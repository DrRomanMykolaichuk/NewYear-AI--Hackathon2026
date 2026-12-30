"""Real isolated PostgreSQL, independent fixtures and concurrent event writes."""

import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from psycopg.types.json import Jsonb

from mcp_db.cluster import DATABASE, running_cluster
from mcp_db.database import Store
from mcp_db.events import EVENT_CODES, apply_event
from mcp_db.validators import calculate_metrics, validate_initial_plans
from test_concurrency import race


def plan(scenario, pid):
    # Tiny hand-written baselines remain valid after all five events.
    work = "G2" if pid == "B" else "E2"
    assignments = [dict(task_id=work, staff_id="P4", window=2)]
    return dict(plan_id=pid, title=pid, reason="Synthetic fixture", notes=[],
                assignments=assignments, metrics=calculate_metrics(scenario, assignments))


class Events(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.pg = cls.enterClassContext(running_cluster(Path(root) / "db"))
        cls.store = Store(cls.pg)
        cls.store.initialize()
        cls.s = cls.store.get_scenario("grant-01")

    def fix(self, rid, scenario):
        d = plan(scenario, "D")
        result = self.store.save_manual_draft(rid, "head", 0, 0, "blank", d["assignments"], actor_ref="owner")
        self.assertTrue(result["ok"], result.get("error"))
        return self.store.finalize_manual_plan(rid, "head", 0, 1, d, actor_ref="owner")["run"]

    def parent(self, exercise_id=None):
        r = self.store.create_run("grant-01", "2.0", [plan(self.s, i) for i in "AB"],
                                  "head", validate_initial_plans, actor_ref="owner",
                                  creation_id=str(uuid4()), exercise_id=exercise_id,
                                  mode="human_first" if exercise_id else "standard")["run"]
        return self.fix(r["run_id"], self.s)

    def params(self, parent, code):
        s, _ = apply_event(self.s, code)
        return dict(run_id=parent["run_id"], expected_revision=1, event_code=code,
                    actor_ref="owner", actor_role="head", creation_id=str(uuid4()),
                    event_version="event-v1", proposals=[plan(s, i) for i in "AB"],
                    validate=validate_initial_plans)

    def test_replays_and_atomicity(self):
        for code in EVENT_CODES:
            with self.subTest(event=code):
                parent = self.parent()
                args = self.params(parent, code)
                rid = parent["run_id"]
                create = self.store.create_event_run
                for bad in (dict(event_version="bad"), dict(expected_revision=2),
                            dict(proposals=[]), dict(actor_role="education")):
                    self.assertFalse(create(**(args | bad))["ok"])
                self.assertFalse(self.store.get_event(rid, "owner", "head")["ok"])
                children = race(*(lambda: create(**args) for _ in range(3)))
                child = children[0]["run"]
                self.assertEqual(children, [children[0]] * 3)
                self.assertEqual(self.store.get_run(rid, "owner"), parent)
                self.assertEqual(child["scenario"], apply_event(self.s, code)[0])
                self.assertEqual(child["revision"], 0)
                self.assertEqual(child["manual"]["status"], "pending")
                self.assertEqual(self.store.get_creation(args["creation_id"], "owner", "head")["run"], child)
                self.assertFalse(create(**(args | dict(creation_id=str(uuid4()))))["ok"])
                self.assertEqual(self.store.get_event(child["run_id"], "owner", "head")["event"]["parent_run_id"], rid)
                ctx = self.store.get_analysis_context(child["run_id"], "owner", "head")["context"]
                self.assertEqual([a["adaptation_gain"] for a in ctx["adaptation"]], [0, 0])

    def test_different_keys(self):
        p = self.parent()
        args = [self.params(p, code) for code in ("absence", "outage")]
        results = race(*(lambda a=a: self.store.create_event_run(**a) for a in args))
        self.assertEqual(sum(r["ok"] for r in results), 1)
        self.assertEqual(sum(self.store.get_creation(a["creation_id"], "owner", "head")["ok"]
                             for a in args), 1)

    def test_private_child(self):
        eid = uuid4()
        with self.pg.connect(DATABASE) as conn:
            conn.execute("INSERT INTO exercise_variants VALUES ('events','1',%s)", (Jsonb(self.s),))
            conn.execute("""INSERT INTO exercise_assignments
                (exercise_id,actor_ref,variant_id,variant_version,mode,presentation_order,planned_event)
                VALUES (%s,'owner','events','1','human_first',1,'absence')""", (eid,))
        p = self.parent(eid)
        self.assertFalse(self.store.create_event_run(**self.params(p, "outage"))["ok"])
        child = self.store.create_event_run(**self.params(p, "absence"))["run"]
        rid = child["run_id"]
        self.assertFalse(child["plans_visible"])
        self.assertEqual(child["proposals"], [])
        self.assertIsNone(self.store.get_run(rid, "other"))
        self.assertFalse(self.store.get_event(rid, "other", "head")["ok"])
        self.assertFalse(self.store.get_analysis_context(rid, "owner", "head")["ok"])
        self.fix(rid, child["scenario"])
        self.assertFalse(self.store.get_analysis_context(rid, "other", "head")["ok"])
        self.assertTrue(self.store.get_analysis_context(rid, "owner", "head")["ok"])
        with self.pg.connect(DATABASE) as conn:
            stages = conn.execute("SELECT stage FROM event_exposures WHERE child_run_id=%s", (rid,)).fetchall()
            self.assertEqual({row[0] for row in stages}, {"conditions", "manual_fixed", "plans_visible"})

    def test_snapshot_excludes_later_plan(self):
        parent = self.parent()
        child = self.store.create_event_run(**self.params(parent, "alert"))["run"]
        with self.pg.connect(DATABASE) as conn:
            # Simulate a later agreement in each run, without changing any earlier assignment.
            for r in (parent, child):
                conn.execute("INSERT INTO plans VALUES (%s,'C',%s)",
                             (r["run_id"], Jsonb(plan(r["scenario"], "C"))))
        ctx = self.store.get_analysis_context(child["run_id"], "owner", "head")["context"]
        self.assertEqual([a["plan_id"] for a in ctx["adaptation"]], ["A", "B"])
        self.assertEqual(ctx["baseline"]["revision"], 1)
