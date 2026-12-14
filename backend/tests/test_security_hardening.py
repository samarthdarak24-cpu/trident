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


def test_unknown_or_disabled_tool_fails_closed_in_dispatch():
    from app.governance import dispatch_tool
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
