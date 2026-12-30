"""T51. Enumerate the Cartesian product independently, then compare 2 or 3 implementations."""

import argparse
import itertools
import json
import os
import shutil
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from agents.evaluation import InvalidPlan, measure
from agents.gateway import ROOT
from agents.models import Assignment, Scenario
from mcp_db.validators import InvalidPlan as DatabaseError, calculate_metrics

EXPECTED = {"week-01": (19683, 1956, 7, 13), "grant-01": (16875, 6048, 6, 4),
            "course-01": (10125, 4228, 6, 3)}


def oracle(s, choices):
    chosen = {t.id: c for t, c in zip(s.tasks, choices) if c}
    work = [t for t in s.tasks if t.id in chosen]
    cost = sum(t.cost for t in work)
    if cost > s.budget:
        return None
    loads = Counter()
    for t in work:
        loads[chosen[t.id]] += t.hours
    limits = {(p.id, w): p.capacity[str(w)] for w in s.windows for p in s.staff}
    if any(loads[c] > limits[c] for c in loads):
        return None
    hours = {p.id: {str(w): loads[p.id, w] for w in s.windows} for p in s.staff}
    utilization = [100 * sum(hours[p.id].values()) / sum(p.capacity.values()) for p in s.staff
                   if sum(p.capacity.values())]
    late = [t.id for t in work if chosen[t.id][1] > t.due]
    required = {t.id for t in s.tasks if t.priority}
    timely = set(chosen) - set(late)
    groups = {}
    for k in {"grant-01": "EG", "course-01": "NS"}.get(s.id, ""):
        ids = {t for t in required if t.startswith(k)}
        groups[k] = dict(total=len(ids), ontime=len(ids & timely))
    return dict(spent=cost, hours=hours, priority_total=len(required), late=late, groups=groups,
                grant_ready=groups["G"]["ontime"] == 3 if "G" in groups else None,
                priority_assigned=len(required & chosen.keys()), priority_ontime=len(required & timely),
                completed={k: sum(t.area == k for t in work) for k in ("teaching", "research", "mentoring")},
                deferred=[t.id for t in s.tasks if t.id not in chosen], qualified_count=len(work),
                overloaded_count=0, spread_pp=max(utilization)-min(utilization) if utilization else 0)


def compare(expected, actual, label):
    if expected is None or actual is None:
        if expected is not actual:
            raise AssertionError((label, "admissibility"))
        return
    if (abs(expected["spread_pp"] - actual["spread_pp"]) > 1e-8
            or dict(actual, spread_pp=0) != dict(expected, spread_pp=0)):
        raise AssertionError((label, expected, actual))


def check_pages(page, rows):
    # Invoke the shipped transport through its public preview operation.
    answers = page.evaluate("""async rows => {
      const out=[];
      for(const assignments of rows) {
        const r=await transport('/api/v2/runs/'+runId+'/manual/preview',
           {method:'POST',body:JSON.stringify({source:'blank',assignments})});
        const body=await r.json();
        if(!r.ok && !['budget_exceeded','hours_exceeded'].includes(body.detail))throw Error(body.detail);
        if(r.ok && body.can_finalize !== Boolean(assignments.length))throw Error('empty');
        out.push(r.ok ? body.metrics : null);
      }
      return out;
    }""", [work for work, _ in rows])
    for (_, expected), result in zip(rows, answers, strict=True):
        compare(expected, result, "Pages")


def verify(sid, page=None):
    raw = json.loads((ROOT/"mcp_db"/"data"/(sid+".json")).read_text(encoding="utf8"))
    s = Scenario.model_validate(raw)
    options = [[None, *itertools.product(t.eligible, s.windows)] for t in s.tasks]
    if page:
        data = page.evaluate("""async sid => {
          window.transport=practiceTransport(DepartmentCore);
          const run=await (await transport('/api/v2/runs',{method:'POST',
              body:JSON.stringify({scenario_id:sid,mode:'human_first'})})).json();
          window.runId=run.run_id;
          return run.scenario;
        }""", sid)
        # Staff display labels changed after S3.2. Resource data must agree.
        if [(p["id"], p["capacity"]) for p in data["staff"]] != [(p.id, p.capacity) for p in s.staff]:
            raise AssertionError(sid)
        if any(data[k] != raw[k] for k in ("budget", "windows", "tasks")):
            raise AssertionError(sid)
    counts, batch = Counter(), []
    for total, choices in enumerate(itertools.product(*options), 1):
        expected = oracle(s, choices)
        work = [dict(task_id=t.id, staff_id=c[0], window=c[1]) for t, c in zip(s.tasks, choices) if c]
        try:
            agents = measure(s, [Assignment(**a) for a in work], allow_empty=True).model_dump()
        except InvalidPlan:
            agents = None
        try:
            database = calculate_metrics(raw, work, allow_empty=True)
        except DatabaseError:
            database = None
        compare(expected, agents, ("agents", sid, total))
        compare(expected, database, ("mcp_db", sid, total))
        if expected and work:
            counts[expected["priority_ontime"]] += 1
        if page:
            batch.append((work, expected))
            if len(batch) == 500:
                check_pages(page, batch)
                batch.clear()
    if batch:
        check_pages(page, batch)
    result = total, sum(counts.values()), max(counts), counts[max(counts)]
    if result != EXPECTED[sid]:
        raise AssertionError((sid, result))
    print(sid, *result, "differences=0", "agents mcp_db" + (" Pages" if page else ""), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=Path, help="Local s3.2/ directory of gh-pages b27aee6")
    args = parser.parse_args()
    with ExitStack() as stack:
        page = None
        if args.pages:
            from playwright.sync_api import sync_playwright
            pw = stack.enter_context(sync_playwright())
            browser = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN") or shutil.which("chromium"))
            stack.callback(browser.close)
            page = browser.new_page(service_workers="block")
            page.route("**/*", lambda r: r.fulfill(path=args.pages/"index.html")
                       if r.request.url == "https://practice.test/" else r.abort())
            page.goto("https://practice.test/")
        for sid in EXPECTED:
            verify(sid, page)


if __name__ == "__main__":
    main()
