"""Platform authorization primitives: role matrix, tenant scoping and secret encryption.

All tenant-owned queries in the new platform code go through `org_id` derived from the
authenticated session. Cross-tenant resource ids are reported as 404 (never 403) to
avoid leaking existence. Secrets are encrypted at rest with Fernet.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.exceptions import ApiError
from app.models import User

# New four-role model plus the legacy three roles kept for backwards compatibility.
PLATFORM_ADMIN = "platform_admin"
COMPANY_ADMIN = "company_admin"
EMPLOYEE = "employee"
EVALUATOR = "evaluator"
LEGACY_ROLES = ("admin", "analyst", "approver")
ALL_ROLES = (PLATFORM_ADMIN, COMPANY_ADMIN, EMPLOYEE, EVALUATOR) + LEGACY_ROLES

# Capability matrix. A role never widens itself; this table is the single source of truth.
CAPABILITIES: dict[str, frozenset[str]] = {
    PLATFORM_ADMIN: frozenset({"platform", "manage_users", "manage_companies", "system_health", "audit", "approve", "run_tasks", "manage_integrations", "manage_agents", "evaluate"}),
    COMPANY_ADMIN: frozenset({"audit", "approve", "run_tasks", "manage_integrations", "manage_agents", "manage_team", "view_reports", "view_runs"}),
    EMPLOYEE: frozenset({"run_tasks", "view_own_runs", "request_approval"}),
    EVALUATOR: frozenset({"evaluate", "run_tasks", "approve", "view_runs", "audit", "manage_integrations"}),
    # legacy mapping — preserves every existing page and test
    "admin": frozenset({"audit", "approve", "run_tasks", "manage_integrations", "manage_agents", "manage_team", "view_reports", "view_runs", "platform", "manage_users", "manage_companies", "system_health"}),
    "analyst": frozenset({"run_tasks", "view_runs", "audit", "view_reports"}),
    "approver": frozenset({"approve", "view_runs", "audit"}),
}


def capabilities_for(user: User) -> frozenset[str]:
    return CAPABILITIES.get(user.role, frozenset())


def require_capability(user: User, capability: str) -> User:
    if capability not in capabilities_for(user):
        raise ApiError(403, f'Role "{user.role}" is not permitted to {capability.replace("_", " ")}.')
    return user


def is_platform_admin(user: User) -> bool:
    return "platform" in capabilities_for(user)


def org_id(user: User) -> str:
    """The only correct way to derive a tenant id in platform code."""
    if not user.organization_id:
        raise ApiError(403, "Account has no workspace.")
    return user.organization_id


def assert_tenant(row, user: User, label: str = "resource") -> object:
    """Return the row only when it belongs to the caller's tenant."""
    if row is None or getattr(row, "organization_id", None) != org_id(user):
        raise ApiError(404, f"{label.capitalize()} not found")
    return row


def utc_after(seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_token() -> tuple[str, str]:
    """Return (plaintext, sha256hash). Only the hash is persisted."""
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _fernet() -> Fernet:
    """Derive a Fernet key from ENCRYPTION_KEY, or a clearly-labelled local dev key.

    In production an unset ENCRYPTION_KEY is a misconfiguration: connectors that need
    a secret fail explicitly rather than silently using the dev key.
    """
    material = settings.encryption_key.strip()
    if not material:
        if settings.is_production:
            raise ApiError(503, "ENCRYPTION_KEY is not configured; encrypted connectors are unavailable.")
        material = "aiguard-local-development-key-do-not-use-in-production"
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str | None) -> str | None:
    if not plaintext:
        return None
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return None
    try:
        return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise ApiError(502, "Stored connector credential could not be decrypted. Re-connect the provider.") from exc


def redact(value: dict | None) -> dict:
    """Remove anything that looks like a secret before it reaches logs/UI/model."""
    keys = ("password", "secret", "token", "authorization", "api_key", "apikey", "credential")
    out: dict = {}
    for key, item in (value or {}).items():
        if any(k in str(key).lower() for k in keys):
            out[key] = "[redacted]"
        elif isinstance(item, dict):
            out[key] = redact(item)
        elif isinstance(item, list):
            out[key] = [redact({"v": v})["v"] if isinstance(v, dict) else ("[redacted]" if isinstance(v, str) and len(v) > 40 else v) for v in item]
        else:
            out[key] = item
    return out
