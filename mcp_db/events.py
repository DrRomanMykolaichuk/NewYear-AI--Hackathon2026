"""Server-owned synthetic event transformations; never mutate the parent."""
from copy import deepcopy
from .validators import InvalidPlan

EVENT_VERSION = "event-v1"
EVENT_CODES = ("alert", "outage", "absence", "budget_cut", "urgent_task")


def apply_event(scenario, event_code):
    if scenario.get("id") != "grant-01" or event_code not in EVENT_CODES:
        raise InvalidPlan("invalid_event")
    result = deepcopy(scenario)
    staff = {p["id"]: p for p in result["staff"]}
    changes = {}
    def capacity(pid, window, value):
        old = staff[pid]["capacity"][window]
        staff[pid]["capacity"][window] = value
        changes.setdefault("capacity", []).append(
            {"staff_id":pid,"window":int(window),"before":old,"after":value})
    if event_code == "alert":
        for pid in staff:
            capacity(pid,"1",max(0,staff[pid]["capacity"]["1"]-1))
    elif event_code == "outage":
        if staff["P3"]["capacity"]["2"] != 3:
            raise InvalidPlan("invalid_event")
        capacity("P3","2",0)
    elif event_code == "absence":
        for window in ("1","2"):
            capacity("P5",window,0)
    elif event_code == "budget_cut":
        if result["budget"] != 12:
            raise InvalidPlan("invalid_event")
        changes["budget"] = {"before":12,"after":10}
        result["budget"] = 10
    elif event_code == "urgent_task":
        if any(t["id"] == "X1" for t in result["tasks"]):
            raise InvalidPlan("invalid_event")
        task = {"id":"X1","title":"Підготувати термінову довідку",
                "area":"teaching","hours":2,"cost":1,"due":1,
                "priority":True,"eligible":["P2","P3"]}
        index = next((i for i,t in enumerate(result["tasks"]) if t["area"]=="teaching"),0)
        result["tasks"].insert(index,task)
        changes["added_tasks"] = [deepcopy(task)]
    return result, changes


def diagnose_plan(scenario, assignments):
    """Report resource violations without modifying the original assignments."""
    from .validators import calculate_metrics
    staff = {p["id"]: p for p in scenario["staff"]}
    tasks = {t["id"]: t for t in scenario["tasks"]}
    hours = {pid: {str(w): 0 for w in scenario["windows"]} for pid in staff}
    violations = []
    seen = set()
    spent = 0
    if not isinstance(assignments, list) or not assignments:
        return {"admissible": False, "violations": [{"code": "empty_plan" if assignments == [] else "invalid_input"}], "metrics": None}
    for a in assignments:
        if not isinstance(a, dict) or set(a) != {"task_id","staff_id","window"}:
            violations.append({"code":"invalid_input"})
            continue
        tid, pid, w = a["task_id"], a["staff_id"], a["window"]
        if not isinstance(tid,str) or not isinstance(pid,str) or type(w) is not int:
            violations.append({"code":"invalid_input"})
            continue
        if tid not in tasks or pid not in staff:
            violations.append({"code":"unknown_id","task_id":tid,"staff_id":pid})
            continue
        if tid in seen:
            violations.append({"code":"duplicate_task","task_id":tid})
            continue
        seen.add(tid)
        t = tasks[tid]
        spent += t["cost"]
        if pid not in t["eligible"]:
            violations.append({"code":"ineligible","task_id":tid,"staff_id":pid})
        if w not in scenario["windows"]:
            violations.append({"code":"invalid_window","task_id":tid,"window":w})
            continue
        hours[pid][str(w)] += t["hours"]
    for pid, windows in hours.items():
        for w, used in windows.items():
            limit = staff[pid]["capacity"][w]
            if used > limit:
                violations.append({"code":"hours_exceeded","staff_id":pid,
                    "window":int(w),"used":used,"limit":limit,"excess":used-limit})
    if spent > scenario["budget"]:
        violations.append({"code":"budget_exceeded","spent":spent,
            "limit":scenario["budget"],"excess":spent-scenario["budget"]})
    metrics = None
    if not violations:
        try:
            metrics = calculate_metrics(scenario, assignments)
        except InvalidPlan as exc:
            violations.append({"code":str(exc)})
    return {"admissible":not violations,"violations":violations,
            "metrics":metrics,"hours":hours,"spent":spent}
