"""S6.2. Перевірка на обох ширинах з FastAPI, MCP, PostgreSQL та синтетичною роллю head."""

import sys
from unittest.mock import patch

from playwright.sync_api import expect
from agents.tests import browser_s61


def exercise(browser, site, width):
    ctx = browser.new_context(viewport={"width": width, "height": 850}, service_workers="block",
                              has_touch=width == 375, is_mobile=width == 375)
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(site + "/") else r.abort())
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(10000)
    result = ctx.request.post(site+"/api/v2/runs", data={"scenario_id": "grant-01"}, timeout=30000)
    assert result.status == 201
    rid = result.json()["run_id"]
    api = site+"/api/v2/runs/"+rid
    board = site+"/?run="+rid
    page.goto(board)
    loc = page.locator
    expect(loc("#manual-board .d-version")).to_be_visible()
    expect(loc(".department-emblem img")).to_be_visible()
    assert loc(".department-emblem img").evaluate("x => x.naturalWidth === 1600")
    loc("#chat-link").click()
    expect(page).to_have_url(site+"/chat?run="+rid)
    expect(loc("header .brand img")).to_be_visible()

    def send(number, text=None):
        if text:
            loc("#message").fill(text)
        else:
            loc("#insert-example").click()
        loc("#send").click()
        expect(loc("#thread article.head")).to_have_count(number)

    send(1)
    expect(loc("#thread")).to_contain_text("U1")
    send(2)
    for pid in ("P1", "P2", "P3", "P4", "P5"):
        expect(loc("#thread article."+pid).last).to_be_visible()
    send(3, "Погоджую U1")
    send(4)
    expect(loc("#thread article.P2").last).to_contain_text("E1")
    send(5, "Запропонуйте варіант для G3")
    send(6, "Погоджую U2")
    send(7, "Завершую переговори")
    expect(loc("#closed")).to_be_visible()
    loc('header a[href^="/?run="]').click()
    expect(page).to_have_url(board)
    expect(loc("#manual-board .d-version")).to_be_visible()
    expect(loc('#decision-plan option[value="C"]')).to_have_count(1)
    loc('[data-key="step-4"]').click()
    loc('[data-act="load"]').click()
    scores = loc(".lab-score strong")
    expect(scores).to_have_text(["55,0", "39,2", "80,0"])
    for k in ("ontime", "coverage", "reserve", "balance"):
        loc('[data-weight="'+k+'"]').fill("100" if k == "ontime" else "0")
    loc('[data-act="preview"]').click()
    expect(scores).to_have_text(["66,7", "50,0", "100,0"])
    assert ctx.request.get(api).json()["revision"] == 7
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    loc("#decision-plan").select_option("C")
    loc("#decision-reason").fill("Усі пріоритети вчасно")
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_response(lambda r: r.url == api+"/turns") as response:
        loc("#decision-send").click()
    assert response.value.status == 200
    page.reload()
    expect(loc("#final")).to_contain_text("Усі пріоритети вчасно")
    state = ctx.request.get(api).json()
    assert state["result"]["plan_id"] == "C" and state["revision"] == 8
    assert not errors, errors
    ctx.close()
    print(width, "emblem, chat, two polls, U1/U2, C, weights, approval, same UUID OK")


if __name__ == "__main__":
    with patch.object(browser_s61, "exercise", exercise):
        browser_s61.main(sys.argv[1] if len(sys.argv) > 1 else sys.executable)
