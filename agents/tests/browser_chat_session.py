"""S5 · Offline Chromium check for a chat left open in another tab."""

import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

AGENTS = Path(__file__).resolve().parents[1]
ORIGIN = "https://department.example"


def verify(browser, width, denial):
    run_id = str(uuid4())
    path = "/api/v2/runs/" + run_id
    account = "head"
    errors = []

    def respond(route):
        url = urlsplit(route.request.url)
        if url.netloc != "department.example" or route.request.method != "GET":
            errors.append("unexpected request")
            return route.abort()
        if url.path == "/chat":
            html = (AGENTS / "chat.html").read_text(encoding="utf-8")
            return route.fulfill(content_type="text/html; charset=utf-8", body=html.replace("__RUN__", run_id))
        if url.path in ("/chat/chat.css", "/chat/chat.js"):
            return route.fulfill(path=AGENTS / url.path.split("/")[-1])
        if url.path.startswith("/assets/"):
            # This test also runs without the web PR.
            return route.fulfill(status=204)
        if url.path == "/api/v2/me":
            if account == "expired":
                return route.fulfill(status=401, json={"detail": "unauthenticated"})
            return route.fulfill(json={"my_role": account})
        common = dict(run_id=run_id, revision=1)
        if url.path == path:
            return route.fulfill(json=dict(**common, my_role="head", plans_visible=True, proposals=[],
                                           scenario=dict(id="grant-01", title="Test", budget=12,
                                                         windows=[1], staff=[])))
        if url.path == path + "/chat":
            message = dict(seq=1, author="head", recipient="all", kind="message", text="synthetic")
            return route.fulfill(json=dict(**common, messages=[message], pending=None, working_plan=None,
                                           negotiation=dict(status="ready", base_plan_id=None)))
        return route.abort()

    context = browser.new_context(viewport={"width": width, "height": 850}, service_workers="block")
    try:
        context.route("**/*", respond)
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
        page.goto(ORIGIN + "/chat?run=" + run_id)
        expect(page.locator("#thread article")).to_have_count(1)
        page.fill("#message", "draft")
        page.evaluate("window.dispatchEvent(new Event('pagehide'))")
        expect(page.locator("main")).to_be_hidden()
        page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))")
        expect(page.locator("#message")).to_be_visible()
        expect(page.locator("#message")).to_have_value("draft")
        account = denial
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(page.locator("#notice")).to_be_visible()
        expect(page.locator("#notice")).not_to_be_empty()
        expect(page.locator(".layout")).to_be_hidden()
        expect(page.locator("#thread")).to_be_empty()
        expect(page.locator("#offer")).to_be_empty()
        expect(page.locator("#message")).to_have_value("")
        if denial == "expired":
            expect(page.locator("#notice a")).to_have_attribute("href", "/auth/login?page=chat&run=" + run_id)
        else:
            expect(page.locator("#notice a")).to_have_count(0)
        assert not errors, errors
    finally:
        context.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        try:
            for size in (375, 1280):
                for loss in ("expired", "education"):
                    verify(chromium, size, loss)
                    print("PASS", size, loss)
        finally:
            chromium.close()
