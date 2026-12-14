"""Read-only health/readiness endpoint. No secrets, no invented uptime."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.security import get_current_user
from app.core.utils import now
from app.database import get_db
from app.governance import agt_adapter, evaluate_policy
from app.models import Agent, Approval, AuditEvent, Policy, ToolDefinition, ActionRequest
from app.services import tool_invocations

router = APIRouter(prefix="/system", tags=["health"])


@router.get("/health")
def health(db: DbSession = Depends(get_db)):
    policy_ok = False
    try:
        agent = db.query(Agent).filter(Agent.status == "active").first()
        probe = evaluate_policy(db, agent=agent, tool_name="__health_probe__", args={})
        policy_ok = probe.decision == "DENY" and probe.reason_code == "UNKNOWN_TOOL"
    except Exception:
        policy_ok = False
    database_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database_ok = False
    agt = agt_adapter.status()
    return {
        "status": "ok" if (policy_ok and database_ok) else "degraded",
        "service": "aiguard-api",
        "mode": "fastapi-sqlalchemy-" + ("postgresql" if settings.is_postgres else "sqlite"),
        "checks": {
            "api": "healthy",
            "database": "healthy" if database_ok else "unavailable",
            "policy_engine": "healthy" if policy_ok else "unavailable",
            "gateway": "ready",
            "protected_tools": "synthetic",
            "agt_adapter": "available" if agt["available"] else "optional (not installed)",
        },
        "counts": {
            "agents": db.query(Agent).count(),
            "activeAgents": db.query(Agent).filter(Agent.status == "active").count(),
            "activePolicies": db.query(Policy).filter(Policy.is_enabled.is_(True)).count(),
            "tools": db.query(ToolDefinition).count(),
            "requests": db.query(ActionRequest).count(),
            "pendingApprovals": db.query(Approval).filter(Approval.status == "pending").count(),
            "auditEvents": db.query(AuditEvent).count(),
        },
        "tools": tool_invocations(db),
        "integrations": {"agt": agt},
        "time": now(),
    }


@router.get("/ready")
def readiness(db: DbSession = Depends(get_db)):
    """Readiness: can the service accept work? Checks DB and policy engine only."""
    try:
        db.execute(text("SELECT 1"))
        agent = db.query(Agent).filter(Agent.status == "active").first()
        probe = evaluate_policy(db, agent=agent, tool_name="__ready_probe__", args={})
        ok = probe.decision == "DENY"
    except Exception:
        ok = False
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=200 if ok else 503, content={"ready": ok, "time": now()})


@router.get("/metrics")
def metrics(user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    """Platform metrics computed from persisted records, scoped to the caller's tenant."""
    from app.observability import platform_metrics
    from app.platform_security import is_platform_admin
    org = None if is_platform_admin(user) else user.organization_id
    return platform_metrics(db, organization_id=org)
