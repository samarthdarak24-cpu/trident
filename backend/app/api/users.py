"""Admin user directory plus in-app notifications."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.exceptions import ApiError
from app.core.security import ROLES, get_current_user, hash_password, public_user, require_roles
from app.core.utils import now
from app.database import get_db
from app.models import Notification, User
from app.schemas import NotificationPatch, UserIn, UserPatch

users_router = APIRouter(prefix="/users", tags=["users"])
notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@users_router.get("")
def list_users(_user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    return [public_user(u) for u in db.query(User).order_by(User.created_at).all()]


@users_router.post("", status_code=201)
def create_user(body: UserIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    email = body.email.lower().strip()
    display_name = body.display_name.strip()
    if not EMAIL.match(email):
        raise ApiError(400, "A valid email is required.")
    if not display_name:
        raise ApiError(400, "Display name is required.")
    if body.role not in ROLES:
        raise ApiError(400, "Role must be admin, analyst or approver.")
    if len(body.password) < 8:
        raise ApiError(400, "Temporary password must be at least 8 characters.")
    if db.query(User).filter(User.email == email).first():
        raise ApiError(409, "A user with that email already exists.")
    new_user = User(
        organization_id="org-1", email=email, password_hash=hash_password(body.password),
        display_name=display_name, role=body.role, is_active=True, created_at=now(),
    )
    db.add(new_user)
    append_audit(db, event_type="user.created", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="USER_CREATED")
    db.commit()
    db.refresh(new_user)
    return public_user(new_user)


@users_router.patch("/{user_id}")
def patch_user(user_id: str, body: UserPatch, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise ApiError(404, "User not found")
    role = target.role if body.role is None else (body.role if body.role in ROLES else None)
    if not role:
        raise ApiError(400, "Invalid role.")
    active = target.is_active if body.is_active is None else bool(body.is_active)
    if target.id == user.id and (role != "admin" or not active):
        raise ApiError(400, "You cannot demote or deactivate your own account.")
    target.role = role
    target.is_active = active
    if body.display_name:
        target.display_name = body.display_name.strip()[:80]
    append_audit(db, event_type="user.updated", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="USER_UPDATED")
    db.commit()
    db.refresh(target)
    return public_user(target)


@notifications_router.get("")
def list_notifications(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter((Notification.user_id == user.id) | (Notification.user_id.is_(None)))
        .order_by(desc(Notification.created_at))
        .all()
    )
    return [
        {
            "id": n.id, "type": n.type, "title": n.title, "body": n.body,
            "read": bool(n.read), "created_at": n.created_at,
        }
        for n in rows
    ]


@notifications_router.patch("/{notification_id}/read")
def mark_read(notification_id: str, body: NotificationPatch = NotificationPatch(), user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    notification = db.get(Notification, notification_id)
    if not notification:
        raise ApiError(404, "Notification not found")
    if notification.user_id not in (None, user.id):
        raise ApiError(403, "This notification belongs to another user.")
    notification.read = body.read
    db.commit()
    return {"id": notification.id, "read": bool(notification.read)}
