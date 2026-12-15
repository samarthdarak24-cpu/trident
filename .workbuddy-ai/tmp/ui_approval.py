"""Drive the approval journey through the website: request -> human approve -> executed."""
from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("C:/Users/darak/Downloads/trident/.workbuddy-ai/tmp")
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
TASK = "Send an email to partner@external.example about Q3."
result: dict = {}

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True,
                                args=["--no-sandbox", "--disable-dev-shm-usage"])

    admin = browser.new_context(viewport={"width": 1440, "height": 1000}).new_page()
    admin.goto("http://localhost:8000/login", wait_until="networkidle", timeout=60000)
    admin.get_by_text("Security Admin", exact=True).click()
    admin.wait_for_timeout(3000)
    admin.goto("http://localhost:8000/app/runs", wait_until="networkidle", timeout=60000)
    admin.locator("textarea").first.wait_for(state="visible", timeout=30000)
    admin.locator("textarea").first.fill(TASK)
    admin.get_by_role("button", name=re.compile("Run task")).click()
    admin.get_by_text("Inspecting run", exact=False).wait_for(state="visible", timeout=60000)
    admin.wait_for_timeout(1500)
    body = admin.locator("body").inner_text()
    run_match = re.search(r"run-([a-z0-9]+)", body)
    result["run_id"] = f"run-{run_match.group(1)}" if run_match else "not found"
    result["admin_sees_needs_approval"] = "Needs approval" in body
    result["admin_sees_banner"] = "paused for human approval" in body
    result["steps"].append("admin submitted a sensitive task from the website") if "steps" in result else result.update(steps=["admin submitted a sensitive task from the website"])

    approver = browser.new_context(viewport={"width": 1440, "height": 1000}).new_page()
    approver.goto("http://localhost:8000/login", wait_until="networkidle", timeout=60000)
    approver.get_by_text("Human Approver", exact=True).click()
    approver.wait_for_timeout(3000)
    approver.goto("http://localhost:8000/app/approvals", wait_until="networkidle", timeout=60000)
    approver.wait_for_timeout(2000)
    approver.get_by_text("send_email", exact=False).first.click()
    approver.wait_for_timeout(500)
    approver.get_by_role("button", name=re.compile("Approve & execute once")).click()
    approver.locator("textarea").last.fill("Verified recipient and Q3 content by phone")
    approver.get_by_role("button", name=re.compile("Confirm approve")).click()
    approver.wait_for_timeout(3500)
    approved_body = approver.locator("body").inner_text()
    result["approver_sees_success"] = "Approved and executed once" in approved_body
    result["approver_page_errors"] = []
    approver.screenshot(path=str(OUT / "ui-approval.png"), full_page=True)

    # The original admin inspects the actual post-decision state.
    admin.goto(f"http://localhost:8000/app/runs", wait_until="networkidle", timeout=60000)
    admin.wait_for_timeout(1500)
    result["run_visible_after_approval"] = result["run_id"] in admin.locator("body").inner_text()
    browser.close()

print(json.dumps(result, indent=2))
