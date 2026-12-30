"""Приватний T53–T54. Python з Playwright + локальний Chromium, окрема venv для застосунку."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def exercise(browser, site, width):
    context = browser.new_context(viewport={"width": width, "height": 835}, service_workers="block",
                                  has_touch=width == 375, is_mobile=width == 375)
    context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(site + "/") else r.abort())
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(10000)
    response = context.request.post(site + "/api/v2/runs", data={"scenario_id": "grant-01"}, timeout=30000)
    assert response.status == 201, response.status
    rid = response.json()["run_id"]
    board = site + "/?run=" + rid
    page.goto(board)
    # Під час читання D дошка навмисно перехоплює перехід у чат.
    expect(page.locator("#manual-board .d-version")).to_be_visible()
    page.locator("#chat-link").click()
    expect(page).to_have_url(site + "/chat?run=" + rid)
    thread = page.locator("#thread")
    field = page.locator("#message")
    submit = page.locator("#send")
    sample = "Беремо за основу A. Чому грант не встигає?"

    def send(text, count):
        field.fill(text)
        submit.click()
        expect(thread.locator("article.head")).to_have_count(count)
        expect(field).to_have_value("")
        expect(field).to_be_enabled()

    expect(submit).to_be_disabled()
    send(f"Наприклад, «{sample}»", 1)
    expect(thread.locator("article").last).to_contain_text("Вставити приклад")
    send("Напишіть кожен чи погоджуєтесь або пропозиції", 2)
    expect(thread.locator("article").last).to_contain_text("спільну основу")
    page.locator("#insert-example").click()
    expect(field).to_have_value(sample)
    expect(thread.locator("article.head")).to_have_count(2)
    expect(field).to_be_editable()
    submit.click()
    expect(thread.locator("article.head")).to_have_count(3)
    for item in ("Основа A", "G1, G3", "першому вікні", "U1"):
        expect(thread).to_contain_text(item)
    page.locator("#recipient").select_option("P2")
    send("Чи можете взяти E1?", 4)
    send("А до першого строку?", 5)
    expect(thread.locator("article.P2").last).to_contain_text("E1")
    expect(thread.locator("article.P2").last).to_contain_text("4 год")
    page.reload()
    expect(thread.locator("article.head")).to_have_count(5)
    expect(thread.locator("article.P2").last).to_contain_text("E1")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator('header a[href^="/?run="]').click()
    expect(page).to_have_url(board)
    expect(page.locator("#manual-board .d-version")).to_be_visible()
    expect(page.locator("#chat-link")).to_have_attribute("href", "/chat?run=" + rid)
    assert not errors, errors
    context.close()
    print(f"{width}px: board, example, A, U1, P2, recovery, same run OK")


def main(app_python):
    with tempfile.TemporaryDirectory(prefix="s61-browser-") as tmp, socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        site = f"http://127.0.0.1:{listener.getsockname()[1]}"
        env = {k: os.environ[k] for k in ("PATH", "PORTABLE_PG_BIN", "PYTHONPATH") if k in os.environ}
        env.update(HOME=tmp, DEPARTMENT_PG_HOME=str(Path(tmp) / "pg"), AGENTS_S2_ROLE="head",
                   AGENTS_CHAT_PROVIDER="rules", PYTHONDONTWRITEBYTECODE="1")
        fd = listener.fileno()
        server = subprocess.Popen([app_python, "-m", "uvicorn", "agents.app:app", "--fd", str(fd),
                                   "--no-access-log"], cwd=ROOT, env=env, pass_fds=(fd,))
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Private server stopped")
                if listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN):
                    break
                time.sleep(0.1)
            else:
                raise TimeoutError(urlsplit(site).hostname)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN") or shutil.which("chromium"),
                                             args=["--disable-background-networking"])
                for width in (375, 1280):
                    exercise(browser, site, width)
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=30)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else sys.executable)
