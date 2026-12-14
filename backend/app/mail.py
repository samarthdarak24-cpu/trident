"""Outbound mail for account lifecycle events.

No provider is configured by default. When SMTP settings are present, real mail is
sent; otherwise callers report delivery as unavailable and use dev-only tokens
outside production.
"""
from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.core.config import settings


def send_account_email(to: str, subject: str, body: str) -> tuple[bool, str]:
    # Resend is the primary transactional provider when configured; SMTP remains
    # a compatible fallback. Both keep credentials on the backend only.
    if settings.resend_configured:
        from app.resend_mail import send_email
        try:
            result = send_email(to=to, subject=subject, body=body, kind="account_lifecycle")
            return True, f"delivered via resend message {result['message_id']}"
        except Exception as exc:
            return False, f"resend delivery failed: {type(exc).__name__}: {str(exc)[:120]}"
    if not settings.smtp_configured:
        return False, "email delivery is not configured"
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject[:200]
    message.set_content(body[:10000])
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_user and settings.smtp_password:
                client.login(settings.smtp_user, settings.smtp_password)
            client.send_message(message)
        return True, "email delivered"
    except Exception as exc:
        return False, f"email delivery failed: {type(exc).__name__}"
