"""Authentication primitives: Argon2id passwords, opaque server-side sessions,
cookie handling and role-based access control."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError, VerificationError
from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.utils import now
from app.database import get_db
from app.models import Session, User

# Argon2id is argon2-cffi's default; parameters follow the OWASP baseline.
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16)
ROLES = ("admin", "analyst", "approver")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: DbSession, user: User, request: Request) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=settings.session_hours)).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    db.add(
        Session(
            user_id=user.id,
            token_hash=token_hash(token),
            created_at=now(),
            expires_at=expires,
            ip=request.client.host if request.client else None,
            user_agent=(request.headers.get("user-agent") or "")[:255],
        )
    )
    db.flush()
    return token


def rotate_session(db: DbSession, current_session: Session, user: User, request: Request) -> str:
    """Revoke the current session token and issue a fresh rotated token."""
    current_session.revoked_at = now()
    return create_session(db, user, request)


def cleanup_expired_sessions(db: DbSession) -> int:
    """Prune expired sessions without touching active sessions."""
    cutoff = now()
    deleted = db.query(Session).filter(Session.expires_at < cutoff).delete(synchronize_session=False)
    if deleted:
        db.commit()
    return int(deleted or 0)


def extract_session_token(request: Request) -> str:
    token = request.cookies.get(settings.session_cookie)
    if not token:
        auth_header = request.headers.get("authorization") or ""
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    return token or ""


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.session_hours * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.session_cookie,
        path="/",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


def _resolve_session_user(request: Request, db: DbSession) -> User:
    token = extract_session_token(request)
    if not token:
        raise ApiError(401, "Not signed in")
    session = db.query(Session).filter(Session.token_hash == token_hash(token)).first()
    if not session or session.revoked_at:
        raise ApiError(401, "Session invalid — sign in again.")
    expires = datetime.fromisoformat(session.expires_at.replace("Z", "+00:00"))
    if expires < datetime.now(timezone.utc):
        raise ApiError(401, "Session expired — sign in again.")
    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        raise ApiError(401, "Session invalid — account disabled or removed.")
    request.state.session = session
    request.state.user = user
    return user


def get_current_user(request: Request, db: DbSession = Depends(get_db)) -> User:
    return _resolve_session_user(request, db)


def get_current_user_optional(request: Request, db: DbSession = Depends(get_db)) -> User | None:
    """Authenticated user when a valid session cookie is present, else None.

    For intentionally public endpoints (health) that may additionally return
    tenant-scoped detail to signed-in callers. Never raises for missing or
    invalid credentials: anonymous callers simply get the public view.
    """
    try:
        return _resolve_session_user(request, db)
    except ApiError:
        return None


def require_roles(*roles: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ApiError(403, f'Role "{user.role}" cannot perform this action. Required: {", ".join(roles)}')
        return user

    return dependency


def capabilities(user: User) -> dict:
    return {
        "admin": user.role == "admin",
        "approve": user.role in ("admin", "approver"),
        "analyst": user.role == "analyst",
        "manageUsers": user.role == "admin",
        "runTests": user.role in ("admin", "analyst"),
        "exportEvidence": user.role in ("admin", "analyst"),
    }


def public_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "organization_id": user.organization_id,
        "is_active": bool(user.is_active),
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
    }
