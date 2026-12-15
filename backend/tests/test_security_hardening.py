"""Security-focused unit tests: production guard, webhook HMAC, SSRF, redaction."""
from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import replace

import pytest

from app.core.config import settings
from app.core.exceptions import ApiError
from app.platform_security import encrypt_secret, decrypt_secret, redact
from app.webhooks import assert_public_url, verify_signature


def test_production_guard_rejects_weak_configuration():
    weak = replace(
        settings, environment="production", encryption_key="", anchor_key="",
        allow_demo_login=True, cookie_secure=False, client_origins=("http://localhost:8000",),
        evaluator_password="short", allow_evaluator_login=True, smtp_host="",
    )
    issues = " ".join(weak.production_issues)
    assert "ENCRYPTION_KEY" in issues
    assert "ANCHOR_KEY" in issues
    assert "ALLOW_DEMO_LOGIN" in issues
    assert "COOKIE_SECURE" in issues
    assert "CLIENT_ORIGIN" in issues
    assert "SMTP" in issues

    good = replace(
        settings, environment="production", encryption_key="x" * 40, anchor_key="y" * 40,
        allow_demo_login=False, cookie_secure=True, client_origins=("https://app.example.com",),
        evaluator_password="", allow_evaluator_login=False, smtp_host="smtp.example.com", smtp_from="no-reply@example.com",
    )
    assert good.production_issues == []


def test_webhook_hmac_accepts_valid_and_rejects_tamper_and_replay():
    secret = "whsec_test"
    payload = b'{"event":"ping"}'
    ts = str(int(time.time()))
    signature = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    header = f"t={ts},v1={signature}"
    assert verify_signature(payload, header, secret) is True
    assert verify_signature(payload + b"x", header, secret) is False
    old_ts = str(int(time.time()) - 1000)
    old_sig = hmac.new(secret.encode(), f"{old_ts}.".encode() + payload, hashlib.sha256).hexdigest()
    assert verify_signature(payload, f"t={old_ts},v1={old_sig}", secret, tolerance_seconds=300) is False


def test_ssrf_guard_blocks_private_http_and_credentials():
    assert assert_public_url("https://example.com/page", ("example.com",)) == "https://example.com/page"
    for url in ("http://example.com", "https://user:pass@example.com", "https://127.0.0.1/x", "https://10.0.0.5/x"):
        with pytest.raises(ApiError):
            assert_public_url(url)
    with pytest.raises(ApiError):
        assert_public_url("https://evil.example.net", ("example.com",))


def test_secret_encryption_roundtrip_and_redaction():
    cipher = encrypt_secret("super-secret-token")
    assert cipher and cipher != "super-secret-token"
    assert decrypt_secret(cipher) == "super-secret-token"
    masked = redact({"password": "p", "nested": {"api_key": "k", "safe": "value"}})
    assert masked["password"] == "[redacted]"
    assert masked["nested"]["api_key"] == "[redacted]"
    assert masked["nested"]["safe"] == "value"


def test_unknown_or_disabled_tool_fails_closed_in_dispatch(monkeypatch):
    from dataclasses import replace

    from app.core.config import settings as base_settings
    from app.governance import dispatch_tool

    # Disabled-browser behavior must not depend on the developer's local .env.
    monkeypatch.setattr(
        "app.tools.registry.settings", replace(base_settings, enable_browser=False)
    )
    with pytest.raises(RuntimeError):
        dispatch_tool("browser_extract", {})
    with pytest.raises(RuntimeError):
        dispatch_tool("echo_ticket", {})


def test_production_guard_requires_mcp_allowlist_and_browser_domains():
    risky = replace(
        settings, environment="production", encryption_key="x" * 40, anchor_key="y" * 40,
        allow_demo_login=False, cookie_secure=True, client_origins=("https://app.example.com",),
        evaluator_password="", allow_evaluator_login=False, smtp_host="smtp.example.com", smtp_from="no-reply@example.com",
        mcp_server_command="python server.py", mcp_allowed_commands=(), enable_browser=True, browser_allowed_domains=(),
    )
    issues = " ".join(risky.production_issues)
    assert "MCP_ALLOWED_COMMANDS" in issues
    assert "BROWSER_ALLOWED_DOMAINS" in issues


def test_browser_selector_with_multiple_matches_uses_first(monkeypatch):
    """A CSS selector matching several nodes must not fail extraction (DEF-20)."""
    from types import SimpleNamespace
    from dataclasses import replace

    from app.core.config import settings as base_settings
    from app.tools.browser import BrowserAdapter

    class FakeLocator:
        def __init__(self, selector):
            self.selector = selector
            self.used_first = False

        @property
        def first(self):
            self.used_first = True
            return self

        def inner_text(self, timeout=None):
            return "first matching paragraph"

    class FakePage:
        def __init__(self):
            self.locators = []

        def goto(self, url, **kwargs):
            return SimpleNamespace(status=200)

        @property
        def url(self):
            return "https://example.com/"

        def locator(self, selector):
            loc = FakeLocator(selector)
            self.locators.append(loc)
            return loc

        def title(self):
            return "Example Domain"

    page = FakePage()
    context = SimpleNamespace(new_page=lambda: page, close=lambda: None)
    browser = SimpleNamespace(new_context=lambda: context, close=lambda: None, version="test")

    monkeypatch.setattr(
        "app.tools.browser.settings",
        replace(base_settings, enable_browser=True, browser_allowed_domains=("example.com",), tool_timeout_seconds=5),
    )
    adapter = BrowserAdapter()
    monkeypatch.setattr(adapter, "_launch", lambda: (SimpleNamespace(stop=lambda: None), browser))
    result = adapter.capture(url="https://example.com", selector="p")
    assert result["text"] == "first matching paragraph"
    assert page.locators[0].used_first is True


def test_browser_fill_form_sets_each_synthetic_field(monkeypatch):
    """Field values reach the browser locator; submission remains a separate flag (DEF-23)."""
    from types import SimpleNamespace
    from dataclasses import replace

    from app.core.config import settings as base_settings
    from app.tools.browser import BrowserAdapter

    class FakeLocator:
        def __init__(self, selector, log):
            self.selector = selector
            self.log = log
            self.used_first = False

        @property
        def first(self):
            self.used_first = True
            return self

        def fill(self, value):
            self.log.append((self.selector, value, self.used_first))

    log = []
    class FakePage:
        def goto(self, url, **kwargs):
            return SimpleNamespace(status=200)

        @property
        def url(self):
            return "https://example.com/form"

        def locator(self, selector):
            return FakeLocator(selector, log)

        def evaluate(self, script):
            log.append(("SUBMIT", script, True))

    context = SimpleNamespace(new_page=lambda: FakePage(), close=lambda: None)
    browser = SimpleNamespace(new_context=lambda: context, close=lambda: None, version="test")
    monkeypatch.setattr(
        "app.tools.browser.settings",
        replace(base_settings, enable_browser=True, browser_allowed_domains=("example.com",), tool_timeout_seconds=5),
    )
    adapter = BrowserAdapter()
    monkeypatch.setattr(adapter, "_launch", lambda: (SimpleNamespace(stop=lambda: None), browser))
    fields = {"input[name=name]": "QA Tester", "input[name=email]": "qa@example.com",
              "input[name=subject]": "QA subject", "textarea[name=message]": "QA message"}
    result = adapter.fill_form(url="https://example.com/form", fields=fields, submit=False)
    assert result["submitted"] is False
    assert [x[0] for x in log] == list(fields.keys())
    assert [x[1] for x in log] == list(fields.values())
    assert all(x[2] for x in log)
