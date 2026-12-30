"""Local browser -> FastAPI -> stdio MCP -> temporary PostgreSQL. Rules only."""
import sys
from unittest.mock import patch
from playwright.sync_api import expect
from agents.tests import browser_s61
from agents.tests.integration_s62 import vote


def exercise(browser, site, width):
    ctx = browser.new_context(viewport={"width": width, "height": 830}, service_workers="block")
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(site+"/") else r.abort())
    p = ctx.new_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("dialog", lambda d: d.accept())
    p.set_default_timeout(12000)
    api = site+"/api/v2/runs"
    for code in ("budget_cut", "urgent_task", "absence", "alert", "outage"):
        created = ctx.request.post(api, data={"scenario_id":"grant-01"})
        assert created.ok, created.status
        parent = created.json()["run_id"]
        p.goto(site+"/?run="+parent)
        for action in ("copyA", "save", "finalize"):
            button = p.locator('[data-action="'+action+'"]')
            expect(button).to_be_enabled()
            button.press("Enter")
        stage = p.locator("#stage63")
        choice = stage.locator("[data-event="+code+"]")
        choice.focus()
        expect(choice).to_be_focused()
        assert choice.evaluate("el=>getComputedStyle(el).outlineStyle!=='none'")
        p.keyboard.press("Enter")
        expect(choice).to_be_focused()
        stage.locator("input").focus()
        p.keyboard.press("Space")
        p.keyboard.press("Tab")
        expect(stage.locator("button.ev-primary")).to_be_focused()
        stage.locator("button.ev-primary").press("Enter")
        link = stage.locator("a")
        expect(link).to_be_visible()
        expect(link).to_be_focused()
        child = link.get_attribute("href").split("=")[1]
        assert child != parent and p.url.endswith(parent)
        link.press("Enter")
        expect(stage.locator("details")).to_be_visible()
        expect(stage.locator("article")).to_have_count(3)
        expect(stage).to_contain_text("Ще не опубліковано")
        if code == "budget_cut":
            for text in ("+2", "50,8", "адаптації —"):
                expect(stage).to_contain_text(text)
            for action in ("copyA", "save", "finalize"):
                button = p.locator('[data-action="'+action+'"]')
                expect(button).to_be_enabled()
                button.press("Enter")
            expect(stage).not_to_contain_text("Ще не опубліковано")
            expect(stage.locator("article")).to_have_count(3)
            result = ctx.request.post(api+"/"+child+"/turns", data=vote(1))
            assert result.ok, result.status
            p.reload()
            expect(stage).to_contain_text("Затверджено план A")
            expect(stage).to_contain_text("однієї синтетичної вправи")
        if code == "urgent_task":
            expect(stage).to_contain_text("X1")
            expect(stage).to_contain_text("/7")
            expect(stage).to_contain_text("Спільні пріоритети вчасно (без X1)")
            p.locator("[data-lang=en]").press("Enter")
            expect(stage).to_contain_text("Shared priorities on time (without X1)")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            p.locator("[data-lang=uk]").press("Enter")
        if code == "outage":
            expect(stage).to_contain_text("адаптації 0,0")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        print("PASS", width, code, flush=True)
    ctx.close()


if __name__ == "__main__":
    with patch.object(browser_s61, "exercise", exercise):
        browser_s61.main(sys.executable)
