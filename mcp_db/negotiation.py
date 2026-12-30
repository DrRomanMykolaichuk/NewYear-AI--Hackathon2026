"""Structured S4 transition checks; no natural-language interpretation."""
from .validators import calculate_metrics, InvalidPlan, _same_metric, validate_exchange


def validate_transition(state, new, candidate, bases, history, events, seq):
    error = "invalid_agreement"
    if not isinstance(new, dict) or set(new) != {"negotiation","working_plan","pending"}:
        return error
    n, old = new["negotiation"], state["negotiation"]
    if not isinstance(n, dict) or set(n) != {"base_plan_id","status","summary","accepted_count"}:
        return error
    if not isinstance(n["summary"], str) or type(n["accepted_count"]) is not int:
        return error
    # A group poll is an opinion-only round, not an exchange or consent.
    replies = events[1:]
    if events[0]["recipient"] == "all" and (
        len(replies) >= 2 and all(e["kind"] == "answer" for e in replies)
    ):
        if (old["base_plan_id"] not in ("A", "B")
                or len(replies) != 5
                or {e["author"] for e in replies} != {"P1","P2","P3","P4","P5"}
                or any(e["recipient"] != "head" or e["offer_id"] is not None
                       or e.get("source") not in ("rules","local_model","fallback")
                       for e in replies)
                or candidate is not None
                or new != {k: state[k] for k in ("negotiation","working_plan","pending")}):
            return error
        return None
    scenario = state["scenario_snapshot"]
    if scenario["id"] == "week-01":
        return None if candidate is None and new == {k:state[k] for k in new} else error
    base = n["base_plan_id"]
    if base not in ("A","B",None) or (old["base_plan_id"] is not None and base != old["base_plan_id"]):
        return error
    if n["status"] not in ("ready","discussing","awaiting_confirmation","agreed","no_agreement"):
        return error
    if base is None:
        return None if candidate is None and new == {k:state[k] for k in new} else error
    previous = state["working_plan"] or bases[base]
    working = new["working_plan"]
    if not isinstance(working, dict) or not isinstance(working.get("assignments"), list):
        return error
    try:
        metrics = calculate_metrics(scenario, working["assignments"])
    except InvalidPlan as exc:
        return str(exc)
    if not _same_metric(metrics, working.get("metrics")):
        return "metrics_mismatch"
    count = n["accepted_count"] - old["accepted_count"]
    if count not in (0,1):
        return error
    pending = state["pending"]
    if count:
        if not isinstance(pending, dict) or new["pending"] is not None:
            return error
        # Coordinator signals explicit acceptance with a structured agreement event.
        oid = pending.get("offer_id")
        if not any(e["kind"] == "agreement" and e["author"] == "coordinator" and e["offer_id"] == oid for e in events):
            return error
        offer = dict(pending)
        offer["confirmation_seq"] = seq+1
        events[0].update(kind="accept", offer_id=oid)
        stream = history + [dict(e,seq=seq+i) for i,e in enumerate(events,1)]
        updated, failure = validate_exchange(scenario, previous["assignments"], offer, stream)
        if failure:
            return failure
        if working["assignments"] != updated:
            return error
    elif working["assignments"] != previous["assignments"]:
        return error
    if new["pending"] is not None:
        p = new["pending"]
        if not isinstance(p,dict) or set(p) != {"offer_id","before","after","required","consents","confirmation_seq"}:
            return error
        if p["confirmation_seq"] is not None or not isinstance(p["offer_id"],str):
            return error
        if n["status"] not in ("discussing","awaiting_confirmation"):
            return error
        if pending and p["offer_id"] == pending.get("offer_id") and any(p[k]!=pending[k] for k in ("before","after","required")):
            return error
    closed = n["status"] in ("agreed","no_agreement")
    if closed:
        if pending is not None or new["pending"] is not None or count or not any(e["kind"]=="close" for e in events):
            return error
        if n["status"] == "agreed":
            if n["accepted_count"] < 1 or not isinstance(candidate,dict) or set(candidate)!={"plan_id","title","reason","assignments","metrics","notes"}:
                return error
            if candidate["plan_id"]!="C" or candidate["assignments"]!=working["assignments"]:
                return error
            if not _same_metric(metrics,candidate["metrics"]):
                return "metrics_mismatch"
            if any(not isinstance(candidate[k],str) or not candidate[k].strip() for k in ("title","reason")) or not isinstance(candidate["notes"],list):
                return error
        elif n["accepted_count"] != 0 or candidate is not None:
            return error
    elif candidate is not None:
        return error
    return None
