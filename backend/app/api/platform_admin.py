"""Platform administrator APIs: companies, users, system health, agent availability."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.core.exceptions import ApiError
from app.core.security import get_current_user, public_user
from app.database import get_db
from app.models import Organization, User
from app.models_platform import AgentDefinition, AgentRun, ConnectorCredential
from app.platform_security import is_platform_admin, org_id

router = APIRouter(prefix="/admin", tags=["platform-admin"])


def _guard(user: User) -> None:
    if not is_platform_admin(user):
        raise ApiError(403, "Platform administrator access is required.")


@router.get("/companies")
def companies(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    _guard(user)
    rows = db.query(Organization).order_by(Organization.created_at).all()
    out = []
    for org in rows:
        members = db.query(User).filter(User.organization_id == org.id).count()
        runs = db.query(AgentRun).filter(AgentRun.organization_id == org.id).count()
        connectors = db.query(ConnectorCredential).filter(
            ConnectorCredential.organization_id == org.id, ConnectorCredential.status == "connected"
        ).count()
        out.append({"id": org.id, "name": org.name, "created_at": org.created_at,
                    "members": members, "runs": runs, "connected_integrations": connectors})
    return {"items": out}


@router.get("/users")
def all_users(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    _guard(user)
    return {"items": [public_user(u) for u in db.query(User).order_by(User.created_at).all()]}


@router.patch("/users/{user_id}/active")
def set_active(user_id: str, active: bool, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    _guard(user)
    target = db.get(User, user_id)
    if not target:
        raise ApiError(404, "User not found")
    target.is_active = active
    db.commit()
    return {"id": target.id, "is_active": target.is_active}


@router.get("/health")
def platform_health(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    _guard(user)
    from app.core.config import settings
    from app.agent_runtime import lifecycle as life
    counts = {state: db.query(AgentRun).filter(AgentRun.state == state).count() for state in life.ALL_STATES}
    return {
        "companies": db.query(Organization).count(),
        "users": db.query(User).count(),
        "runs": counts,
        "gemini": {
            "configured": settings.gemini_configured,
            "model": settings.gemini_model,
            "mode": "gemini" if settings.gemini_configured else "sandbox",
        },
        "database": settings.database_url.split("://")[0],
        "note": "Counts come from persisted records; no simulated health data.",
    }


@router.get("/agents")
def platform_agents(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    _guard(user)
    rows = db.query(AgentDefinition).order_by(AgentDefinition.created_at).all()
    return {"items": [
        {"id": a.id, "organization_id": a.organization_id, "name": a.name, "model": a.model,
         "status": a.status, "allowed_tools": a.allowed_tools}
        for a in rows
    ]}
