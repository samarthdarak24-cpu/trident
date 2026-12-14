"""Google OAuth 2.0 + Gmail REST integration.

Uses only the official Google endpoints. Refresh tokens and access tokens are
encrypted at rest; no token is returned to the browser or sent to the model.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.utils import now
from app.models import User, uid
from app.models_platform import OAuthState, OAuthToken
from app.platform_security import decrypt_secret, encrypt_secret
from app.tools.registry import ToolSpec

PROVIDER = "google_workspace"
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _auth_url(path: str) -> str:
    return f"https://accounts.google.com/o/oauth2/v2/auth{path}"


def authorization_url(state: str) -> str:
    if not settings.google_configured:
        raise RuntimeError("Google OAuth is not configured. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI.")
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(settings.google_oauth_scopes),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "include_granted_scopes": "true",
    }
    return _auth_url("?" + urlencode(params))


def create_state(db: DbSession, organization_id: str, user: User) -> str:
    raw = uid("state-") + secrets_token()
    db.add(OAuthState(
        id=uid("ost-"), organization_id=organization_id, provider=PROVIDER,
        state_hash=hashlib_sha256(raw), user_id=user.id,
        expires_at=(datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        created_at=now(),
    ))
    db.commit()
    return raw


def secrets_token() -> str:
    import secrets
    return secrets.token_urlsafe(24)


def hashlib_sha256(value: str) -> str:
    import hashlib
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def consume_state(db: DbSession, organization_id: str, state: str) -> bool:
    row = db.query(OAuthState).filter(
        OAuthState.organization_id == organization_id,
        OAuthState.provider == PROVIDER,
        OAuthState.state_hash == hashlib_sha256(state),
        OAuthState.used_at.is_(None),
    ).first()
    if not row:
        return False
    expires = datetime.fromisoformat(row.expires_at.replace("Z", "+00:00"))
    if expires < datetime.now(timezone.utc):
        return False
    row.used_at = now()
    db.commit()
    return True


def _token_request(payload: dict) -> dict:
    try:
        with httpx.Client(timeout=20) as client:
            response = client.post(settings.google_token_url, data=payload, headers={"Accept": "application/json"})
    except Exception as exc:
        raise RuntimeError(f"Google token endpoint unavailable: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise RuntimeError(f"Google OAuth token request failed with HTTP {response.status_code}: {response.text[:200]}")
    data = response.json()
    if not isinstance(data, dict) or not data.get("access_token"):
        raise RuntimeError("Google OAuth token response did not contain an access token.")
    return data


def exchange_code(code: str) -> dict:
    if not settings.google_configured:
        raise RuntimeError("Google OAuth is not configured.")
    return _token_request({
        "code": code,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "redirect_uri": settings.google_redirect_uri,
        "grant_type": "authorization_code",
    })


def refresh_tokens(db: DbSession, organization_id: str, row: OAuthToken) -> str:
    if not row.refresh_token_enc:
        raise RuntimeError("No Google refresh token is stored. Reconnect the account.")
    data = _token_request({
        "refresh_token": decrypt_secret(row.refresh_token_enc),
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "grant_type": "refresh_token",
    })
    row.access_token_enc = encrypt_secret(data["access_token"])
    if data.get("refresh_token"):
        row.refresh_token_enc = encrypt_secret(data["refresh_token"])
    row.token_type = str(data.get("token_type") or "Bearer")
    row.expires_at = (datetime.now(timezone.utc) + timedelta(seconds=int(data.get("expires_in", 3600)))).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    row.status = "configured"
    row.last_error = ""
    row.updated_at = now()
    db.commit()
    return data["access_token"]


def store_tokens(db: DbSession, organization_id: str, data: dict) -> OAuthToken:
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == organization_id, OAuthToken.provider == PROVIDER
    ).first()
    if not row:
        row = OAuthToken(
            id=uid("oat-"), organization_id=organization_id, provider=PROVIDER,
            created_at=now(),
        )
        db.add(row)
    row.access_token_enc = encrypt_secret(data["access_token"])
    if data.get("refresh_token"):
        row.refresh_token_enc = encrypt_secret(data["refresh_token"])
    row.token_type = str(data.get("token_type") or "Bearer")
    scope_value = data.get("scope") or " ".join(settings.google_oauth_scopes)
    row.scopes = str(scope_value).split()
    row.expires_at = (datetime.now(timezone.utc) + timedelta(seconds=int(data.get("expires_in", 3600)))).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    row.status = "configured"
    row.last_error = ""
    row.updated_at = now()
    db.commit()
    return row


def _access_token(db: DbSession, organization_id: str) -> str:
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == organization_id, OAuthToken.provider == PROVIDER
    ).first()
    if not row or not row.access_token_enc:
        raise RuntimeError("Google Workspace is not connected for this workspace.")
    if row.expires_at:
        expires = datetime.fromisoformat(row.expires_at.replace("Z", "+00:00"))
        if expires < datetime.now(timezone.utc) + timedelta(seconds=60):
            return refresh_tokens(db, organization_id, row)
    return decrypt_secret(row.access_token_enc)


def api_request(db: DbSession, organization_id: str, method: str, path: str, *,
                params: dict | None = None, payload: dict | None = None) -> dict:
    token = _access_token(db, organization_id)
    url = f"{settings.gmail_api_base.rstrip('/')}{path}"
    try:
        with httpx.Client(timeout=20, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "aiguard-gmail",
        }) as client:
            response = client.request(method, url, params=params, json=payload)
    except Exception as exc:
        raise RuntimeError(f"Gmail API unavailable: {type(exc).__name__}") from exc
    if response.status_code in (401, 403):
        body = response.text[:200]
        if "invalid_grant" in body.lower() or "revoked" in body.lower():
            _mark_status(db, organization_id, "revoked", "Google granted access was revoked. Reconnect the account.")
        raise RuntimeError(f"Google authentication failed (HTTP {response.status_code}). Check scopes or reconnect.")
    if response.status_code == 429:
        raise RuntimeError("Google Gmail rate limit reached (HTTP 429).")
    if response.status_code >= 500:
        raise RuntimeError(f"Google Gmail service unavailable (HTTP {response.status_code}).")
    if response.status_code >= 400:
        raise RuntimeError(f"Gmail API request failed with HTTP {response.status_code}: {response.text[:200]}")
    return response.json() if response.content else {}


def _mark_status(db: DbSession, organization_id: str, status: str, detail: str) -> None:
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == organization_id, OAuthToken.provider == PROVIDER
    ).first()
    if row:
        row.status = status
        row.last_error = detail[:500]
        row.updated_at = now()
        if status in ("revoked", "disconnected"):
            row.access_token_enc = None
            row.refresh_token_enc = None
        db.commit()


def test_connection(db: DbSession, organization_id: str) -> tuple[bool, str]:
    try:
        data = api_request(db, organization_id, "GET", "/users/me/messages", params={"maxResults": 1})
        _mark_status(db, organization_id, "connected", "")
        return True, f"Live Gmail API response received ({len(data.get('messages', []))} message(s) in sample)."
    except Exception as exc:
        detail = str(exc)[:300]
        status = "authentication_failure" if "authentication" in detail.lower() else (
            "rate_limit" if "rate limit" in detail.lower() else "error"
        )
        _mark_status(db, organization_id, status, detail)
        return False, detail


def revoke(db: DbSession, organization_id: str) -> dict:
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == organization_id, OAuthToken.provider == PROVIDER
    ).first()
    token = decrypt_secret(row.refresh_token_enc) if row and row.refresh_token_enc else None
    detail = "No stored Google credential to revoke."
    if token:
        try:
            with httpx.Client(timeout=15) as client:
                response = client.post(settings.google_revoke_url, params={"token": token})
            detail = "Google token revoked." if response.status_code == 200 else f"Google revoke returned HTTP {response.status_code}."
        except Exception as exc:
            detail = f"Google revoke failed: {type(exc).__name__}"
    if row:
        row.access_token_enc = None
        row.refresh_token_enc = None
        row.status = "revoked"
        row.last_error = ""
        row.updated_at = now()
        db.commit()
    return {"ok": True, "detail": detail}


def disconnect(db: DbSession, organization_id: str) -> dict:
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == organization_id, OAuthToken.provider == PROVIDER
    ).first()
    if row:
        row.access_token_enc = None
        row.refresh_token_enc = None
        row.status = "disconnected"
        row.updated_at = now()
        db.commit()
    return {"ok": True, "detail": "Local Google credential removed. Use revoke to invalidate it at Google."}


# ------------------------------------------------------------------ Gmail tools
def _validate_to(value: str) -> str:
    address = str(value or "").strip()
    if not _EMAIL.match(address):
        raise ValueError("A valid recipient email address is required.")
    return address


def _rfc822(to: str, subject: str, body: str) -> str:
    sanitized_subject = str(subject).replace("\n", " ").replace("\r", " ")[:200]
    sanitized_body = str(body)[:10000]
    return f"To: {to}\r\nSubject: {sanitized_subject}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{sanitized_body}"


def _raw_message(to: str, subject: str, body: str) -> str:
    return base64.urlsafe_b64encode(_rfc822(to, subject, body).encode("utf-8")).decode("ascii").rstrip("=")


def list_messages(db: DbSession, org: str, args: dict) -> dict:
    data = api_request(db, org, "GET", "/users/me/messages", params={
        "maxResults": max(1, min(int(args.get("max_results", 5)), 25)),
        "q": str(args.get("query") or "")[:300],
    })
    return {"messages": data.get("messages", []), "resultSizeEstimate": data.get("resultSizeEstimate"), "source": "gmail-api"}


def search_messages(db: DbSession, org: str, args: dict) -> dict:
    query = str(args.get("query") or "").strip()
    if not query or len(query) > 300:
        raise ValueError("query must be 1-300 characters.")
    data = api_request(db, org, "GET", "/users/me/messages", params={"q": query, "maxResults": 25})
    return {"query": query, "messages": data.get("messages", []), "source": "gmail-api"}


def get_message(db: DbSession, org: str, args: dict) -> dict:
    message_id = str(args.get("message_id") or "").strip()
    if not message_id or len(message_id) > 200:
        raise ValueError("message_id is required.")
    data = api_request(db, org, "GET", f"/users/me/messages/{message_id}", params={"format": "metadata"})
    return {
        "id": data.get("id"), "threadId": data.get("threadId"), "labelIds": data.get("labelIds", []),
        "snippet": data.get("snippet", ""), "headers": (data.get("payload") or {}).get("headers", []),
        "source": "gmail-api",
    }


def create_draft(db: DbSession, org: str, args: dict) -> dict:
    to = _validate_to(args.get("to"))
    subject = str(args.get("subject") or "").strip()
    body = str(args.get("body") or "").strip()
    if not subject or not body:
        raise ValueError("subject and body are required.")
    data = api_request(db, org, "POST", "/users/me/drafts", payload={"message": {"raw": _raw_message(to, subject, body)}})
    return {"id": data.get("id"), "message_id": (data.get("message") or {}).get("id"), "to": to,
            "subject": subject, "source": "gmail-api", "sent": False}


def send_draft(db: DbSession, org: str, args: dict) -> dict:
    draft_id = str(args.get("draft_id") or "").strip()
    if not draft_id:
        raise ValueError("draft_id is required.")
    data = api_request(db, org, "POST", "/users/me/drafts/send", payload={"id": draft_id})
    return {"id": data.get("id"), "labelIds": data.get("labelIds", []), "source": "gmail-api", "sent": True}


def send_message(db: DbSession, org: str, args: dict) -> dict:
    to = _validate_to(args.get("to"))
    subject = str(args.get("subject") or "").strip()
    body = str(args.get("body") or "").strip()
    if not subject or not body:
        raise ValueError("subject and body are required.")
    data = api_request(db, org, "POST", "/users/me/messages/send", payload={"raw": _raw_message(to, subject, body)})
    return {"id": data.get("id"), "threadId": data.get("threadId"), "labelIds": data.get("labelIds", []),
            "to": to, "subject": subject, "source": "gmail-api", "sent": True}


def verify_sent(db: DbSession, org: str, args: dict, result: dict) -> dict:
    message_id = result.get("id")
    if not message_id:
        return {"status": "failed", "method": "re-fetch", "detail": {"error": "Provider did not return a message id."}}
    try:
        observed = api_request(db, org, "GET", f"/users/me/messages/{message_id}", params={"format": "metadata"})
        matched = observed.get("id") == message_id
        return {
            "status": "verified" if matched else "mismatch",
            "method": "re-fetch",
            "provider_reference": f"gmail:{message_id}",
            "detail": {"expected_id": message_id, "observed_id": observed.get("id")},
        }
    except Exception as exc:
        return {"status": "failed", "method": "re-fetch", "detail": {"error": str(exc)[:300]}}


def _session():
    from app.database import SessionLocal
    return SessionLocal()


def _verify(organization_id: str, args: dict, result: dict) -> dict:
    with _session() as db:
        return verify_sent(db, organization_id, args, result)


def gmail_tool_specs(organization_id: str) -> list[ToolSpec]:
    """Only registered after a successful OAuth connection for this tenant."""
    def handler(fn, **kwargs):
        with _session() as db:
            return fn(db, organization_id, kwargs)

    email_schema = {
        "type": "object",
        "properties": {
            "to": {"type": "string", "pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"},
            "subject": {"type": "string", "minLength": 1, "maxLength": 200},
            "body": {"type": "string", "minLength": 1, "maxLength": 10000},
        },
        "required": ["to", "subject", "body"],
        "additionalProperties": False,
    }
    return [
        ToolSpec("gmail_list_messages", "List messages in the connected Gmail account.", {
            "type": "object", "properties": {"max_results": {"type": "integer", "minimum": 1, "maximum": 25}, "query": {"type": "string", "maxLength": 300}},
            "additionalProperties": False,
        }, "low", "google_workspace", "read_email", lambda a: handler(list_messages, **a), organization_id=organization_id, tags=["gmail", "live"]),
        ToolSpec("gmail_get_message", "Read metadata of one Gmail message.", {
            "type": "object", "properties": {"message_id": {"type": "string", "minLength": 1, "maxLength": 200}}, "required": ["message_id"], "additionalProperties": False,
        }, "low", "google_workspace", "read_email", lambda a: handler(get_message, **a), organization_id=organization_id, tags=["gmail", "live"]),
        ToolSpec("gmail_search_messages", "Search the connected Gmail account.", {
            "type": "object", "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 300}}, "required": ["query"], "additionalProperties": False,
        }, "low", "google_workspace", "read_email", lambda a: handler(search_messages, **a), organization_id=organization_id, tags=["gmail", "live"]),
        ToolSpec("gmail_create_draft", "Create a Gmail draft. Nothing is sent.", email_schema, "medium",
                 "google_workspace", "create_draft", lambda a: handler(create_draft, **a), organization_id=organization_id, tags=["gmail", "live"]),
        ToolSpec("gmail_send_message", "Send an email through Gmail. Requires human approval.", email_schema, "critical",
                 "google_workspace", "send_email", lambda a: handler(send_message, **a),
                 verify=lambda a, r: _verify(organization_id, a, r),
                 organization_id=organization_id, tags=["gmail", "live", "approval-required"]),
    ]
