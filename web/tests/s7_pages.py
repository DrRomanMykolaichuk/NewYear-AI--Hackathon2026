"""Compare a local checkout of gh-pages/s3.2 with the server's independent evaluator."""
import json
import os
import sys
from itertools import product, islice
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from agents.evaluation import InvalidPlan, measure
from agents.models import Assignment, Scenario

TOTALS = {"week-01": (19683, 1956, 7, 13), "grant-01": (16875, 6048, 6, 4),
          "course-01": (10125, 4228, 6, 3)}
SITE = "https://pages.invalid/s3.2/"


def enumerate_catalog(page, sid):
    raw = json.loads(Path("mcp_db/data", sid+".json").read_text(encoding="utf-8"))
    scenario = Scenario.model_validate(raw)
    catalog = page.evaluate("id=>window.audit.scenarios[id]", sid)
    # S3.2 used different display names. Verify IDs, capacities and all task attributes.
    def inputs(data):
        return {**data, "staff":[{k:v for k,v in row.items() if k!="name"} for row in data["staff"]]}
    assert inputs(catalog) == inputs(raw)
    slots = [[None]+[Assignment(task_id=t.id, staff_id=p, window=w)
                     for p in t.eligible for w in scenario.windows] for t in scenario.tasks]
    cases = product(*slots)
    count = possible = best = hits = 0
    while batch := list(islice(cases, 400)):
        plans = [[x for x in case if x] for case in batch]
        results = page.evaluate("""([id,plans])=>plans.map(a=>{
            try{return audit.measure(audit.scenarios[id],a)}
            catch(e){if(!['budget_exceeded','hours_exceeded'].includes(e.code))throw e;return null}
        })""", [sid, [[x.model_dump() for x in plan] for plan in plans]])
        for work, client in zip(plans, results, strict=True):
            count += 1
            try:
                expected = measure(scenario, work, allow_empty=True).model_dump(mode="json")
            except InvalidPlan as error:
                assert str(error) in ("budget_exceeded","hours_exceeded") and client is None, (sid,count)
                continue
            assert client is not None, (sid,count)
            assert abs(client.pop("spread_pp")-expected.pop("spread_pp")) < 1e-8
            assert client == expected, (sid,count,client,expected)
            if work:
                possible += 1
                n = expected["priority_ontime"]
                if n > best:
                    best, hits = n, 0
                hits += int(n == best)
    assert (count,possible,best,hits) == TOTALS[sid]
    print("T51",sid,count,possible,best,hits,flush=True)


def browser_case(browser, folder, width, sid):
    requests = []
    errors = []
    def open_page():
        ctx = browser.new_context(viewport={"width":width,"height":820},service_workers="block")
        def local(route):
            url = route.request.url
            name = urlsplit(url).path.split("/")[-1] or "index.html"
            if not url.startswith(SITE) or name not in ("index.html",sid+".json"):
                errors.append("unexpected network request")
                return route.abort()
            requests.append(name)
            route.fulfill(path=folder/name)
        ctx.route("**/*",local)
        p = ctx.new_page()
        p.on("pageerror",lambda e: errors.append(str(e)))
        p.on("dialog",lambda d:d.accept())
        p.set_default_timeout(5000)
        return p
    p = open_page()
    p.goto(SITE)
    expect(p.locator("body")).to_contain_text("лише в цьому браузері")
    p.locator('[data-scenario="'+sid+'"]').press("Enter")
    expect(p.locator('[value="human_first"]')).to_be_checked()
    p.locator("#start-run").press("Enter")
    p.locator(".d-version").wait_for()
    url = p.url
    assert "?run=" in url
    task = json.loads(Path("mcp_db/data",sid+".json").read_text(encoding="utf-8"))["tasks"][0]
    p.select_option("#d-task-select",task["id"])
    p.select_option("#d-staff-select",task["eligible"][0])
    for action in ("assign","save"):
        p.locator('[data-action="'+action+'"]').press("Enter")
    finalize = p.locator('[data-action="finalize"]')
    expect(finalize).to_be_enabled()
    p.reload()
    expect(finalize).to_be_enabled()
    assert sid+".json" not in requests
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    finalize.press("Enter")
    expect(finalize).to_have_count(0)
    assert requests.count(sid+".json")==1
    p.reload()
    expect(p.locator("#manual-board")).to_contain_text("D")
    assert requests.count(sid+".json")==1
    other = open_page()
    other.goto(url)
    expect(other.locator("body")).to_contain_text("Спроба доступна у браузері")
    assert requests.count(sid+".json")==1 and not errors, errors
    for page in (p,other):
        page.context.close()
    print("T52",width,sid,"OK",flush=True)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        print("Chromium",browser.version,flush=True)
        if "--ui-only" not in sys.argv:
            page = browser.new_page()
            page.route("**/*",lambda r:r.abort())
            html = (folder/"index.html").read_text(encoding="utf-8")
            marker = "const baseline=async id=>"
            assert html.count(marker)==1
            page.set_content(html.replace(marker,"window.audit={scenarios,measure};"+marker))
            for sid in TOTALS:
                enumerate_catalog(page,sid)
            page.close()
        for width in (375,1280):
            for sid in TOTALS:
                browser_case(browser,folder,width,sid)
        browser.close()
