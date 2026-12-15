"""Account lifecycle: registration, password reset, email verification, team invites.

Email delivery is disabled without SMTP configuration: reset/verification tokens are
returned in development only and clearly labelled so evaluators can complete the flow
without a mail provider. In production a mail provider must be configured.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.security import hash_password, public_user, verify_password
from app.core.utils import now
from app.database import get_db
from app.models import Organization, User, uid
from app.models import Session as DbSessionModel
from app.models_platform import (
    EmailVerificationToken, Invitation, OrganizationMember, PasswordResetToken,
)
from app.mail import send_account_email
from app.platform_security import (
    EMPLOYEE, COMPANY_ADMIN, new_token, org_id, require_capability, utc_after,
)
from app.core.security import get_current_user

router = APIRouter(prefix="/auth", tags=["accounts"])


class RegisterIn(BaseModel):
    email: str = Field(default="", max_length=255)
    password: str = Field(default="", max_length=200)
    display_name: str = Field(default="", max_length=120)
    company: str = Field(default="", max_length=160)


class ForgotIn(BaseModel):
    email: str = Field(default="", max_length=255)


class ResetIn(BaseModel):
    token: str = Field(default="", max_length=200)
    new_password: str = Field(default="", max_length=200)


class VerifyIn(BaseModel):
    token: str = Field(default="", max_length=200)


class InviteIn(BaseModel):
    email: str = Field(default="", max_length=255)
    role: str = Field(default=EMPLOYEE, max_length=30)
    display_name: str = Field(default="", max_length=120)


class CreateUserIn(BaseModel):
    email: str = Field(default="", max_length=255)
    password: str = Field(default="", max_length=200)
    display_name: str = Field(default="", max_length=120)
    role: str = Field(default=EMPLOYEE, max_length=30)


def _valid_email(email: str) -> bool:
    return "@" in email and "." in email and 5 <= len(email) <= 255 and " " not in email


def _valid_password(password: str) -> bool:
    return 8 <= len(password) <= 200


@router.post("/register", status_code=201)
def register(body: RegisterIn, db: DbSession = Depends(get_db)):
    """Create a new company workspace with its first company administrator."""
    email = body.email.strip().lower()
    company = body.company.strip()
    if not _valid_email(email):
        raise ApiError(400, "A valid email address is required.")
    if not _valid_password(body.password):
        raise ApiError(400, "Password must be at least 8 characters.")
    if len(company) < 2:
        raise ApiError(400, "A company/workspace name is required.")
    if db.query(User).filter(User.email == email).first():
        raise ApiError(409, "An account with that email already exists.")
    org = Organization(id=uid("org-"), name=company[:160], created_at=now())
    db.add(org)
    db.flush()
    user = User(
        id=uid("usr-"), organization_id=org.id, email=email, password_hash=hash_password(body.password),
        display_name=(body.display_name.strip() or email.split("@")[0])[:120],
        role=COMPANY_ADMIN, is_active=True, created_at=now(),
    )
    db.add(user)
    db.flush()
    db.add(OrganizationMember(
        id=uid("mem-"), organization_id=org.id, user_id=user.id, role=COMPANY_ADMIN,
        invited_by="registration", created_at=now(),
    ))
    # Bootstrap the workspace tools/agent/policies without touching other tenants.
    from app.services import ensure_org_agent
    ensure_org_agent(db, org.id)
    verify_raw, verify_hash = new_token()
    db.add(EmailVerificationToken(
        id=uid("emv-"), organization_id=org.id, user_id=user.id, token_hash=verify_hash,
        expires_at=utc_after(86400), created_at=now(),
    ))
    append_audit(db, event_type="auth.register", organization_id=org.id, actor_type="user",
                 actor_id=user.id, decision="ALLOW", reason_code="WORKSPACE_CREATED")
    db.commit()
    payload = {
        "user": public_user(user), "organization": {"id": org.id, "name": org.name},
        "note": "Workspace created. Configure integrations in the Integration Centre.",
    }
    delivered, detail = send_account_email(email, "Verify your AIGuard account", f"Verification token: {verify_raw}")
    payload["email_delivery"] = detail
    if settings.environment != "production" and not delivered:
        payload["verification_token_dev_only"] = verify_raw
        payload["email_delivery"] = "not delivered — use the token above in development"
    return payload


@router.post("/verify-email")
def verify_email(body: VerifyIn, db: DbSession = Depends(get_db)):
    import hashlib
    row = db.query(EmailVerificationToken).filter(
        EmailVerificationToken.token_hash == hashlib.sha256(body.token.encode()).hexdigest()
    ).first()
    if not row or row.verified_at:
        raise ApiError(400, "Invalid or already-used verification token.")
    from datetime import datetime
    if datetime.fromisoformat(row.expires_at.replace("Z", "+00:00")) < datetime.now(timezone.utc):
        raise ApiError(410, "Verification token expired.")
    row.verified_at = now()
    db.commit()
    return {"ok": True, "note": "Email verified."}


@router.post("/forgot-password")
def forgot_password(body: ForgotIn, db: DbSession = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    # Always return the same response to avoid account enumeration.
    response = {"ok": True, "note": "If the account exists, a reset token was created."}
    if not user:
        return response
    raw, hashed = new_token()
    from app.platform_security import utc_after
    db.add(PasswordResetToken(
        id=uid("rst-"), organization_id=user.organization_id, user_id=user.id, token_hash=hashed, expires_at=utc_after(3600), created_at=now(),
    ))
    append_audit(db, event_type="auth.password_reset_requested", organization_id=user.organization_id,
                 actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="RESET_REQUESTED")
    db.commit()
    delivered, detail = send_account_email(email, "Reset your AIGuard password", f"Reset token: {raw}")
    response["email_delivery"] = detail
    if settings.environment != "production" and not delivered:
        response["reset_token_dev_only"] = raw
        response["email_delivery"] = "not delivered — use the token above in development"
    return response


@router.post("/reset-password")
def reset_password(body: ResetIn, db: DbSession = Depends(get_db)):
    import hashlib
    if not _valid_password(body.new_password):
        raise ApiError(400, "New password must be at least 8 characters.")
    row = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == hashlib.sha256(body.token.encode()).hexdigest()
    ).first()
    if not row or row.used_at:
        raise ApiError(400, "Invalid or already-used reset token.")
    from datetime import datetime
    if datetime.fromisoformat(row.expires_at.replace("Z", "+00:00")) < datetime.now(timezone.utc):
        raise ApiError(410, "Reset token expired.")
    user = db.get(User, row.user_id)
    if not user:
        raise ApiError(400, "Invalid reset token.")
    user.password_hash = hash_password(body.new_password)
    row.used_at = now()
    # Invalidate active sessions on password reset.
    db.query(DbSessionModel).filter(DbSessionModel.user_id == user.id, DbSessionModel.revoked_at.is_(None)).update(
        {DbSessionModel.revoked_at: now()}, synchronize_session=False
    )
    append_audit(db, event_type="auth.password_reset", organization_id=user.organization_id,
                 actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="PASSWORD_RESET")
    db.commit()
    return {"ok": True, "note": "Password reset. Sign in again."}


@router.get("/team")
def list_team(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_team")
    rows = db.query(User).filter(User.organization_id == org_id(user)).order_by(User.created_at).all()
    return {"items": [public_user(u) for u in rows]}


@router.post("/team/invite", status_code=201)
def invite(body: InviteIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_team")
    email = body.email.strip().lower()
    if not _valid_email(email) or body.role not in (EMPLOYEE, COMPANY_ADMIN):
        raise ApiError(400, "A valid email and role (employee or company_admin) are required.")
    if db.query(User).filter(User.email == email).first():
        raise ApiError(409, "An account with that email already exists.")
    raw, hashed = new_token()
    from app.platform_security import utc_after
    db.add(Invitation(
        id=uid("inv-"), organization_id=org_id(user), email=email, role=body.role,
        token_hash=hashed, status="pending", invited_by=user.id, expires_at=utc_after(7 * 86400), created_at=now(),
    ))
    db.commit()
    payload = {"email": email, "role": body.role, "status": "pending"}
    delivered, detail = send_account_email(email, "AIGuard workspace invitation", f"Invitation token: {raw}")
    payload["email_delivery"] = detail
    if settings.environment != "production" and not delivered:
        payload["invite_token_dev_only"] = raw
    return payload


@router.post("/team/accept")
def accept_invite(token: str, password: str, display_name: str = "", db: DbSession = Depends(get_db)):
    import hashlib
    hashed = hashlib.sha256(token.encode()).hexdigest()
    invite_row = db.query(Invitation).filter(Invitation.token_hash == hashed, Invitation.status == "pending").first()
    if not invite_row:
        raise ApiError(400, "Invalid invitation.")
    if not _valid_password(password):
        raise ApiError(400, "Password must be at least 8 characters.")
    if db.query(User).filter(User.email == invite_row.email).first():
        raise ApiError(409, "An account with that email already exists.")
    new_user = User(
        id=uid("usr-"), organization_id=invite_row.organization_id, email=invite_row.email,
        password_hash=hash_password(password),
        display_name=(display_name.strip() or invite_row.email.split("@")[0])[:120],
        role=invite_row.role, is_active=True, created_at=now(),
    )
    db.add(new_user)
    db.add(OrganizationMember(
        id=uid("mem-"), organization_id=invite_row.organization_id, user_id=new_user.id,
        role=invite_row.role, invited_by=invite_row.invited_by, created_at=now(),
    ))
    invite_row.status = "accepted"
    invite_row.accepted_at = now()
    db.commit()
    return {"ok": True, "user": public_user(new_user)}


@router.post("/team/create", status_code=201)
def create_user(body: CreateUserIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    """Company admin directly creates an employee (no mail provider required)."""
    require_capability(user, "manage_team")
    email = body.email.strip().lower()
    if not _valid_email(email) or not _valid_password(body.password):
        raise ApiError(400, "Valid email and a password of at least 8 characters are required.")
    if body.role not in (EMPLOYEE, COMPANY_ADMIN):
        raise ApiError(400, "Role must be employee or company_admin.")
    if db.query(User).filter(User.email == email).first():
        raise ApiError(409, "An account with that email already exists.")
    new_user = User(
        id=uid("usr-"), organization_id=org_id(user), email=email, password_hash=hash_password(body.password),
        display_name=(body.display_name.strip() or email.split("@")[0])[:120], role=body.role,
        is_active=True, created_at=now(),
    )
    db.add(new_user)
    db.add(OrganizationMember(
        id=uid("mem-"), organization_id=org_id(user), user_id=new_user.id,
        role=body.role, invited_by=user.id, created_at=now(),
    ))
    db.commit()
    return {"ok": True, "user": public_user(new_user)}
