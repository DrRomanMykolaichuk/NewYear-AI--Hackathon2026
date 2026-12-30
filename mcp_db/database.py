"""PostgreSQL persistence for S2; plan validation is injected by the server."""
import json
from pathlib import Path
from uuid import UUID, uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .cluster import DATABASE
from .permissions import allowed
from .scoring import DEFAULT_WEIGHTS, score_plan
from .events import apply_event, EVENT_VERSION, EVENT_CODES
from .exercises import exercise_access, lock_assignment, bind_assignment, record_exposure
from .validators import InvalidPlan, manual_metrics, validate_manual_source, validate_manual_candidate, calculate_metrics, _same_metric

ROOT = Path(__file__).resolve().parent


class Store:
    def __init__(self, pg):
        self.pg = pg

    def initialize(self):
        # Load all three canonical catalogs in one transaction.
        scenarios = [
            json.loads((ROOT / "data" / filename).read_text(encoding="utf-8"))
            for filename in ("week-01.json", "grant-01.json", "course-01.json")
        ]
        with self.pg.connect(DATABASE) as conn:
            conn.execute("SELECT pg_advisory_xact_lock(170201)")
            conn.execute((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
            for scenario in scenarios:
                sid = scenario["id"]
                if conn.execute("SELECT 1 FROM scenarios WHERE id=%s", (sid,)).fetchone():
                    # Refresh display labels only; historical run snapshots stay immutable.
                    for p in scenario["staff"]:
                        conn.execute("UPDATE staff SET name=%s WHERE scenario_id=%s AND id=%s AND name IS DISTINCT FROM %s",
                                     (p["name"], sid, p["id"], p["name"]))
                    continue
                conn.execute("INSERT INTO scenarios VALUES (%s,%s,%s,%s)", (sid, scenario["title"], scenario["event"], scenario["budget"]))
                for w in scenario["windows"]:
                    conn.execute("INSERT INTO windows VALUES (%s,%s)", (sid,w))
                for pos, p in enumerate(scenario["staff"]):
                    conn.execute("INSERT INTO staff VALUES (%s,%s,%s,%s)", (sid,p["id"],p["name"],pos))
                    for w,h in p["capacity"].items():
                        conn.execute('INSERT INTO capacity (scenario_id, staff_id, "window", hours) VALUES (%s,%s,%s,%s)', (sid,p["id"],int(w),h))
                for pos,t in enumerate(scenario["tasks"]):
                    conn.execute("INSERT INTO tasks VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", (sid,t["id"],t["title"],t["area"],t["hours"],t["cost"],t["due"],t["priority"],pos))
                    for order,pid in enumerate(t["eligible"]):
                        conn.execute("INSERT INTO eligibility VALUES (%s,%s,%s,%s)", (sid,t["id"],pid,order))

    def list_scenarios(self):
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            return cur.execute("SELECT id,title,event FROM scenarios ORDER BY id").fetchall()

    @staticmethod
    def _scenario(cur, sid):
        s = cur.execute("SELECT id,title,event,budget FROM scenarios WHERE id=%s", (sid,)).fetchone()
        if s is None:
            return None
        s["windows"] = [r["number"] for r in cur.execute("SELECT number FROM windows WHERE scenario_id=%s ORDER BY number", (sid,)).fetchall()]
        s["staff"] = cur.execute("SELECT id,name FROM staff WHERE scenario_id=%s ORDER BY position", (sid,)).fetchall()
        for p in s["staff"]:
            p["capacity"] = {str(r["window"]):r["hours"] for r in cur.execute('SELECT "window",hours FROM capacity WHERE scenario_id=%s AND staff_id=%s ORDER BY "window"', (sid,p["id"])).fetchall()}
        s["tasks"] = cur.execute("SELECT id,title,area,hours,cost,due,priority FROM tasks WHERE scenario_id=%s ORDER BY position", (sid,)).fetchall()
        for t in s["tasks"]:
            t["eligible"] = [r["staff_id"] for r in cur.execute("SELECT staff_id FROM eligibility WHERE scenario_id=%s AND task_id=%s ORDER BY candidate_order", (sid,t["id"])).fetchall()]
        return s

    def get_scenario(self, sid):
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            return self._scenario(cur, sid)

    def create_run(self, sid, rules_version, proposals, actor_role, validate, mode="standard", creation_id=None, actor_ref=None, exercise_id=None, weights=None):
        if not allowed("create_run", actor_role):
            return {"ok":False,"error":"forbidden"}
        if mode not in ("standard", "human_first"):
            return {"ok":False,"error":"invalid_input"}
        if exercise_id is not None:
            try:
                exercise_id = UUID(str(exercise_id))
            except (ValueError, TypeError):
                return {"ok": False, "error": "invalid_input"}
            if creation_id is None:
                return {"ok": False, "error": "invalid_input"}
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            # READ COMMITTED is required for a fresh snapshot after waiting on the key lock.
            profile = dict(DEFAULT_WEIGHTS) if weights is None else weights
            if exercise_id is not None:
                assigned = cur.execute(
                    "SELECT scoring_weights FROM exercise_assignments WHERE exercise_id=%s AND actor_ref=%s FOR UPDATE",
                    (exercise_id,actor_ref)).fetchone()
                if assigned is None:
                    return {"ok": False, "error": "not_found"}
                profile = assigned["scoring_weights"] if assigned["scoring_weights"] is not None else dict(DEFAULT_WEIGHTS)
                if weights is not None and weights != profile:
                    return {"ok": False, "error": "invalid_weights"}
            from math import isfinite
            if (not isinstance(profile, dict) or profile.keys() != DEFAULT_WEIGHTS.keys()
                    or any(type(v) not in (int,float) or v < 0 or
                           (type(v) is float and not isfinite(v)) for v in profile.values())
                    or not any(profile.values())):
                return {"ok": False, "error": "invalid_weights"}
            if weights is not None and (not isinstance(weights, dict) or
                    any(type(v) not in (int,float) for v in weights.values())):
                return {"ok": False, "error": "invalid_weights"}
            if creation_id is not None:
                try:
                    key = UUID(str(creation_id))
                except (ValueError, TypeError):
                    return {"ok": False, "error": "invalid_input"}
                if not isinstance(actor_ref, str) or not actor_ref.strip():
                    return {"ok": False, "error": "invalid_input"}
                parameters = {"operation": "create", "scenario_id": sid, "mode": mode, "weights": profile}
                if exercise_id is not None:
                    parameters["exercise_id"] = str(exercise_id)
                cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                            (json.dumps([actor_ref, str(key)]),))
                previous = cur.execute(
                    "SELECT parameters,run_id FROM run_creations WHERE actor_ref=%s AND creation_id=%s",
                    (actor_ref,key)).fetchone()
                if previous is not None:
                    stored_parameters = dict(previous["parameters"])
                    stored_parameters.setdefault("weights", dict(DEFAULT_WEIGHTS))
                    if stored_parameters != parameters:
                        return {"ok": False, "error": "creation_conflict"}
                    if not exercise_access(cur, previous["run_id"], actor_ref):
                        return {"ok": False, "error": "not_found"}
                    return {"ok": True, "run": self._run(cur,previous["run_id"])}
            else:
                cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            if exercise_id is None:
                scenario = self._scenario(cur, sid)
            else:
                assignment = cur.execute(
                    "SELECT variant_id,variant_version FROM exercise_assignments WHERE exercise_id=%s AND actor_ref=%s",
                    (exercise_id,actor_ref)).fetchone()
                if assignment is None:
                    return {"ok": False, "error": "not_found"}
                _, error = lock_assignment(cur, exercise_id, actor_ref, assignment["variant_id"],
                                           assignment["variant_version"], mode)
                if error:
                    return {"ok": False, "error": error}
                variant = cur.execute(
                    "SELECT scenario_snapshot FROM exercise_variants WHERE variant_id=%s AND variant_version=%s",
                    (assignment["variant_id"],assignment["variant_version"])).fetchone()
                scenario = variant["scenario_snapshot"] if variant else None
                if scenario is not None and scenario["id"] != sid:
                    return {"ok": False, "error": "not_found"}
            if scenario is None:
                return {"ok":False,"error":"not_found"}
            error = validate(scenario, rules_version, proposals)
            if error:
                return {"ok":False,"error":error}
            try:
                for plan in proposals:
                    score_plan(scenario, plan["assignments"], profile)
            except InvalidPlan as exc:
                return {"ok": False, "error": str(exc)}
            rid = uuid4()
            negotiation = {"base_plan_id":None,"status":"explain_only" if sid=="week-01" else "ready","summary":"","accepted_count":0}
            cur.execute("INSERT INTO runs (run_id,scenario_snapshot,rules_version,mode) VALUES (%s,%s,%s,%s)", (rid,Jsonb(scenario),rules_version,mode))
            cur.execute("INSERT INTO run_weights (run_id,formula_version,weights) VALUES (%s,'score-v1',%s)",
                        (rid,Jsonb(profile)))
            for plan in proposals:
                cur.execute("INSERT INTO plans VALUES (%s,%s,%s)", (rid,plan["plan_id"],Jsonb(plan)))
            cur.execute("INSERT INTO dialogue (run_id,negotiation) VALUES (%s,%s)", (rid,Jsonb(negotiation)))
            cur.execute("INSERT INTO manual_drafts (run_id) VALUES (%s)", (rid,))
            if exercise_id is not None:
                bind_assignment(cur, exercise_id, actor_ref, rid)
                record_exposure(cur, exercise_id, actor_ref, "conditions")
                if mode == "standard":
                    record_exposure(cur, exercise_id, actor_ref, "plans_visible")
            if creation_id is not None:
                cur.execute("INSERT INTO run_creations (actor_ref,creation_id,parameters,run_id) VALUES (%s,%s,%s,%s)",
                            (actor_ref,key,Jsonb(parameters),rid))
            return {"ok":True,"run":self._run(cur,rid)}

    @staticmethod
    def _run(cur,rid):
        row = cur.execute("SELECT run_id,revision,status,rules_version,mode,scenario_snapshot AS scenario FROM runs WHERE run_id=%s", (rid,)).fetchone()
        if row is None:
            return None
        row["run_id"] = str(row["run_id"])
        manual = cur.execute("SELECT fixed,source FROM manual_drafts WHERE run_id=%s", (rid,)).fetchone()
        fixed = manual["fixed"]
        row["manual"] = {"status": "fixed" if fixed else "pending", "source": manual["source"] if fixed else None}
        row["plans_visible"] = row["mode"] == "standard" or fixed
        row["proposals"] = []
        if row["plans_visible"]:
            row["proposals"] = [r["payload"] for r in cur.execute("SELECT payload FROM plans WHERE run_id=%s ORDER BY CASE plan_id WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'D' THEN 3 ELSE 4 END", (rid,)).fetchall()]
        row["negotiation"] = cur.execute("SELECT negotiation FROM dialogue WHERE run_id=%s", (rid,)).fetchone()["negotiation"]
        if not row["plans_visible"]:
            row["negotiation"] = {"base_plan_id": None, "status": "explain_only" if row["scenario"]["id"] == "week-01" else "ready", "summary": "", "accepted_count": 0}
        row["recommendations"] = []
        if row["plans_visible"]:
            from datetime import timezone
            row["recommendations"] = cur.execute("SELECT role,plan_id,reason,updated_at FROM recommendations WHERE run_id=%s ORDER BY role", (rid,)).fetchall()
            for item in row["recommendations"]:
                item["updated_at"] = item["updated_at"].astimezone(timezone.utc).isoformat()
        row["result"] = None
        if row["plans_visible"]:
            result = cur.execute("SELECT plan_id,reason,approved_by,approved_at,metrics FROM decisions WHERE run_id=%s", (rid,)).fetchone()
            if result is not None:
                result["approved_at"] = result["approved_at"].astimezone(timezone.utc).isoformat()
                row["result"] = result
        return row

    def get_run(self, run_id, actor_ref=None):
        try:
            rid = UUID(str(run_id))
        except (ValueError, TypeError):
            return None
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            if not exercise_access(cur, rid, actor_ref):
                return None
            return self._run(cur,rid)


    @staticmethod
    def _manual_state(cur, run_id, actor_role, lock=False, actor_ref=None):
        if not allowed("manual", actor_role):
            return None, "forbidden"
        try:
            rid = UUID(str(run_id))
        except (ValueError, TypeError):
            return None, "not_found"
        query = """SELECT r.run_id, r.revision, r.status, r.mode,
                          r.scenario_snapshot, d.draft_revision, d.source,
                          d.assignments, d.fixed
                   FROM runs r JOIN manual_drafts d USING (run_id)
                   WHERE r.run_id=%s"""
        if lock:
            query += " FOR UPDATE OF r, d"
        state = cur.execute(query, (rid,)).fetchone()
        if state is None or not exercise_access(cur, rid, actor_ref):
            return None, "not_found"
        if state["status"] != "open":
            return None, "finished"
        if state["fixed"]:
            return None, "manual_fixed"
        return state, None

    @staticmethod
    def _draft(state):
        return {
            "run_id": str(state["run_id"]),
            "revision": state["revision"],
            "draft_revision": state["draft_revision"],
            "source": state["source"],
            "assignments": state["assignments"],
            "metrics": manual_metrics(state["scenario_snapshot"], state["assignments"]),
        }

    @staticmethod
    def _check_versions(state, expected_revision, expected_draft_revision):
        if any(type(v) is not int or v < 0 for v in (expected_revision, expected_draft_revision)):
            return "invalid_input"
        if state["revision"] != expected_revision:
            return "stale_revision"
        if state["draft_revision"] != expected_draft_revision:
            return "stale_draft"
        return None

    def get_manual_draft(self, run_id, actor_role, actor_ref=None):
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            state, error = self._manual_state(cur, run_id, actor_role, actor_ref=actor_ref)
            if error:
                return {"ok": False, "error": error}
            return {"ok": True, "draft": self._draft(state)}

    def save_manual_draft(self, run_id, actor_role, expected_revision,
                          expected_draft_revision, source, assignments, actor_ref=None):
        if not allowed("manual", actor_role):
            return {"ok": False, "error": "forbidden"}
        if (type(expected_revision) is not int or expected_revision < 0
                or type(expected_draft_revision) is not int or expected_draft_revision < 0
                or source not in ("blank", "A", "B")
                or not isinstance(assignments, list)):
            return {"ok": False, "error": "invalid_input"}
        for item in assignments:
            if (not isinstance(item, dict) or set(item) != {"task_id", "staff_id", "window"}
                    or not isinstance(item["task_id"], str) or not isinstance(item["staff_id"], str)
                    or type(item["window"]) is not int or item["window"] < 0):
                return {"ok": False, "error": "invalid_input"}
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            state, error = self._manual_state(cur, run_id, actor_role, lock=True, actor_ref=actor_ref)
            if not error:
                error = self._check_versions(state, expected_revision, expected_draft_revision)
            if not error:
                error = validate_manual_source(state["mode"], source)
            if error:
                return {"ok": False, "error": error}
            try:
                manual_metrics(state["scenario_snapshot"], assignments)
            except InvalidPlan as exc:
                return {"ok": False, "error": str(exc)}
            cur.execute("""UPDATE manual_drafts SET source=%s, assignments=%s,
                           draft_revision=draft_revision+1 WHERE run_id=%s""",
                        (source, Jsonb(assignments), state["run_id"]))
            state.update(source=source, assignments=assignments,
                         draft_revision=state["draft_revision"]+1)
            return {"ok": True, "draft": self._draft(state)}


    def finalize_manual_plan(self, run_id, actor_role, expected_revision,
                             expected_draft_revision, candidate, actor_ref=None):
        """Publish D and reveal A/B in the same transaction."""
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            state, error = self._manual_state(cur, run_id, actor_role, lock=True, actor_ref=actor_ref)
            if not error:
                error = self._check_versions(state, expected_revision, expected_draft_revision)
            if not error:
                error = validate_manual_source(state["mode"], state["source"])
            if not error:
                error = validate_manual_candidate(
                    state["scenario_snapshot"], state["assignments"], candidate
                )
            if error:
                return {"ok": False, "error": error}
            rid = state["run_id"]
            # Use the saved assignments and independently computed metrics.
            plan = dict(candidate)
            plan["assignments"] = state["assignments"]
            plan["metrics"] = manual_metrics(state["scenario_snapshot"], state["assignments"])
            cur.execute("INSERT INTO plans (run_id, plan_id, payload) VALUES (%s, %s, %s)",
                        (rid, "D", Jsonb(plan)))
            cur.execute("UPDATE manual_drafts SET fixed=true WHERE run_id=%s", (rid,))
            assignment = cur.execute("SELECT exercise_id FROM exercise_assignments WHERE run_id=%s", (rid,)).fetchone()
            if assignment is not None:
                record_exposure(cur, assignment["exercise_id"], actor_ref, "manual_fixed")
                record_exposure(cur, assignment["exercise_id"], actor_ref, "plans_visible")
            else:
                cur.execute("""INSERT INTO event_exposures (child_run_id,stage)
                    SELECT e.child_run_id,s.stage FROM run_events e
                    JOIN exercise_assignments a ON a.run_id=e.parent_run_id
                    CROSS JOIN (VALUES ('manual_fixed'),('plans_visible')) AS s(stage)
                    WHERE e.child_run_id=%s AND a.actor_ref=%s ON CONFLICT DO NOTHING""",
                            (rid, actor_ref))
            cur.execute("UPDATE runs SET revision=revision+1 WHERE run_id=%s", (rid,))
            return {"ok": True, "run": self._run(cur, rid)}


    @staticmethod
    def _dialogue_access(cur, run_id, actor_role, lock=False, actor_ref=None):
        if not allowed("dialogue", actor_role):
            return None, "forbidden"
        try:
            rid = UUID(str(run_id))
        except (ValueError, TypeError):
            return None, "not_found"
        query = """SELECT r.run_id, r.revision, r.status, r.mode,
                          r.scenario_snapshot, m.fixed,
                          d.negotiation, d.working_plan, d.pending
                   FROM runs r JOIN manual_drafts m USING (run_id)
                   JOIN dialogue d USING (run_id)
                   WHERE r.run_id=%s"""
        if lock:
            query += " FOR UPDATE OF r, d"
        state = cur.execute(query, (rid,)).fetchone()
        if state is None or not exercise_access(cur, rid, actor_ref):
            return None, "not_found"
        if state["mode"] == "human_first" and not state["fixed"]:
            return None, "manual_required"
        return state, None

    @staticmethod
    def _dialogue_view(cur, state):
        messages = cur.execute(
            """SELECT seq, turn_id, author, recipient, text, created_at,
                      kind, offer_id, source FROM messages WHERE run_id=%s ORDER BY seq""",
            (state["run_id"],),
        ).fetchall()
        from datetime import timezone
        for message in messages:
            message["created_at"] = message["created_at"].astimezone(timezone.utc).isoformat()
        return {
            "run_id": str(state["run_id"]),
            "revision": state["revision"],
            "negotiation": state["negotiation"],
            "messages": messages,
            "working_plan": state["working_plan"],
            "pending": state["pending"],
        }

    def get_dialogue(self, run_id, actor_role, actor_ref=None):
        """Read a consistent private dialogue snapshot without changing revision."""
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            state, error = self._dialogue_access(cur, run_id, actor_role, actor_ref=actor_ref)
            if error:
                return {"ok": False, "error": error}
            return {"ok": True, "dialogue": self._dialogue_view(cur, state)}


    def append_turn(self, run_id, expected_revision, actor_role, turn_id,
                    input, replies, dialogue_state, candidate, actor_ref=None):
        """Persist a validated turn and publish C only on verified closure."""
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            state, error = self._dialogue_access(cur, run_id, actor_role, lock=True, actor_ref=actor_ref)
            if error:
                return {"ok": False, "error": error}
            rid = state["run_id"]
            if not isinstance(turn_id, str) or not turn_id.strip():
                return {"ok": False, "error": "invalid_input"}
            if not isinstance(input, dict) or set(input) != {"recipient", "text"}:
                return {"ok": False, "error": "invalid_input"}
            if input["recipient"] not in ("all", "P1", "P2", "P3", "P4", "P5"):
                return {"ok": False, "error": "invalid_input"}
            if not isinstance(input["text"], str) or not 1 <= len(input["text"].strip()) <= 1000:
                return {"ok": False, "error": "invalid_input"}
            previous = cur.execute("SELECT input FROM turns WHERE run_id=%s AND turn_id=%s",
                                   (rid, turn_id)).fetchone()
            if previous is not None:
                if previous["input"] != input:
                    return {"ok": False, "error": "duplicate_turn"}
                return {"ok": True, "dialogue": self._dialogue_view(cur, state)}
            if state["status"] != "open" or state["negotiation"]["status"] in ("agreed", "no_agreement"):
                return {"ok": False, "error": "finished"}
            if type(expected_revision) is not int or expected_revision < 0:
                return {"ok": False, "error": "invalid_input"}
            if expected_revision != state["revision"]:
                return {"ok": False, "error": "stale_revision"}
            if not isinstance(replies, list) or not replies:
                return {"ok": False, "error": "invalid_input"}
            seq = cur.execute("SELECT coalesce(max(seq),0) AS last FROM messages WHERE run_id=%s",
                              (rid,)).fetchone()["last"]
            events = [{"author": "head", "recipient": input["recipient"],
                       "text": input["text"], "kind": "question", "offer_id": None}]
            for reply in replies:
                if not isinstance(reply, dict) or set(reply) not in ({"author","recipient","text","kind","offer_id"}, {"author","recipient","text","kind","offer_id","source"}):
                    return {"ok": False, "error": "invalid_input"}
                if reply["author"] not in ("P1","P2","P3","P4","P5","coordinator"):
                    return {"ok": False, "error": "invalid_input"}
                if reply["recipient"] not in ("all","head","P1","P2","P3","P4","P5"):
                    return {"ok": False, "error": "invalid_input"}
                if reply["kind"] not in ("answer","clarify","reject","proposal","counter","accept","agreement","close") or (reply["offer_id"] is not None and not isinstance(reply["offer_id"], str)):
                    return {"ok": False, "error": "invalid_agreement"}
                if not isinstance(reply["text"], str) or not reply["text"].strip():
                    return {"ok": False, "error": "invalid_input"}
                if "source" in reply and reply["source"] not in ("rules","local_model","fallback"):
                    return {"ok": False, "error": "invalid_input"}
                events.append(reply)
            from .negotiation import validate_transition
            history = self._dialogue_view(cur, state)["messages"]
            base_plans = {r["plan_id"]: r["payload"] for r in cur.execute(
                "SELECT plan_id,payload FROM plans WHERE run_id=%s AND plan_id IN ('A','B')",
                (rid,)).fetchall()}
            error = validate_transition(state, dialogue_state, candidate, base_plans, history, events, seq)
            if error:
                return {"ok": False, "error": error}
            if candidate is not None:
                cur.execute("INSERT INTO plans (run_id,plan_id,payload) VALUES (%s,'C',%s)",
                            (rid,Jsonb(candidate)))
            cur.execute("UPDATE dialogue SET negotiation=%s,working_plan=%s,pending=%s WHERE run_id=%s",
                        (Jsonb(dialogue_state["negotiation"]),
                         Jsonb(dialogue_state["working_plan"]) if dialogue_state["working_plan"] is not None else None,
                         Jsonb(dialogue_state["pending"]) if dialogue_state["pending"] is not None else None,rid))
            state.update({k:dialogue_state[k] for k in ("negotiation","working_plan","pending")})
            revision = state["revision"] + 1
            cur.execute("""INSERT INTO turns (run_id,turn_id,revision,input,dialogue_state,candidate)
                           VALUES (%s,%s,%s,%s,%s,%s)""",
                        (rid,turn_id,revision,Jsonb(input),Jsonb(dialogue_state),Jsonb(candidate) if candidate is not None else None))
            for offset, event in enumerate(events, 1):
                cur.execute("""INSERT INTO messages
                    (run_id,seq,turn_id,author,recipient,text,created_at,kind,offer_id,source)
                    VALUES (%s,%s,%s,%s,%s,%s,now(),%s,%s,%s)""",
                    (rid,seq+offset,turn_id,event["author"],event["recipient"],
                     event["text"],event["kind"],event["offer_id"],event.get("source")))
            cur.execute("UPDATE runs SET revision=%s WHERE run_id=%s", (revision,rid))
            state["revision"] = revision
            return {"ok": True, "dialogue": self._dialogue_view(cur,state)}


    def save_recommendation(self, run_id, expected_revision, plan_id, reason, actor_role, actor_ref=None):
        """Replace only the trusted caller's own recommendation and retain history."""
        if not allowed("recommendation", actor_role):
            return {"ok": False, "error": "forbidden"}
        try:
            rid = UUID(str(run_id))
        except (ValueError, TypeError):
            return {"ok": False, "error": "not_found"}
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            state = cur.execute("SELECT revision,status,mode FROM runs WHERE run_id=%s FOR UPDATE",
                                (rid,)).fetchone()
            if state is None or not exercise_access(cur, rid, actor_ref):
                return {"ok": False, "error": "not_found"}
            fixed = cur.execute("SELECT fixed FROM manual_drafts WHERE run_id=%s", (rid,)).fetchone()["fixed"]
            if state["mode"] == "human_first" and not fixed:
                return {"ok": False, "error": "manual_required"}
            if state["status"] != "open":
                return {"ok": False, "error": "finished"}
            if type(expected_revision) is not int or expected_revision < 0:
                return {"ok": False, "error": "invalid_input"}
            if expected_revision != state["revision"]:
                return {"ok": False, "error": "stale_revision"}
            if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 300:
                return {"ok": False, "error": "invalid_input"}
            if plan_id not in ("A", "B", "C", "D") or not cur.execute(
                "SELECT 1 FROM plans WHERE run_id=%s AND plan_id=%s", (rid, plan_id)
            ).fetchone():
                return {"ok": False, "error": "unknown_plan"}
            reason = reason.strip()
            revision = state["revision"] + 1
            cur.execute("""INSERT INTO recommendations (run_id,role,plan_id,reason)
                           VALUES (%s,%s,%s,%s)
                           ON CONFLICT (run_id,role) DO UPDATE
                           SET plan_id=EXCLUDED.plan_id,reason=EXCLUDED.reason,updated_at=now()""",
                        (rid,actor_role,plan_id,reason))
            cur.execute("""INSERT INTO recommendation_history (run_id,revision,role,plan_id,reason)
                           VALUES (%s,%s,%s,%s,%s)""",
                        (rid,revision,actor_role,plan_id,reason))
            cur.execute("UPDATE runs SET revision=%s WHERE run_id=%s", (revision,rid))
            return {"ok": True, "run": self._run(cur,rid)}


    def commit_turn(self, run_id, expected_revision, plan_id, reason, actor_role, actor_ref=None):
        """Approve one published plan, with independent validation and atomic audit."""
        if not allowed("decision", actor_role):
            return {"ok": False, "error": "forbidden"}
        try:
            rid = UUID(str(run_id))
        except (ValueError, TypeError):
            return {"ok": False, "error": "not_found"}
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            state = cur.execute("SELECT revision,status,mode,scenario_snapshot FROM runs WHERE run_id=%s FOR UPDATE", (rid,)).fetchone()
            if state is None or not exercise_access(cur, rid, actor_ref):
                return {"ok": False, "error": "not_found"}
            fixed = cur.execute("SELECT fixed FROM manual_drafts WHERE run_id=%s", (rid,)).fetchone()["fixed"]
            if state["mode"] == "human_first" and not fixed:
                return {"ok": False, "error": "manual_required"}
            if type(expected_revision) is not int or expected_revision < 0:
                return {"ok": False, "error": "invalid_input"}
            if expected_revision != state["revision"]:
                return {"ok": False, "error": "stale_revision"}
            if state["status"] != "open":
                return {"ok": False, "error": "finished"}
            negotiation = cur.execute("SELECT negotiation FROM dialogue WHERE run_id=%s", (rid,)).fetchone()["negotiation"]
            if negotiation["status"] not in ("ready", "explain_only", "agreed", "no_agreement"):
                return {"ok": False, "error": "chat_open"}
            if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 300:
                return {"ok": False, "error": "invalid_input"}
            if plan_id not in ("A", "B", "C", "D"):
                return {"ok": False, "error": "unknown_plan"}
            saved = cur.execute("SELECT payload FROM plans WHERE run_id=%s AND plan_id=%s", (rid, plan_id)).fetchone()
            if saved is None:
                return {"ok": False, "error": "unknown_plan"}
            plan = saved["payload"]
            try:
                metrics = calculate_metrics(state["scenario_snapshot"], plan["assignments"])
            except InvalidPlan as exc:
                return {"ok": False, "error": str(exc)}
            if not _same_metric(metrics, plan["metrics"]):
                return {"ok": False, "error": "metrics_mismatch"}
            revision = state["revision"] + 1
            cur.execute("""INSERT INTO decisions (run_id,revision,plan_id,reason,approved_by,metrics)
                           VALUES (%s,%s,%s,%s,%s,%s)""",
                        (rid,revision,plan_id,reason.strip(),actor_role,Jsonb(metrics)))
            cur.execute("UPDATE runs SET revision=%s,status='approved' WHERE run_id=%s", (revision,rid))
            return {"ok": True, "run": self._run(cur,rid)}


    def get_creation(self, creation_id, actor_ref, actor_role):
        """Recover a creation only within the trusted author's key namespace."""
        if not allowed("create_run", actor_role):
            return {"ok": False, "error": "forbidden"}
        if not isinstance(actor_ref, str) or not actor_ref.strip():
            return {"ok": False, "error": "invalid_input"}
        try:
            key = UUID(str(creation_id))
        except (ValueError, TypeError):
            return {"ok": False, "error": "invalid_input"}
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            row = cur.execute("SELECT run_id FROM run_creations WHERE actor_ref=%s AND creation_id=%s",
                              (actor_ref,key)).fetchone()
            if row is None or not exercise_access(cur, row["run_id"], actor_ref):
                return {"ok": False, "error": "not_found"}
            return {"ok": True, "run": self._run(cur,row["run_id"])}


    def get_exercise_conditions(self, exercise_id, actor_ref, actor_role):
        if not allowed("create_run", actor_role):
            return {"ok": False, "error": "forbidden"}
        if not isinstance(actor_ref, str) or not actor_ref.strip():
            return {"ok": False, "error": "invalid_input"}
        try:
            eid = UUID(str(exercise_id))
        except (ValueError, TypeError):
            return {"ok": False, "error": "invalid_input"}
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute("""SELECT a.mode,v.scenario_snapshot FROM exercise_assignments a
                JOIN exercise_variants v USING (variant_id,variant_version)
                WHERE a.exercise_id=%s AND a.actor_ref=%s FOR UPDATE OF a""",
                (eid,actor_ref)).fetchone()
            if row is None:
                return {"ok": False, "error": "not_found"}
            record_exposure(cur,eid,actor_ref,"conditions")
            return {"ok": True, "scenario": row["scenario_snapshot"], "mode": row["mode"]}


    def get_analysis_context(self, run_id, actor_ref, actor_role):
        """Return a consistent public scoring snapshot, never private dialogue."""
        if actor_role not in ("head", "education", "research"):
            return {"ok": False, "error": "forbidden"}
        if not isinstance(actor_ref, str) or not actor_ref.strip():
            return {"ok": False, "error": "forbidden"}
        try:
            rid = UUID(str(run_id))
        except (ValueError, TypeError):
            return {"ok": False, "error": "not_found"}
        with self.pg.connect(DATABASE, "reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            if not exercise_access(cur, rid, actor_ref):
                return {"ok": False, "error": "not_found"}
            run = self._run(cur, rid)
            if run is None:
                return {"ok": False, "error": "not_found"}
            if not run["plans_visible"]:
                return {"ok": False, "error": "manual_required"}
            profile = cur.execute(
                "SELECT formula_version,weights FROM run_weights WHERE run_id=%s",
                (rid,)).fetchone()
            weights = profile["weights"] if profile else dict(DEFAULT_WEIGHTS)
            plans = []
            for plan in run["proposals"]:
                try:
                    metrics = calculate_metrics(run["scenario"], plan["assignments"])
                    if not _same_metric(metrics, plan["metrics"]):
                        return {"ok": False, "error": "metrics_mismatch"}
                    score_plan(run["scenario"], plan["assignments"], weights)
                except InvalidPlan as exc:
                    return {"ok": False, "error": str(exc)}
                plans.append({"plan_id": plan["plan_id"],
                              "assignments": plan["assignments"], "metrics": metrics})
            event = cur.execute("""SELECT parent_run_id,child_run_id,event_code,event_version,changes
                FROM run_events WHERE parent_run_id=%s OR child_run_id=%s""",(rid,rid)).fetchone()
            baseline = None
            adaptation = []
            if event is not None:
                if not all(exercise_access(cur,event[k],actor_ref) for k in ("parent_run_id","child_run_id")):
                    return {"ok":False,"error":"not_found"}
                if event["child_run_id"] == rid:
                    baseline = cur.execute(
                        "SELECT baseline FROM run_events WHERE child_run_id=%s", (rid,)
                    ).fetchone()["baseline"]
                    if baseline is not None:
                        from .adaptation import compare_adaptation
                        original = {p["plan_id"]:p for p in baseline["plans"]}
                        for plan in plans:
                            pid = plan["plan_id"]
                            if pid in original:
                                try:
                                    result = compare_adaptation(baseline["scenario"],run["scenario"],
                                        original[pid]["assignments"],plan["assignments"],weights)
                                except InvalidPlan as exc:
                                    return {"ok":False,"error":str(exc)}
                                adaptation.append({"plan_id":pid,**result})
                for k in ("parent_run_id","child_run_id"):
                    event[k] = str(event[k])
            return {"ok": True, "context": {
                "run_id": run["run_id"], "revision": run["revision"],
                "scenario": run["scenario"], "status": run["status"],
                "formula_version": profile["formula_version"] if profile else "score-v1",
                "weights": weights, "retrospective": profile is None,
                "plans": plans, "event": event, "adaptation": adaptation, "baseline": baseline,
                "approved_plan_id": run["result"]["plan_id"] if run["result"] else None,
            }}


    def _event_parent(self, cur, rid, expected_revision, event_code, actor_ref, lock=False):
        """Shared preconditions for preview and transactional creation."""
        if event_code not in EVENT_CODES:
            return None, "invalid_event"
        if type(expected_revision) is not int or expected_revision < 0:
            return None, "invalid_input"
        state = cur.execute(
            "SELECT run_id,revision,status,mode,scenario_snapshot FROM runs WHERE run_id=%s"
            + (" FOR UPDATE" if lock else ""), (rid,)).fetchone()
        if state is None or not exercise_access(cur, rid, actor_ref):
            return None, "not_found"
        if state["revision"] != expected_revision:
            return None, "stale_revision"
        if cur.execute("SELECT 1 FROM run_events WHERE parent_run_id=%s OR child_run_id=%s",
                       (rid,rid)).fetchone():
            return None, "event_exists"
        manual = cur.execute("SELECT fixed FROM manual_drafts WHERE run_id=%s",(rid,)).fetchone()
        if not manual or not manual["fixed"]:
            return None, "manual_required"
        dialogue = cur.execute("SELECT negotiation,pending FROM dialogue WHERE run_id=%s",(rid,)).fetchone()
        if dialogue["pending"] is not None or dialogue["negotiation"]["status"] not in (
                "ready","explain_only","agreed","no_agreement"):
            return None, "chat_open"
        assignment = cur.execute("SELECT planned_event FROM exercise_assignments WHERE run_id=%s",
                                 (rid,)).fetchone()
        if assignment is not None and assignment["planned_event"] != event_code:
            return None, "invalid_event"
        return state, None

    def preview_event(self, run_id, expected_revision, event_code, actor_ref, actor_role):
        """Read-only preview of a server-owned event from the saved snapshot."""
        if actor_role != "head" or not isinstance(actor_ref,str) or not actor_ref.strip():
            return {"ok":False,"error":"forbidden"}
        try:
            rid = UUID(str(run_id))
        except (ValueError,TypeError):
            return {"ok":False,"error":"not_found"}
        with self.pg.connect(DATABASE,"reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            state,error = self._event_parent(cur,rid,expected_revision,event_code,actor_ref)
            if error:
                return {"ok":False,"error":error}
            try:
                scenario,changes = apply_event(state["scenario_snapshot"],event_code)
            except InvalidPlan as exc:
                return {"ok":False,"error":str(exc)}
            return {"ok":True,"scenario":scenario,"event_version":EVENT_VERSION,"changes":changes}


    def create_event_run(self, run_id, expected_revision, event_code, actor_ref,
                         actor_role, creation_id, event_version, proposals, validate):
        """Create the child, link and recovery key in one transaction."""
        if actor_role != "head" or not isinstance(actor_ref,str) or not actor_ref.strip():
            return {"ok":False,"error":"forbidden"}
        try:
            rid, key = UUID(str(run_id)), UUID(str(creation_id))
        except (ValueError,TypeError):
            return {"ok":False,"error":"invalid_input"}
        if event_version != EVENT_VERSION or event_code not in EVENT_CODES:
            return {"ok":False,"error":"invalid_event"}
        if type(expected_revision) is not int or expected_revision < 0:
            return {"ok":False,"error":"invalid_input"}
        parameters = {"operation":"event","parent_run_id":str(rid),
                      "event_code":event_code,"event_version":event_version,"expected_revision":expected_revision}
        with self.pg.connect(DATABASE) as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                        (json.dumps([actor_ref,str(key)]),))
            previous = cur.execute("SELECT parameters,run_id FROM run_creations WHERE actor_ref=%s AND creation_id=%s",
                                   (actor_ref,key)).fetchone()
            if previous is not None:
                if previous["parameters"] != parameters:
                    return {"ok":False,"error":"creation_conflict"}
                if not exercise_access(cur,rid,actor_ref) or not exercise_access(cur,previous["run_id"],actor_ref):
                    return {"ok":False,"error":"not_found"}
                return {"ok":True,"run":self._run(cur,previous["run_id"])}
            state,error = self._event_parent(cur,rid,expected_revision,event_code,actor_ref,lock=True)
            if error:
                return {"ok":False,"error":error}
            try:
                scenario,changes = apply_event(state["scenario_snapshot"],event_code)
            except InvalidPlan as exc:
                return {"ok":False,"error":str(exc)}
            rules = cur.execute("SELECT rules_version FROM runs WHERE run_id=%s",(rid,)).fetchone()["rules_version"]
            error = validate(scenario,rules,proposals)
            if error:
                return {"ok":False,"error":error}
            profile = cur.execute("SELECT weights,formula_version FROM run_weights WHERE run_id=%s",(rid,)).fetchone()
            weights = profile["weights"] if profile else dict(DEFAULT_WEIGHTS)
            try:
                for plan in proposals:
                    score_plan(scenario,plan["assignments"],weights)
            except InvalidPlan as exc:
                return {"ok":False,"error":str(exc)}
            child = uuid4()
            cur.execute("INSERT INTO runs (run_id,scenario_snapshot,rules_version,mode) VALUES (%s,%s,%s,%s)",
                        (child,Jsonb(scenario),rules,state["mode"]))
            if profile is not None:
                cur.execute("INSERT INTO run_weights (run_id,formula_version,weights) VALUES (%s,%s,%s)",
                            (child,profile["formula_version"],Jsonb(weights)))
            for plan in proposals:
                cur.execute("INSERT INTO plans VALUES (%s,%s,%s)",(child,plan["plan_id"],Jsonb(plan)))
            negotiation = {"base_plan_id":None,"status":"ready","summary":"","accepted_count":0}
            cur.execute("INSERT INTO dialogue (run_id,negotiation) VALUES (%s,%s)",(child,Jsonb(negotiation)))
            cur.execute("INSERT INTO manual_drafts (run_id) VALUES (%s)",(child,))
            # The parent row is still locked. Keep only published plan IDs and
            # assignments, never comments, negotiation transcripts or drafts.
            baseline = {
                "revision": expected_revision,
                "scenario": state["scenario_snapshot"],
                "plans": cur.execute("""SELECT plan_id,payload->'assignments' AS assignments
                    FROM plans WHERE run_id=%s ORDER BY plan_id""", (rid,)).fetchall(),
            }
            cur.execute("""INSERT INTO run_events
                (parent_run_id,child_run_id,event_code,event_version,changes,baseline)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                        (rid, child, event_code, event_version, Jsonb(changes), Jsonb(baseline)))
            if cur.execute("SELECT 1 FROM exercise_assignments WHERE run_id=%s", (rid,)).fetchone():
                stages = ["conditions"]
                if state["mode"] == "standard":
                    stages.append("plans_visible")
                cur.executemany("INSERT INTO event_exposures (child_run_id,stage) VALUES (%s,%s)",
                                [(child, stage) for stage in stages])
            cur.execute("INSERT INTO run_creations (actor_ref,creation_id,parameters,run_id) VALUES (%s,%s,%s,%s)",
                        (actor_ref,key,Jsonb(parameters),child))
            return {"ok":True,"run":self._run(cur,child)}


    def get_event(self, run_id, actor_ref, actor_role):
        """Return only an applied event, never a planned exercise event."""
        if actor_role not in ("head","education","research") or not isinstance(actor_ref,str) or not actor_ref.strip():
            return {"ok":False,"error":"forbidden"}
        try:
            rid = UUID(str(run_id))
        except (ValueError,TypeError):
            return {"ok":False,"error":"not_found"}
        with self.pg.connect(DATABASE,"reader") as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            row = cur.execute("""SELECT parent_run_id,child_run_id,event_code,event_version,changes
                FROM run_events WHERE parent_run_id=%s OR child_run_id=%s""",(rid,rid)).fetchone()
            if row is None or not all(exercise_access(cur,row[k],actor_ref)
                                      for k in ("parent_run_id","child_run_id")):
                return {"ok":False,"error":"not_found"}
            for k in ("parent_run_id","child_run_id"):
                row[k] = str(row[k])
            return {"ok":True,"event":row}
