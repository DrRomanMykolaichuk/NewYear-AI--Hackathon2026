"""Run with python -m web.tests.browser_s61_live from the repository root."""
import sys
from unittest.mock import patch
from playwright.sync_api import expect
from agents.tests import browser_s61


def exercise(browser, site, width):
    ctx = browser.new_context(viewport={"width": width, "height": 850}, service_workers="block")
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(site + "/") else r.abort())
    a, b = ctx.new_page(), ctx.new_page()
    errors, keys, created = [], [], []
    for page in (a, b):
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.set_default_timeout(15000)

    def interrupt(route):
        keys.append(route.request.headers["idempotency-key"])
        if width == 375 and len(keys) == 1:
            return route.abort()
        result = route.fetch(timeout=30000)
        assert result.status == 201, result.status
        created.append(result.json()["run_id"])
        if width == 1280:
            return route.abort()
        route.fulfill(response=result)

    a.route("**/api/v2/runs", interrupt)
    a.goto(site + "/")
    a.locator('[data-scenario="grant-01"]').click()
    a.locator("#start-run").click()
    recover = a.get_by_text("Відновити спробу", exact=True)
    recover.wait_for(timeout=30000)
    a.reload()
    recover.click()
    if width == 375:
        a.get_by_text("Повторити той самий запит", exact=True).click()
    a.locator(".d-version").wait_for()
    assert len(set(keys)) == len(created) == 1
    assert a.url == site + "/?run=" + created[0]
    b.goto(a.url)
    b.locator(".d-version").wait_for()

    def click(page, action):
        page.locator('[data-action="' + action + '"]').click()

    click(b, "copyB")
    expect(b.locator(".d-version")).to_contain_text("B")
    click(a, "copyA")
    click(a, "save")
    expect(b.locator('[data-action="keep"]')).to_be_visible(timeout=5000)
    expect(b.locator('[data-action="finalize"]')).to_be_disabled()

    def lose_final(route):
        response = route.fetch()
        assert response.status == 200
        route.abort()

    a.route("**/manual/finalize", lose_final)
    click(a, "finalize")
    expect(a.locator(".d-conflict")).to_contain_text("збігається", timeout=5000)
    expect(b.locator(".d-conflict pre")).to_have_count(2, timeout=5000)
    current = ctx.request.get(site + "/api/v2/runs/" + created[0]).json()
    assert current["revision"] == 1 and current["manual"]["source"] == "A"
    a.locator("#chat-link").click()
    expect(a).to_have_url(site + "/chat?run=" + created[0])
    assert not errors, errors
    print(width, "live recovery, two tabs, lost finalize, match and divergence OK")
    ctx.close()


if __name__ == "__main__":
    with patch.object(browser_s61, "exercise", exercise):
        browser_s61.main(sys.executable)
