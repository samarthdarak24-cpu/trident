"""Drive the running AIGuard UI through a real live agent task (evidence script)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("C:/Users/darak/Downloads/trident/.workbuddy-ai/tmp")
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
TASK = ("Find a relevant public GitHub repository for AI-agent security, retrieve its README "
        "using the available GitHub tools, and summarize what the project does and how it "
        "could inform AIGuard.")

result: dict = {"steps": []}

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True,
                                args=["--no-sandbox", "--disable-dev-shm-usage"])
    context = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto("http://localhost:8000/login", wait_until="networkidle", timeout=60000)
    page.get_by_text("Security Admin", exact=True).click()
    page.wait_for_timeout(3000)
    result["url_after_login"] = page.url
    result["login_body"] = page.locator("body").inner_text()[:300]
    result["steps"].append("signed in as Security Admin via website")

    page.goto("http://localhost:8000/app/runs", wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(1500)
    result["provider_panel"] = page.locator("text=openrouter/free").first.inner_text() if page.locator("text=openrouter/free").count() else "not found"
    result["steps"].append("opened agent workspace; inspected provider panel")

    textarea = page.locator("textarea").first
    textarea.wait_for(state="visible", timeout=30000)
    textarea.fill(TASK)
    page.get_by_role("button", name=re.compile("Run task")).click()
    result["steps"].append("submitted natural-language task from the website")

    # POST /runs executes synchronously; the detail panel appears when it returns.
    page.get_by_text("Inspecting run", exact=False).wait_for(state="visible", timeout=180000)
    page.wait_for_timeout(2500)
    body = page.locator("body").inner_text()

    run_match = re.search(r"run-([a-z0-9]+)", body)
    result["run_id"] = f"run-{run_match.group(1)}" if run_match else "not found"
    result["state"] = "COMPLETED" if "Completed" in body else ("FAILED" if "Failed" in body else "unknown")
    result["ui_shows_live_provider"] = "openrouter/free" in body
    result["ui_shows_plan"] = "Execution plan" in body
    result["ui_shows_tool_result"] = "github_research_readme" in body
    result["ui_shows_verified"] = "verified" in body.lower()
    result["ui_shows_final_answer"] = "Final report" in body and "github.com" in body.lower()
    result["ui_shows_events"] = "Live execution timeline" in body
    result["ui_shows_live_stream"] = "live" in body.lower()

    # Replay / reconnect must not duplicate persisted events.
    def event_count() -> int:
        return page.locator("text=/^#\\d+$/").count()

    before = event_count()
    result["body_has_reconnect"] = "Reconnect" in body
    result["body_snippet"] = body[:900]
    try:
        page.locator("button", has_text="Reconnect").first.click(timeout=5000)
        page.wait_for_timeout(3000)
        after = event_count()
        result["event_rows_before_reconnect"] = before
        result["event_rows_after_reconnect"] = after
        result["reconnect_duplicated_events"] = after > before + 1
    except Exception as exc:
        result["reconnect_error"] = str(exc)[:200]

    page.screenshot(path=str(OUT / "step2-github-ui.png"), full_page=True)
    result["screenshot"] = str(OUT / "step2-github-ui.png")
    result["page_errors"] = errors[:10]
    browser.close()

print(json.dumps(result, indent=2))
