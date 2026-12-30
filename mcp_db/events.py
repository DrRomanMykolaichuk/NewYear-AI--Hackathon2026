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
