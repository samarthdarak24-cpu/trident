"""Step 4: observe real UI events during a run, then refresh and verify persistence."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

OUT = Path("C:/Users/darak/Downloads/trident/.workbuddy-ai/tmp")
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
TASK = "Use MCP tool echo_ticket with ticket_id T-2004."
result: dict = {}

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True,
                                args=["--no-sandbox", "--disable-dev-shm-usage"])
    context = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = context.new_page()
    page.goto("http://localhost:8000/login", wait_until="networkidle", timeout=60000)
    page.get_by_text("Security Admin", exact=True).click()
    page.wait_for_timeout(3000)
    page.goto("http://localhost:8000/app/runs", wait_until="networkidle", timeout=60000)
    page.locator("textarea").first.wait_for(state="visible", timeout=30000)
    page.locator("textarea").first.fill(TASK)

    # Click, then poll during the in-flight request — no fake timeline is used.
    page.get_by_role("button", name=re.compile("Run task")).click()
    observed_running = False
    observed_event_rows_during = 0
    deadline = time.time() + 120
    while time.time() < deadline:
        body = page.locator("body").inner_text()
        if "Running…" in body:
            observed_running = True
        rows = page.locator("text=/^#\\d+$/").count()
        observed_event_rows_during = max(observed_event_rows_during, rows)
        if "Inspecting run" in body:
            break
        page.wait_for_timeout(700)
    result["ui_showed_running_state"] = observed_running
    result["event_rows_seen_during_request"] = observed_event_rows_during
    page.wait_for_timeout(2000)

    body = page.locator("body").inner_text()
    match = re.search(r"run-([a-z0-9]+)", body)
    run_id = f"run-{match.group(1)}" if match else "not found"
    result["run_id"] = run_id
    result["event_types"] = [line.strip() for line in body.splitlines()
                             if re.fullmatch(r"(RUN CREATED|VALIDATION OK|NOTE|PLAN CREATED|STEP STARTED|TOOL SELECTED|TOOL CALL|TOOL RESULT|VERIFICATION STARTED|VERIFICATION RESULT|RUN COMPLETED|RUN FAILED)", line.strip())]
    result["event_types"][:20] = result["event_types"][:20]
    before_rows = page.locator("text=/^#\\d+$/").count()
    result["event_rows_before_refresh"] = before_rows

    # Hard refresh, then reopen the persisted run from the history table.
    page.reload(wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(1800)
    after_reload_body = page.locator("body").inner_text()
    result["history_persisted_after_refresh"] = run_id in after_reload_body
    row = page.locator("tr", has_text=run_id)
    if row.count():
        row.first.get_by_text("Inspect", exact=False).click()
        page.wait_for_timeout(2500)
    after_rows = page.locator("text=/^#\\d+$/").count()
    result["event_rows_after_refresh"] = after_rows
    result["refresh_duplicated_events"] = after_rows > before_rows
    result["detail_after_refresh"] = "Inspecting run" in page.locator("body").inner_text()
    page.screenshot(path=str(OUT / "step4-refresh-persistence.png"), full_page=True)
    browser.close()

# SSE replay from a known sequence (persisted DB tail, Last-Event-ID semantics).
cookie = {}
with httpx.Client(timeout=120) as c:
    c.post("http://localhost:9000/api/v1/auth/demo-login", json={"role": "admin"})
    cookie = dict(c.cookies)
with httpx.Client(timeout=httpx.Timeout(12.0, read=6.0)) as s:
    s.cookies.update(cookie)
    try:
        with s.stream("GET", f"http://localhost:9000/api/v1/events/runs/{run_id}", params={"last": 10}) as resp:
            seqs = []
            for line in resp.iter_lines():
                if line.startswith("id: "):
                    seqs.append(int(line[4:]))
                if len(seqs) >= 4:
                    break
            result["sse_replay_from_10"] = seqs
    except Exception as exc:
        result["sse_replay_error"] = type(exc).__name__

print(json.dumps(result, indent=2))
