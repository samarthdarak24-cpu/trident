"""Step 4: verify persisted evidence survives refresh and reconnect without duplication."""
from __future__ import annotations

import json

from playwright.sync_api import sync_playwright

CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
RUN = "run-96b3b789"
res: dict = {}

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1440, "height": 1000}).new_page()
    pg.goto("http://localhost:8000/login", wait_until="networkidle", timeout=60000)
    pg.get_by_text("Security Admin", exact=True).click()
    pg.wait_for_timeout(3000)
    pg.goto(f"http://localhost:8000/app/runs?run={RUN}", wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(2500)
    res["deep_link_opened"] = f"Inspecting run {RUN}" in pg.locator("body").inner_text()
    res["rows_initial"] = pg.locator("text=/^#\\d+$/").count()

    pg.reload(wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(2500)
    res["detail_after_refresh"] = f"Inspecting run {RUN}" in pg.locator("body").inner_text()
    res["rows_after_refresh"] = pg.locator("text=/^#\\d+$/").count()

    try:
        pg.locator("button", has_text="Reconnect").first.click(timeout=8000)
        pg.wait_for_timeout(3000)
    except Exception as exc:
        res["reconnect_error"] = str(exc)[:120]
    res["rows_after_reconnect"] = pg.locator("text=/^#\\d+$/").count()
    res["duplicated"] = res["rows_after_reconnect"] > res["rows_after_refresh"]
    pg.screenshot(path="C:/Users/darak/Downloads/trident/.workbuddy-ai/tmp/step4-final-persistence.png", full_page=True)
    b.close()

print(json.dumps(res, indent=2))
