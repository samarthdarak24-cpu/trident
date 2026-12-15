"""Baseline route + responsive smoke audit via real browser."""
from __future__ import annotations

import json

from playwright.sync_api import sync_playwright

CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
PUBLIC = ["/", "/how-it-works", "/platform", "/faq", "/login", "/register", "/forgot-password"]
APP = ["/app", "/app/runs", "/app/gateway", "/app/approvals", "/app/audit", "/app/agents",
       "/app/tools", "/app/policies", "/app/connectors", "/app/providers", "/app/reports",
       "/app/tests", "/app/settings", "/app/users", "/app/workspace", "/app/integrations"]
VIEWPORTS = [(1920, 1080), (1440, 900), (1280, 800), (1024, 768), (768, 1024), (390, 844)]

res: dict = {"public": {}, "app": {}, "responsive": {}}

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errors: list[str] = []
    bad: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
    pg.on("response", lambda r: bad.append(f"{r.status} {r.url.split('/api/v1')[-1]}") if "/api/v1" in r.url and r.status >= 400 else None)

    def visit(path: str, bucket: dict):
        errors.clear(); bad.clear()
        pg.goto("http://localhost:8000" + path, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(1800)
        bucket[path] = {
            "url": pg.url.replace("http://localhost:8000", ""),
            "text": len(pg.locator("body").inner_text()),
            "errors": list(errors),
            "http_errors": sorted(set(bad))[:6],
        }

    for path in PUBLIC:
        visit(path, res["public"])

    # Log in as admin
    pg.goto("http://localhost:8000/login", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(1800)
    pg.get_by_text("Security Admin", exact=True).click()
    pg.wait_for_timeout(3500)
    for path in APP:
        visit(path, res["app"])

    # Responsive overflow checks on key pages
    for vw, vh in VIEWPORTS:
        pg.set_viewport_size({"width": vw, "height": vh})
        key = f"{vw}x{vh}"
        res["responsive"][key] = {}
        for path in ["/app", "/app/runs", "/app/audit", "/app/approvals"]:
            pg.goto("http://localhost:8000" + path, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(1400)
            overflow = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            res["responsive"][key][path] = {"h_overflow": overflow, "errors": len(errors)}
    b.close()

print(json.dumps(res, indent=1))
