"""Independent score-v1 calculation from validated assignments."""
from fractions import Fraction
from math import isfinite
from .validators import calculate_metrics, InvalidPlan

DEFAULT_WEIGHTS = {"ontime": 45, "coverage": 25, "reserve": 15, "balance": 15}


def score_plan(scenario, assignments, weights=None):
    weights = DEFAULT_WEIGHTS if weights is None else weights
    if not isinstance(weights, dict) or weights.keys() != DEFAULT_WEIGHTS.keys():
        raise InvalidPlan("invalid_weights")
    if any(type(v) not in (int, float) or v < 0 or
           (type(v) is float and not isfinite(v)) for v in weights.values()):
        raise InvalidPlan("invalid_weights")
    m = calculate_metrics(scenario, assignments)
    total = m["priority_total"]
    budget = scenario["budget"]
    ratios = [Fraction(sum(m["hours"][p["id"]].values()), sum(p["capacity"].values()))
              for p in scenario["staff"] if sum(p["capacity"].values()) > 0]
    values = {
        "ontime": Fraction(m["priority_ontime"], total) if total else None,
        "coverage": Fraction(m["priority_assigned"], total) if total else None,
        "reserve": Fraction(budget-m["spent"], budget) if budget else None,
        "balance": 1-max(ratios)+min(ratios) if len(ratios)>=2 else None,
    }
    exact = {k: Fraction(str(v)) for k,v in weights.items()}
    denominator = sum(exact[k] for k,v in values.items() if v is not None)
    if not denominator:
        raise InvalidPlan("invalid_weights")
    criteria = {}
    score = Fraction(0)
    for k,v in values.items():
        if v is None:
            criteria[k] = {"value":None,"normalized_weight":0,"contribution":None,"reason":"zero_denominator"}
        else:
            w = exact[k]/denominator
            contribution = 100*v*w
            score += contribution
            criteria[k] = {"value":float(v),"normalized_weight":float(w),"contribution":float(contribution)}
    return {"score":float(score),"criteria":criteria}
