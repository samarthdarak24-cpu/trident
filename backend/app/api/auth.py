"""Authentication, session lifecycle and account self-service."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.security import (
    ROLES, capabilities, clear_session_cookie, create_session, extract_session_token,
    get_current_user, hash_password, needs_rehash, public_user, rotate_session,
    set_session_cookie, token_hash, verify_password,
)
from app.core.utils import now
from app.database import get_db
from app.models import User
from app.schemas import DemoLoginIn, LoginIn, PasswordIn, ProfileIn

router = APIRouter(prefix="/auth", tags=["auth"])


def _complete_login(db: DbSession, request: Request, response: Response, user: User, event_type: str, reason: str) -> dict:
    user.last_login_at = now()
    token = create_session(db, user, request)
    append_audit(db, event_type=event_type, organization_id=user.organization_id, actor_type="user", actor_id=user.id, decision="ALLOW", reason_code=reason)
    db.commit()
    set_session_cookie(response, token)
    return {"user": public_user(user), "token": token}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DbSession = Depends(get_db)):
    email = body.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(body.password, user.password_hash):
        append_audit(db, event_type="auth.login_failed", organization_id="org-1", actor_type="anonymous", actor_id=email or "unknown", decision="DENY", reason_code="INVALID_CREDENTIALS")
        db.commit()
        raise ApiError(401, "Invalid email or password")
    if not user.is_active:
        raise ApiError(403, "Account is disabled")
    return _complete_login(db, request, response, user, "auth.login", "LOGIN_OK")


@router.post("/demo-login")
def demo_login(body: DemoLoginIn, request: Request, response: Response, db: DbSession = Depends(get_db)):
    if not settings.allow_demo_login:
        raise ApiError(403, "Demo login is disabled in production.")
    role = body.role if body.role in ROLES else "admin"
    user = db.query(User).filter(User.organization_id == "org-1", User.role == role, User.is_active.is_(True)).first()
    if not user:
        raise ApiError(404, "No active seeded demo user for that role")
    payload = _complete_login(db, request, response, user, "auth.demo_login", "DEMO_LOGIN")
    payload["demo"] = True
    return payload


@router.post("/evaluator-login")
def evaluator_login(request: Request, response: Response, db: DbSession = Depends(get_db)):
    """Sign in to the isolated evaluator workspace (credentials from env config)."""
    from app.core.config import settings
    if not settings.allow_evaluator_login:
        raise ApiError(403, "Evaluator login is disabled.")
    email = settings.evaluator_email.strip().lower()
    user = db.query(User).filter(User.email == email, User.role == "evaluator", User.is_active.is_(True)).first()
    if not user:
        raise ApiError(404, "Evaluator workspace is not configured. Restart the API to bootstrap it.")
    if not verify_password(settings.evaluator_password, user.password_hash):
        raise ApiError(401, "Evaluator credentials do not match configuration.")
    payload = _complete_login(db, request, response, user, "auth.evaluator_login", "EVALUATOR_LOGIN")
    payload["evaluator"] = True
    return payload


@router.post("/logout")
def logout(request: Request, response: Response, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    session = getattr(request.state, "session", None)
    if session:
        session.revoked_at = now()
    append_audit(db, event_type="auth.logout", organization_id=user.organization_id, actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="LOGOUT")
    db.commit()
    clear_session_cookie(response)
    return {"ok": True}


@router.post("/logout-all")
def logout_all(request: Request, response: Response, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    """Revoke every active session for this account, including the current one."""
    from app.models import Session as SessionModel
    current = getattr(request.state, "session", None)
    rows = db.query(SessionModel).filter(SessionModel.user_id == user.id, SessionModel.revoked_at.is_(None)).all()
    for row in rows:
        row.revoked_at = now()
    append_audit(db, event_type="auth.logout_all", organization_id=user.organization_id,
                 actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="SESSIONS_REVOKED")
    db.commit()
    clear_session_cookie(response)
    return {"ok": True, "revoked": len(rows), "current_session_id": current.id if current else None}


@router.post("/refresh")
def refresh_session(request: Request, response: Response, db: DbSession = Depends(get_db)):
    """Rotate the active session token and detect reuse of revoked tokens."""
    from app.models import Session as SessionModel
    token = extract_session_token(request)
    if not token:
        raise ApiError(401, "Not signed in")
    session = db.query(SessionModel).filter(SessionModel.token_hash == token_hash(token)).first()
    if not session:
        clear_session_cookie(response)
        raise ApiError(401, "Session invalid — sign in again.")
    if session.revoked_at:
        # Reuse of a rotated/revoked token revokes all active sessions for the user.
        db.query(SessionModel).filter(
            SessionModel.user_id == session.user_id,
            SessionModel.revoked_at.is_(None),
        ).update({SessionModel.revoked_at: now()}, synchronize_session=False)
        user_row = db.get(User, session.user_id)
        if user_row:
            append_audit(
                db,
                event_type="auth.refresh_reuse_detected",
                organization_id=user_row.organization_id,
                actor_type="user",
                actor_id=user_row.id,
                decision="DENY",
                reason_code="REFRESH_REUSE_DETECTED",
            )
        db.commit()
        clear_session_cookie(response)
        raise ApiError(401, "Session reuse detected — all sessions revoked. Sign in again.")
    expires = datetime.fromisoformat(session.expires_at.replace("Z", "+00:00"))
    if expires < datetime.now(timezone.utc):
        clear_session_cookie(response)
        raise ApiError(401, "Session expired — sign in again.")
    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        clear_session_cookie(response)
        raise ApiError(401, "Session invalid — account disabled or removed.")
    new_token = rotate_session(db, session, user, request)
    append_audit(
        db,
        event_type="auth.session_refreshed",
        organization_id=user.organization_id,
        actor_type="user",
        actor_id=user.id,
        decision="ALLOW",
        reason_code="SESSION_REFRESHED",
    )
    db.commit()
    set_session_cookie(response, new_token)
    return {"user": public_user(user), "token": new_token}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"user": public_user(user), "capabilities": capabilities(user)}


@router.patch("/profile")
def update_profile(body: ProfileIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    display_name = body.display_name.strip()
    if not display_name:
        raise ApiError(400, "Display name is required.")
    if len(display_name) > 80:
        raise ApiError(400, "Display name must be 80 characters or fewer.")
    user.display_name = display_name
    append_audit(db, event_type="auth.profile_updated", organization_id=user.organization_id, actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="PROFILE_UPDATED")
    db.commit()
    return {"user": public_user(user)}


@router.post("/password")
def change_password(body: PasswordIn, request: Request, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise ApiError(400, "Current password is incorrect.")
    if len(body.new_password) < 8:
        raise ApiError(400, "New password must be at least 8 characters.")
    if body.new_password == body.current_password:
        raise ApiError(400, "New password must be different from the current password.")
    from app.models import Session as SessionModel
    current = getattr(request.state, "session", None)
    user.password_hash = hash_password(body.new_password)
    query = db.query(SessionModel).filter(SessionModel.user_id == user.id, SessionModel.revoked_at.is_(None))
    if current is not None:
        query = query.filter(SessionModel.id != current.id)
    revoked = query.update({SessionModel.revoked_at: now()}, synchronize_session=False)
    append_audit(db, event_type="auth.password_changed", organization_id=user.organization_id, actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="PASSWORD_CHANGED")
    db.commit()
    return {"ok": True, "revoked_other_sessions": revoked, "note": "Password changed. Other sessions were revoked."}
