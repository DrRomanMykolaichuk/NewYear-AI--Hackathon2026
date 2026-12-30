"""T45–T49, T52. Local HTTP and pinned Pages files in separate browser contexts."""

import argparse
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.sync_api import expect

from agents.tests import browser_s61

PRACTICE = "https://practice.test/"
CATALOG = {"week-01": ("C1", "P1"), "course-01": ("N1", "P2"), "grant-01": ("E1", "P1")}


def open_tab(browser, site, width, pages=None):
    context = browser.new_context(viewport={"width": width, "height": 880}, service_workers="block",
                                  has_touch=width == 375, is_mobile=width == 375)
    requests, errors = [], []

    def route(r):
        url = r.request.url
        if pages and url.startswith(PRACTICE):
            filename = url[len(PRACTICE):].split("?")[0] or "index.html"
            if filename in ["index.html", *(sid+".json" for sid in CATALOG)]:
                requests.append(filename)
                return r.fulfill(path=pages/filename)
        if not pages and url.startswith(site+"/"):
            return r.continue_()
        errors.append("unexpected outgoing request")
        r.abort()

    context.route("**/*", route)
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(8000)
    page.on("dialog", lambda d: d.accept())
    return context, page, requests, errors


def place(page, task, staff, window=1):
    loc = page.locator
    expect(loc("#d-task-select")).to_be_enabled()
    loc("#d-task-select").select_option(task)
    loc("#d-staff-select").select_option(staff)
    loc("#d-window-select").select_option(str(window))
    for key in ("assign", "save", "finalize"):
        target = loc(f'[data-action="{key}"]')
        expect(target).to_be_enabled()
        target.press("Enter")
    expect(loc('[data-action="save"]')).to_have_count(0)


def practice(browser, site, width, folder):
    for sid, (task, member) in CATALOG.items():
        ctx, page, requests, errors = open_tab(browser, site, width, folder)
        page.goto(PRACTICE)
        page.locator("#scenario-select").select_option(sid)
        page.locator("input[value=human_first]").check()
        page.locator("#start-run").click()
        expect(page.locator("#manual-board .d-version")).to_be_visible()
        assert requests == ["index.html"]
        url = page.url
        assert "?run=" in url
        page.reload()
        expect(page.locator("#manual-board .d-version")).to_be_visible()
        assert requests == ["index.html", "index.html"]
        place(page, task, member)
        assert requests[-1] == sid+".json"
        page.reload()
        expect(page.locator("#manual-board")).to_contain_text(task)
        stored = page.evaluate("JSON.parse(localStorage.getItem('vdept.practice.s32.'+new URL(location.href).searchParams.get('run'))).run")
        assert [p["plan_id"] for p in stored["proposals"]] == ["A", "B", "D"]
        assert not errors, errors
        ctx.close()
        fresh, tab, req, failures = open_tab(browser, site, width, folder)
        tab.goto(url)
        expect(tab.locator("#gate-body")).to_contain_text("404")
        assert req == ["index.html"] and not failures
        fresh.close()

        server, tab, _, problems = open_tab(browser, site, width)
        res = server.request.post(site+"/api/v2/runs", data={"scenario_id": sid, "mode": "human_first"},
                                  timeout=30000)
        assert res.status == 201 and not res.json()["proposals"]
        rid = res.json()["run_id"]
        tab.goto(site+"/?run="+rid)
        place(tab, task, member)
        other, page2, _, errs = open_tab(browser, site, width)
        page2.goto(tab.url)
        expect(page2.locator("#manual-board")).to_contain_text(task)
        state = other.request.get(site+"/api/v2/runs/"+rid).json()
        assert [p["metrics"] for p in stored["proposals"]] == [p["metrics"] for p in state["proposals"]]
        assert not problems and not errs, problems + errs
        server.close()
        other.close()
        print(width, sid, "local reload, separate profile, server and Pages A/B/D OK", flush=True)


def events(browser, site, width):
    for code in ("alert", "outage", "absence", "budget_cut", "urgent_task"):
        ctx, page, _, errors = open_tab(browser, site, width)
        runs = site + "/api/v2/runs"
        data = {"scenario_id": "grant-01", "mode": "human_first" if code == "absence" else "standard"}
        response = ctx.request.post(runs, data=data, timeout=30000)
        assert response.status == 201
        rid = response.json()["run_id"]
        url = runs + "/" + rid
        page.goto(site+"/?run="+rid)
        place(page, "E2", "P4", 2)
        if code == "outage":
            texts = ["Беремо за основу A. Чому грант не встигає?", "Погоджую U1",
                     "Запропонуйте варіант для G3", "Погоджую U2", "Завершую переговори"]
            for rev, text in enumerate(texts, 1):
                msg = dict(text=text, recipient="all", expected_revision=rev, turn_id=str(uuid4()))
                assert ctx.request.post(url+"/chat/messages", data=msg).status == 200
            page.reload()
        root = page.locator("#stage63")
        root.locator("[data-event="+code+"]").click()
        root.get_by_role("checkbox").check()
        root.locator(".ev-primary").click()
        root.locator("a").click()
        expect(root.locator("details")).to_be_visible()
        if data["mode"] == "human_first":
            expect(root.locator("article")).to_have_count(0)
        else:
            expect(root.locator("article")).to_have_count(4 if code == "outage" else 3)
        place(page, "E2", "P4", 2)
        expect(root.locator("article")).to_have_count(4 if code == "outage" else 3)
        if code == "outage":
            expect(root).to_contain_text("Ще не опубліковано")
        if code == "budget_cut":
            expect(root).to_contain_text("50,8")
            expect(root).to_contain_text("Бюджет · +2")
        if code == "urgent_task":
            expect(root).to_contain_text("5/7")
        page.locator("#decision-plan").select_option("A")
        page.locator("#decision-reason").fill("Контрольний приклад")
        page.locator("#decision-send").click()
        expect(root).to_contain_text("Затверджено план A")
        page.reload()
        expect(root).to_contain_text("Сильна сторона")
        expect(root).to_contain_text("Межі")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print(width, code, "new D, comparison and approved summary OK", flush=True)
        ctx.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=Path)
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()

    def exercise(browser, site, width):
        if args.pages:
            practice(browser, site, width, args.pages.resolve())
        events(browser, site, width)

    with patch.object(browser_s61, "exercise", exercise):
        browser_s61.main(args.python)
