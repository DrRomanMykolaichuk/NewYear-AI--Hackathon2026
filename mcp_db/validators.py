"""Independent resource and metric checks for all S3 scenarios."""
import math
from fractions import Fraction


class InvalidPlan(ValueError):
    pass


def calculate_metrics(scenario, assignments):
    if not isinstance(assignments, list):
        raise InvalidPlan("invalid_input")
    if not assignments:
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
