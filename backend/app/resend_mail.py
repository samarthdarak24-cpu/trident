"""Resend transactional email adapter — backend credentials only.

Outbound email only. Not a Gmail replacement: no inbox read/search is performed.
Every send records the real provider message id and delivery status where available.
"""
from __future__ import annotations

import httpx

from app.core.config import settings


class ResendError(RuntimeError):
    pass


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.resend_api_key}", "Content-Type": "application/json",
            "User-Agent": "aiguard-resend"}


def health_check() -> dict:
    """Verify the key can reach Resend. Restricted send-only keys cannot list domains."""
    if not settings.resend_api_key:
        return {"ok": False, "status": "disconnected", "detail": "RESEND_API_KEY is not configured"}
    if not settings.resend_from_email:
        return {"ok": False, "status": "disconnected", "detail": "RESEND_FROM_EMAIL is not configured"}
    try:
        response = httpx.get(f"{settings.resend_api_base}/domains", headers=_headers(),
                             timeout=settings.resend_timeout_seconds)
        if response.status_code == 200:
            domains = response.json().get("data", [])
            verified = [d.get("name") for d in domains if d.get("status") == "verified"]
            sender = settings.resend_from_email.split("@")[-1] if "@" in settings.resend_from_email else ""
            return {"ok": True, "status": "connected_tested",
                    "detail": "Resend key verified; domain list available.",
                    "verified_domains": verified, "sender_domain_verified": sender in verified}
        if response.status_code == 401 and "restricted" in response.text.lower():
            return {"ok": False, "status": "configured_untested",
                    "detail": "Resend key is send-restricted; domain verification requires an unrestricted key. "
                              "Actual delivery must be confirmed with a real test send.",
                    "sender_domain_verified": None}
        return {"ok": False, "status": "authentication_failure",
                "detail": f"Resend HTTP {response.status_code}: {response.text[:160]}"}
    except Exception as exc:
        return {"ok": False, "status": "service_unavailable", "detail": f"{type(exc).__name__}: {exc}"}


def send_email(*, to: str, subject: str, body: str, kind: str = "transactional") -> dict:
    """Send a real transactional email and return provider evidence (never secrets)."""
    if not settings.resend_configured:
        raise ResendError("Resend is not fully configured (RESEND_API_KEY / RESEND_FROM_EMAIL)")
    response = httpx.post(
        f"{settings.resend_api_base}/emails", headers=_headers(),
        json={"from": settings.resend_from_email, "to": [to], "subject": subject[:200],
              "text": body[:10000], "tags": [{"name": "kind", "value": kind[:40]}]},
        timeout=settings.resend_timeout_seconds,
    )
    if response.status_code >= 400:
        raise ResendError(f"Resend HTTP {response.status_code}: {response.text[:200]}")
    data = response.json() or {}
    message_id = data.get("id")
    if not message_id:
        raise ResendError("Resend returned no message id")
    return {"provider": "resend", "message_id": message_id, "status": "accepted",
            "to": to, "kind": kind, "response": data}
