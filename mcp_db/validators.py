"""Independent resource and metric checks for all S3 scenarios."""
import math
from fractions import Fraction


class InvalidPlan(ValueError):
    pass


def calculate_metrics(scenario, assignments, *, allow_empty=False):
    if not isinstance(assignments, list):
        raise InvalidPlan("invalid_input")
    if not assignments and not allow_empty:
        raise InvalidPlan("empty_plan")
    staff = {p["id"]: p for p in scenario["staff"]}
    tasks = {t["id"]: t for t in scenario["tasks"]}
    hours = {pid: {str(w): 0 for w in scenario["windows"]} for pid in staff}
    completed = dict.fromkeys(("teaching", "research", "mentoring"), 0)
    seen = {}
    spent = 0
    for a in assignments:
        if not isinstance(a, dict) or set(a) != {"task_id", "staff_id", "window"}:
            raise InvalidPlan("invalid_input")
        tid, pid, w = a["task_id"], a["staff_id"], a["window"]
        if not isinstance(tid, str) or not isinstance(pid, str):
            raise InvalidPlan("invalid_input")
        if tid not in tasks or pid not in staff:
            raise InvalidPlan("unknown_id")
        if tid in seen:
            raise InvalidPlan("duplicate_task")
        t = tasks[tid]
        if pid not in t["eligible"]:
            raise InvalidPlan("ineligible")
        if type(w) is not int or w not in scenario["windows"]:
            raise InvalidPlan("invalid_window")
        key = str(w)
        hours[pid][key] += t["hours"]
        if hours[pid][key] > staff[pid]["capacity"][key]:
            raise InvalidPlan("hours_exceeded")
        spent += t["cost"]
        if spent > scenario["budget"]:
            raise InvalidPlan("budget_exceeded")
        seen[tid] = w
        completed[t["area"]] += 1
    priority = [t for t in tasks.values() if t["priority"]]
    late = [tid for tid,t in tasks.items() if tid in seen and seen[tid] > t["due"]]
    ratios = []
    for pid,p in staff.items():
        limit = sum(p["capacity"].values())
        ratios.append(Fraction(sum(hours[pid].values()), limit) if limit else Fraction(0))
    spread = float((max(ratios)-min(ratios))*100)
    prefixes = {"grant-01": ("E", "G"), "course-01": ("N", "S")}.get(scenario["id"], ())
    groups = {}
    for prefix in prefixes:
        required = [t for t in priority if t["id"].startswith(prefix)]
        groups[prefix] = {
            "total": len(required),
            "ontime": sum(t["id"] in seen and seen[t["id"]] <= t["due"] for t in required),
        }
    grant_ready = groups["G"]["ontime"] == 3 if scenario["id"] == "grant-01" else None
    return {
        "spent": spent, "hours": hours, "completed": completed,
        "priority_total": len(priority),
        "priority_assigned": sum(t["id"] in seen for t in priority),
        "priority_ontime": sum(t["id"] in seen and t["id"] not in late for t in priority),
        "late": late, "deferred": [tid for tid in tasks if tid not in seen],
        "qualified_count": len(seen), "overloaded_count": 0,
        "spread_pp": spread, "groups": groups, "grant_ready": grant_ready,
    }


def validate_initial_plans(scenario, rules_version, proposals):
    """Return a contract error code or None for initial A/B plans."""
    if scenario["id"] not in ("week-01", "grant-01", "course-01"):
        return "invalid_input"
    if not isinstance(rules_version, str) or not rules_version.strip():
        return "invalid_input"
    if not isinstance(proposals, list) or len(proposals) != 2:
        return "invalid_input"
    for plan, expected_id in zip(proposals, ("A", "B")):
        if not isinstance(plan, dict) or plan.get("plan_id") != expected_id:
            return "unknown_plan"
        if set(plan) != {"plan_id","title","reason","assignments","metrics","notes"}:
            return "invalid_input"
        if any(not isinstance(plan[k], str) or not plan[k].strip() for k in ("title","reason")):
            return "invalid_input"
        if not isinstance(plan["notes"], list):
            return "invalid_input"
        for note in plan["notes"]:
            if not isinstance(note, dict) or set(note) != {"task_id","staff_id","code","text"}:
                return "invalid_input"
            if note["task_id"] not in [t["id"] for t in scenario["tasks"]] or (note["staff_id"] is not None and note["staff_id"] not in [p["id"] for p in scenario["staff"]]):
                return "unknown_id"
            if any(not isinstance(note[k], str) or not note[k].strip() for k in ("code","text")):
                return "invalid_input"
        try:
            actual = calculate_metrics(scenario, plan["assignments"])
        except InvalidPlan as exc:
            return str(exc)
        supplied = plan["metrics"]
        if not isinstance(supplied, dict) or supplied.keys() != actual.keys():
            return "metrics_mismatch"
        for key, value in actual.items():
            other = supplied[key]
            if key == "spread_pp":
                if type(other) not in (int,float) or not math.isclose(other,value,rel_tol=0,abs_tol=1e-8):
                    return "metrics_mismatch"
            elif other != value:
                return "metrics_mismatch"
    return None


def validate_manual_source(mode, source):
    """Only blank drafts are permitted before human-first publication."""
    if source not in ("blank", "A", "B"):
        return "invalid_input"
    if mode == "human_first" and source != "blank":
        return "manual_required"
    return None


def manual_metrics(scenario, assignments):
    """Empty drafts are valid; all resource checks remain identical."""
    return calculate_metrics(scenario, assignments, allow_empty=True)


def _same_metric(expected, supplied):
    """Reject boolean-as-integer and malformed nested metric values."""
    if isinstance(expected, dict):
        return isinstance(supplied, dict) and expected.keys() == supplied.keys() and all(
            _same_metric(v, supplied[k]) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return isinstance(supplied, list) and len(expected) == len(supplied) and all(
            _same_metric(a, b) for a, b in zip(expected, supplied)
        )
    if isinstance(expected, float):
        return type(supplied) in (int, float) and math.isclose(
            expected, supplied, rel_tol=0, abs_tol=1e-8
        )
    return type(expected) is type(supplied) and expected == supplied


def validate_manual_candidate(scenario, saved_assignments, candidate):
    """Validate D against the persisted draft; never trust supplied metrics."""
    if not saved_assignments:
        return "empty_plan"
    if not isinstance(candidate, dict) or set(candidate) != {
        "plan_id", "title", "reason", "assignments", "metrics", "notes"
    }:
        return "invalid_input"
    if candidate["plan_id"] != "D":
        return "unknown_plan"
    if any(not isinstance(candidate[k], str) or not candidate[k].strip()
           for k in ("title", "reason")):
        return "invalid_input"
    try:
        actual = calculate_metrics(scenario, candidate["assignments"])
    except InvalidPlan as exc:
        return str(exc)
    def canonical(items):
        return sorted((a["task_id"], a["staff_id"], a["window"]) for a in items)
    if canonical(candidate["assignments"]) != canonical(saved_assignments):
        return "invalid_input"
    if not _same_metric(actual, candidate["metrics"]):
        return "metrics_mismatch"
    notes = candidate["notes"]
    if not isinstance(notes, list):
        return "invalid_input"
    task_ids = {t["id"] for t in scenario["tasks"]}
    staff_ids = {p["id"] for p in scenario["staff"]}
    for note in notes:
        if not isinstance(note, dict) or set(note) != {"task_id", "staff_id", "code", "text"}:
            return "invalid_input"
        tid, pid = note["task_id"], note["staff_id"]
        if not isinstance(tid, str) or (pid is not None and not isinstance(pid, str)):
            return "invalid_input"
        if tid not in task_ids or (pid is not None and pid not in staff_ids):
            return "unknown_id"
        if any(not isinstance(note[k], str) or not note[k].strip() for k in ("code", "text")):
            return "invalid_input"
    return None


def validate_exchange(scenario, assignments, offer, messages):
    """Check a structured agreement against the current working assignments.
    Return (new assignments, error). The coordinator interprets natural language.
    Messages must be the ordered persisted/current-turn event stream.
    """
    if scenario["id"] == "week-01":
        return None, "invalid_agreement"
    if not isinstance(offer, dict) or set(offer) != {
        "offer_id", "before", "after", "required", "consents", "confirmation_seq"
    }:
        return None, "invalid_agreement"
    oid = offer["offer_id"]
    if not isinstance(oid, str) or not oid.strip():
        return None, "invalid_agreement"
    before, after = offer["before"], offer["after"]
    if not isinstance(before, list) or not isinstance(after, list) or not before or not after:
        return None, "invalid_agreement"
    def index(items):
        result = {}
        for a in items:
            if not isinstance(a, dict) or set(a) != {"task_id", "staff_id", "window"}:
                raise ValueError
            if not isinstance(a["task_id"], str) or not isinstance(a["staff_id"], str) or type(a["window"]) is not int:
                raise ValueError
            if a["task_id"] in result:
                raise ValueError
            result[a["task_id"]] = a
        return result
    try:
        current, old, new = index(assignments), index(before), index(after)
    except (ValueError, TypeError):
        return None, "invalid_agreement"
    if old.keys() != new.keys() or any(current.get(k) != v for k,v in old.items()):
        return None, "invalid_agreement"
    if any(old[k] == new[k] for k in old):
        return None, "invalid_agreement"
    required = {a["staff_id"] for a in before + after}
    for field in ("required", "consents"):
        values = offer[field]
        if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
            return None, "invalid_agreement"
        if len(values) != len(required) or set(values) != required:
            return None, "invalid_agreement"
    confirmation = offer["confirmation_seq"]
    if type(confirmation) is not int or confirmation <= 0:
        return None, "invalid_agreement"
    matching = [m for m in messages if m.get("offer_id") == oid]
    if not any(m.get("seq") == confirmation and m.get("author") == "head"
               and m.get("kind") == "accept" for m in matching):
        return None, "invalid_agreement"
    for pid in required:
        prior = [m for m in matching if m.get("author") == pid
                 and type(m.get("seq")) is int and m["seq"] < confirmation
                 and m.get("kind") in ("accept", "reject", "counter")]
        if not prior or max(prior, key=lambda m: m["seq"])["kind"] != "accept":
            return None, "invalid_agreement"
    updated = [new.get(a["task_id"], a) for a in assignments]
    try:
        previous_metrics = calculate_metrics(scenario, assignments)
        next_metrics = calculate_metrics(scenario, updated)
    except InvalidPlan as exc:
        return None, str(exc)
    priority = {t["id"] for t in scenario["tasks"] if t["priority"]}
    if next_metrics["priority_ontime"] <= previous_metrics["priority_ontime"]:
        return None, "invalid_agreement"
    if (set(next_metrics["late"]) - set(previous_metrics["late"])) & priority:
        return None, "invalid_agreement"
    return updated, None
