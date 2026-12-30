"""Числовий розбір лише опублікованих рішень. Приватні тексти сюди не потрапляють."""

from .evaluation import InvalidPlan, measure
from .events import verify_change
from .gateway import ToolError


def state(s, work, weights, score):
    try:
        m = measure(s, work)
    except InvalidPlan as exc:
        # The original was valid. Only resources can invalidate it in event-v1.
        if str(exc) not in {"hours_exceeded", "budget_exceeded"}:
            raise ToolError("metrics_mismatch") from exc
        tasks = {t.id: t for t in s.tasks}
        spent = sum(tasks[a.task_id].cost for a in work)
        errors, hours = [], {}
        for member in s.staff:
            hours[member.id] = {}
            for w in s.windows:
                limit = member.capacity[str(w)]
                used = sum(tasks[a.task_id].hours for a in work if (a.staff_id, a.window) == (member.id, w))
                hours[member.id][str(w)] = used
                if used > limit:
                    errors.append(dict(code="hours_exceeded", staff_id=member.id, window=w,
                                       used=used, limit=limit, excess=used-limit))
        if spent > s.budget:
            errors.append(dict(code="budget_exceeded", spent=spent, limit=s.budget, excess=spent-s.budget))
        return dict(admissible=False, score=None, criteria={}, violations=errors, hours=hours,
                    spent=spent, metrics=None)
    return dict(admissible=True, violations=[], metrics=m.model_dump(), spent=m.spent, hours=m.hours,
                **score(s, m, weights))


def adaptation(run, ctx, weights, score):
    link, base = ctx.event, ctx.baseline
    if link is None or run.run_id == link.parent_run_id:
        if ctx.adaptation or base is not None:
            raise ToolError()
        return []
    if run.run_id != link.child_run_id:
        raise ToolError()
    if base is None:
        if ctx.adaptation:
            raise ToolError()
        return []
    before, after = base.scenario, run.scenario
    verify_change(before, after, link.event_code, link.changes)
    current = {p.plan_id: p for p in run.proposals}
    old = {p.plan_id: p.assignments for p in base.plans}
    if len(old) != len(base.plans) or not {"A", "B", "D"} <= old.keys():
        raise ToolError()
    shared = {t.id for t in before.tasks} & {t.id for t in after.tasks}
    added = sorted({t.id for t in after.tasks} - shared)
    common = {t.id for t in before.tasks if t.priority and t.id in shared}
    observed = {a["plan_id"]: a for a in ctx.adaptation}
    if set(observed) != old.keys() & current.keys() or len(observed) != len(ctx.adaptation):
        raise ToolError("metrics_mismatch")

    def index(work):
        return {a.task_id: (a.staff_id, a.window) for a in work}

    def on_time(s, work):
        deadlines = {t.id: t.due for t in s.tasks}
        return sum(a.task_id in common and a.window <= deadlines[a.task_id] for a in work)

    results = []
    for pid in ("A", "B", "D", "C"):
        if pid not in old:
            continue
        original = old[pid]
        revised = current[pid].assignments if pid in current else None
        prior = state(before, original, weights, score)
        projected = state(after, original, weights, score)
        final = state(after, revised, weights, score) if revised else None
        if not prior["admissible"] or (final and not final["admissible"]):
            raise ToolError("metrics_mismatch")
        prior_work = index(original)
        revised_work = index(revised) if revised else {}
        changed = sorted(t for t in shared if prior_work.get(t) != revised_work.get(t)) if revised else None
        impact = gain = None
        common_weights = {k: v if prior["criteria"][k]["value"] is not None else 0
                          for k, v in weights.model_dump().items()}
        if not after.budget:
            common_weights["reserve"] = 0
        if sum(any(p.capacity.values()) for p in after.staff) < 2:
            common_weights["balance"] = 0
        if projected["admissible"]:
            if any(common_weights.values()):
                both = weights.model_copy(update=common_weights)
                impact = (score(after, measure(after, original), both)["score"]
                          - score(before, measure(before, original), both)["score"])
            if final:
                gain = final["score"] - projected["score"]
        result = dict(plan_id=pid, before=prior, unchanged_after=projected, revised_after=final,
                      event_impact=impact, adaptation_gain=gain, common_weights=common_weights,
                      restored_admissibility=not projected["admissible"] if final else None,
                      changed_task_ids=changed, changed_count=len(changed) if revised else None,
                      added_task_ids=added, common_priority=dict(total=len(common), before=on_time(before, original),
                      revised_after=on_time(after, revised) if revised else None))
        # The independent MCP calculation uses the saved profile only.
        if final and weights == ctx.weights:
            reference = observed[pid]
            for key in ("event_impact", "adaptation_gain", "common_weights", "restored_admissibility",
                        "changed_task_ids", "changed_count", "added_task_ids"):
                if reference.get(key) != result[key]:
                    raise ToolError("metrics_mismatch")
            for key in ("before", "unchanged_after", "revised_after"):
                if {k: v for k, v in result[key].items() if k != "criteria"} != reference.get(key):
                    raise ToolError("metrics_mismatch")
        results.append(result)
    return results


def final_report(run, plans, comparisons, weights):
    chosen = run.result.plan_id
    scores = {p["plan_id"]: p["score"] for p in plans}
    metrics = {p.plan_id: p.metrics for p in run.proposals}
    m = metrics[chosen]
    # A common comparator for every plan, with deterministic tie handling.
    other = max((p for p in scores if p != chosen), key=scores.get)
    b = metrics[other]
    facts = {
        "У строк": (m.priority_ontime, b.priority_ontime),
        "Призначено": (m.priority_assigned, b.priority_assigned),
        **{f"Група {k} у строк": (v["ontime"], b.groups[k]["ontime"]) for k, v in m.groups.items()},
        "Залишок бюджету": (run.scenario.budget-m.spent, run.scenario.budget-b.spent),
    }
    if sum(any(p.capacity.values()) for p in run.scenario.staff) >= 2:
        facts["Рівномірність, %"] = (100-m.spread_pp, 100-b.spread_pp)
    plus, minus = [], []
    for label, (a, b_value) in facts.items():
        if a != b_value:
            line = f"{label} у {chosen} — {a:.1f}, у {other} — {b_value:.1f}".replace(".", ",")
            (plus if a > b_value else minus).append(line)
    comp = next((row for row in comparisons if row["plan_id"] == chosen), None)
    tie = scores[chosen] == scores[other]
    return dict(plan_id=chosen, score=scores[chosen], priority_ontime=m.priority_ontime,
                priority_total=m.priority_total, priority_assigned=m.priority_assigned,
                grant_ready=m.grant_ready, spent=m.spent, budget=run.scenario.budget, weights=weights.model_dump(),
                alternative=dict(plan_id=other, score=scores[other], equal_score=tie),
                strengths=plus, weaknesses=minus,
                tradeoff=f"{plus[0]}. {minus[0]}." if plus and minus else None,
                adaptation=None if not comp else {k: comp[k] for k in
                    ("event_impact", "adaptation_gain", "restored_admissibility", "changed_count", "added_task_ids")},
                limits=["Одна синтетична вправа не вимірює загальну адаптивність.",
                        "Своєчасність і повнота пов’язані. Резерв може зрости через відкладення завдань."])
