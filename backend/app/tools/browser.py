"""Restricted Playwright browser adapter.

Safe defaults: disabled unless explicitly enabled, https-only, explicit domain
allowlist, isolated context, no credentials, no CAPTCHA bypass. Execution still
crosses the AIGuard gateway and sensitive form submission requires approval.
"""
from __future__ import annotations

import base64
import re
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import ApiError
from app.tools.registry import ToolSpec
from app.webhooks import assert_public_url

_KNOWN_EXECUTABLES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
)


class BrowserAdapter:
    name = "playwright-browser"

    def executable(self) -> str | None:
        if settings.browser_executable:
            return settings.browser_executable if Path(settings.browser_executable).exists() else None
        for candidate in _KNOWN_EXECUTABLES:
            if Path(candidate).exists():
                return candidate
        return None

    def status(self) -> dict:
        ready = False
        error = None
        executable = self.executable()
        if not settings.enable_browser:
            error = "ENABLE_BROWSER is false"
        elif not settings.browser_allowed_domains:
            error = "BROWSER_ALLOWED_DOMAINS is empty — no domain is permitted"
        elif not executable:
            error = "No permitted browser executable was found"
        else:
            try:
                import playwright.sync_api  # noqa: F401
                ready = True
            except Exception as exc:
                error = f"playwright unavailable: {type(exc).__name__}: {exc}"
        return {
            "available": ready, "enabled": settings.enable_browser,
            "allowed_domains": list(settings.browser_allowed_domains),
            "executable": executable, "error": error,
            "note": "Isolated sessions, https-only, domain allowlist, no credentials, "
                    "no CAPTCHA bypass, no sensitive form submission without approval.",
        }

    def _launch(self):
        status = self.status()
        if not status["available"]:
            raise ApiError(503, f"Browser automation is unavailable: {status['error']}")
        from playwright.sync_api import sync_playwright
        manager = sync_playwright().start()
        browser = manager.chromium.launch(
            headless=True, executable_path=status["executable"], args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        return manager, browser

    def probe(self) -> dict:
        """Actually launch the browser and render a local data URL. No network."""
        manager, browser = self._launch()
        logs: list[dict] = []
        try:
            context = browser.new_context()
            page = context.new_page()
            page.goto("data:text/html,<title>aiguard-probe</title><h1>aiguard-browser-probe</h1>", wait_until="domcontentloaded")
            text = page.locator("body").inner_text()
            logs.append({"stage": "launch", "ok": True})
            logs.append({"stage": "render", "ok": "aiguard-browser-probe" in text})
            return {"ok": "aiguard-browser-probe" in text, "browser": browser.version, "text": text[:200], "logs": logs}
        finally:
            browser.close()
            manager.stop()

    def capture(self, *, url: str, selector: str | None = None, screenshot: bool = False) -> dict:
        """Navigate to an allowed public page and extract structured information."""
        assert_public_url(url, settings.browser_allowed_domains)
        manager, browser = self._launch()
        evidence: dict = {"url": url, "navigation": [], "allowed_domains": list(settings.browser_allowed_domains), "logs": []}
        try:
            context = browser.new_context()
            page = context.new_page()
            response = page.goto(url, wait_until="domcontentloaded", timeout=settings.tool_timeout_seconds * 1000)
            evidence["navigation"].append({"url": page.url, "status": response.status if response else None})
            # A CSS selector may match several elements (e.g. every <p>). Playwright's
            # strict mode would fail the whole extraction; take the first match so a
            # readable selector works predictably. The selector is still bounded by
            # the same allowlist and timeout, and no navigation is performed here.
            evidence["text"] = (
                page.locator(selector).first.inner_text(timeout=settings.tool_timeout_seconds * 1000)
                if selector else page.locator("body").inner_text()
            )[:12000]
            evidence["title"] = page.title()[:300]
            if screenshot:
                raw = page.screenshot(full_page=False)
                evidence["screenshot_bytes"] = len(raw)
                evidence["screenshot_base64"] = base64.b64encode(raw[:48000]).decode("ascii")
                evidence["screenshot_note"] = "Base64 is truncated at 48 KB to avoid oversized evidence."
            evidence["logs"].append({"stage": "navigate", "status": response.status if response else None})
            context.close()
            return evidence
        finally:
            browser.close()
            manager.stop()

    def fill_form(self, *, url: str, fields: dict, submit: bool = False) -> dict:
        """Fill fields on an allowed page. Submission is distinct and high risk."""
        assert_public_url(url, settings.browser_allowed_domains)
        if not isinstance(fields, dict) or not fields or len(fields) > 20:
            raise ApiError(400, "Provide 1-20 form fields.")
        manager, browser = self._launch()
        try:
            context = browser.new_context()
            page = context.new_page()
            response = page.goto(url, wait_until="domcontentloaded", timeout=settings.tool_timeout_seconds * 1000)
            filled = []
            for selector, value in fields.items():
                if not isinstance(selector, str) or not re.match(r"^[a-zA-Z0-9_#:.\[\]='\s-]{1,120}$", selector):
                    raise ApiError(400, "Unsupported selector.")
                page.locator(selector).first.fill(str(value)[:500])
                filled.append(selector)
            evidence = {"url": page.url, "status": response.status if response else None,
                        "filled": filled, "submitted": False, "logs": [{"stage": "fill", "fields": len(filled)}]}
            if submit:
                # Submitting is only reachable through an approval-bound high-risk tool.
                page.locator("form").first.evaluate("form => form.submit()")
                evidence["submitted"] = True
                evidence["logs"].append({"stage": "submit", "url": page.url})
            context.close()
            return evidence
        finally:
            browser.close()
            manager.stop()


browser_adapter = BrowserAdapter()


def browser_tool_specs() -> list[ToolSpec]:
    common = {"type": "object", "properties": {
        "url": {"type": "string", "pattern": "^https://"},
        "selector": {"type": "string"},
        "screenshot": {"type": "boolean"},
    }, "required": ["url"], "additionalProperties": False}
    return [
        ToolSpec(
            name="browser_extract", description="Extract text from an allowed public https page using an isolated browser.",
            input_schema=common, risk="low", provider="playwright", permission="read_public_data",
            handler=lambda args: browser_adapter.capture(
                url=args.get("url", ""), selector=args.get("selector"), screenshot=bool(args.get("screenshot"))
            ),
            timeout_seconds=settings.tool_timeout_seconds + 10, tags=["external", "browser", "restricted"],
        ),
        ToolSpec(
            name="browser_fill_form", description="Fill fields on an allowed page. Submission requires explicit approval.",
            input_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "pattern": "^https://"},
                    "fields": {"type": "object", "minProperties": 1, "maxProperties": 20},
                    "submit": {"type": "boolean"},
                },
                "required": ["url", "fields"], "additionalProperties": False,
            },
            risk="high", provider="playwright", permission="write_browser_form",
            handler=lambda args: browser_adapter.fill_form(
                url=args.get("url", ""), fields=args.get("fields") or {}, submit=bool(args.get("submit"))
            ),
            timeout_seconds=settings.tool_timeout_seconds + 10, tags=["external", "browser", "approval-required"],
        ),
    ]


def browser_tool_spec() -> ToolSpec:
    return browser_tool_specs()[0]
