"""Step 1: run the OpenRouter connection test from the actual provider UI."""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("C:/Users/darak/Downloads/trident/.workbuddy-ai/tmp")
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
result: dict = {}

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True,
                                args=["--no-sandbox", "--disable-dev-shm-usage"])
    page = browser.new_context(viewport={"width": 1440, "height": 1000}).new_page()
    page.goto("http://localhost:8000/login", wait_until="networkidle", timeout=60000)
    page.get_by_text("Security Admin", exact=True).click()
    page.wait_for_timeout(3000)
    page.goto("http://localhost:8000/app/providers", wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(2000)
    before = page.locator("body").inner_text()
    result["before_has_connected_tested"] = "Connected and tested" in before
    result["before_has_openrouter"] = "openrouter" in before

    # Click the Test connection button in the OpenRouter card (AI provider selection panel).
    cards = page.locator("div", has_text="openrouter")
    buttons = page.get_by_role("button", name="Test connection")
    result["test_buttons"] = buttons.count()
    # The AI provider section lists OpenRouter; its test button is the second in DOM order.
    clicked = False
    for i in range(buttons.count()):
        btn = buttons.nth(i)
        try:
            text = btn.evaluate("(el) => el.closest('div')?.parentElement?.innerText || ''")
        except Exception:
            text = ""
        if "openrouter" in text.lower():
            btn.click()
            clicked = True
            break
    if not clicked and buttons.count() >= 2:
        buttons.nth(1).click()
        clicked = True
    result["clicked"] = clicked
    page.wait_for_timeout(12000)
    after = page.locator("body").inner_text()
    result["after_has_connected_tested"] = "Connected and tested" in after
    result["after_has_live_request"] = "Live free-model request succeeded" in after
    result["visible_status_lines"] = [line for line in after.splitlines() if "openrouter" in line.lower() or "tested" in line.lower()][:15]
    page.screenshot(path=str(OUT / "step1-provider-ui.png"), full_page=True)
    browser.close()

print(json.dumps(result, indent=2))
