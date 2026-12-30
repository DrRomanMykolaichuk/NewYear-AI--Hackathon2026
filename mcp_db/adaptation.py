"""Independent adaptation diagnostics for published plans of the same strategy."""
from .events import diagnose_plan
from .scoring import score_plan
from .validators import InvalidPlan


def compare_adaptation(before, after, original, revised, weights):
    """Compare three states; never assign a numeric score to an invalid plan."""
    states = [diagnose_plan(before, original), diagnose_plan(after, original),
              diagnose_plan(after, revised)]
    scenarios = (before, after, after)
    assignments = (original, original, revised)
    def applicable(s):
        priority = any(t["priority"] for t in s["tasks"])
        return {"ontime": priority, "coverage": priority,
                "reserve": s["budget"] > 0,
                "balance": sum(sum(p["capacity"].values()) > 0 for p in s["staff"]) >= 2}
    left, right = applicable(before), applicable(after)
    common = {k: weights[k] if left[k] and right[k] else 0 for k in left}
    scores = []
    for state, scenario, plan in zip(states, scenarios, assignments):
        state["score"] = score_plan(scenario, plan, weights)["score"] if state["admissible"] else None
        scores.append(score_plan(scenario, plan, common)["score"]
                      if state["admissible"] and any(common.values()) else None)
    def difference(a,b):
        return None if a is None or b is None else a-b
    old_ids = {t["id"] for t in before["tasks"]}
    new_ids = {t["id"] for t in after["tasks"]}
    def index(plan):
        return {a["task_id"]:(a["staff_id"],a["window"]) for a in plan}
    a,b = index(original),index(revised)
    changed = sorted(t for t in old_ids & new_ids if a.get(t) != b.get(t))
    return {"before":states[0],"unchanged_after":states[1],"revised_after":states[2],
            "event_impact":difference(scores[1],scores[0]),
            "adaptation_gain":difference(states[2]["score"],states[1]["score"]),
            "restored_admissibility":not states[1]["admissible"] and states[2]["admissible"],
            "common_weights":common,"changed_task_ids":changed,"changed_count":len(changed),
            "added_task_ids":sorted(new_ids-old_ids)}
