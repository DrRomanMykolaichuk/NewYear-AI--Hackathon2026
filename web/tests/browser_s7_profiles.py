"""T52 server complement and dialogue source labels. Synthetic head only."""
import sys
from unittest.mock import patch
from playwright.sync_api import expect
from agents.tests import browser_s61
from agents.tests.integration_s62 import POLL


def exercise(browser, site, width):
    def tab():
        ctx = browser.new_context(viewport={"width":width, "height":830}, service_workers="block")
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(site+"/") else r.abort())
        page = ctx.new_page()
        page.set_default_timeout(12000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        return page

    errors = []
    p = tab()
    for sid in ("week-01", "grant-01", "course-01"):
        api = site+"/api/v2/runs"
        result = p.request.post(api,data={"scenario_id":sid,"mode":"human_first"})
        assert result.ok and result.json()["proposals"] == []
        rid = result.json()["run_id"]
        url = site+"/?run="+rid
        for page in (p,tab()):
            page.goto(url)
            page.reload()
            expect(page.locator("#manual-board .d-version")).to_be_visible()
            assert page.locator("[data-plan]").count()==0
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            state = page.request.get(api+"/"+rid).json()
            assert state["scenario"]["id"]==sid and not state["plans_visible"] and not state["proposals"]
            if page!=p:
                page.context.close()
        print("T52 server",width,sid,"OK",flush=True)

    run = p.request.post(api,data={"scenario_id":"grant-01"})
    assert run.ok
    p.goto(site+"/?run="+run.json()["run_id"])
    expect(p.locator("#chat-link")).to_be_visible()
    p.locator("#chat-link").press("Enter")
    for n, text in enumerate(("Обираю A",POLL,"Погоджую U1",POLL),1):
        p.locator("#message").fill(text)
        expect(p.locator("#send")).to_be_enabled()
        p.locator("#send").press("Enter")
        expect(p.locator("#thread article.head")).to_have_count(n)
        if text==POLL:
            for actor in ("P1","P2","P3","P4","P5"):
                response = p.locator("#thread article."+actor).last
                expect(response.locator("small")).to_contain_text("За правилами")
                assert response.locator("p").inner_text().strip()
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors,errors
    p.context.close()
    print("Rules labels before and after U1",width,"OK",flush=True)


if __name__=="__main__":
    with patch.object(browser_s61,"exercise",exercise):
        browser_s61.main(sys.executable)
