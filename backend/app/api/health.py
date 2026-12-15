"""Read-only health/readiness endpoint. No secrets, no invented uptime."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.security import get_current_user, get_current_user_optional
from app.core.utils import now
from app.database import get_db
from app.governance import agt_adapter, evaluate_policy
from app.models import Agent, Approval, AuditEvent, Policy, ToolDefinition, ActionRequest, User
from app.services import tool_invocations

router = APIRouter(prefix="/system", tags=["health"])


def _policy_probe_ok(db: DbSession, tool_name: str) -> bool:
    """Fail-closed probe on a transient agent: no tenant record is read."""
    try:
        probe_agent = Agent(name="__probe__", status="active", organization_id="")
        probe = evaluate_policy(db, agent=probe_agent, tool_name=tool_name, args={})
        return probe.decision == "DENY" and probe.reason_code == "UNKNOWN_TOOL"
    except Exception:
        return False


@router.get("/health")
def health(user: User | None = Depends(get_current_user_optional), db: DbSession = Depends(get_db)):
    """Public health returns service-level checks only.

    Tenant counts and invocation totals are private data: they are included
    only for authenticated callers and only for their own organization.
    """
    policy_ok = _policy_probe_ok(db, "__health_probe__")
    database_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database_ok = False
    agt = agt_adapter.status()
    body = {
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
        "time": now(),
    }
    if user is not None and user.organization_id:
        org = user.organization_id
        body["counts"] = {
            "agents": db.query(Agent).filter(Agent.organization_id == org).count(),
            "activeAgents": db.query(Agent).filter(
                Agent.organization_id == org, Agent.status == "active"
            ).count(),
            "activePolicies": db.query(Policy).filter(
                Policy.organization_id == org, Policy.is_enabled.is_(True)
            ).count(),
            "tools": db.query(ToolDefinition).filter(ToolDefinition.organization_id == org).count(),
            "requests": db.query(ActionRequest).filter(ActionRequest.organization_id == org).count(),
            "pendingApprovals": db.query(Approval).filter(
                Approval.organization_id == org, Approval.status == "pending"
            ).count(),
            "auditEvents": db.query(AuditEvent).filter(AuditEvent.organization_id == org).count(),
        }
        body["tools"] = tool_invocations(db, org)
        body["integrations"] = {"agt": agt}
    return body


@router.get("/ready")
def readiness(db: DbSession = Depends(get_db)):
    """Readiness: can the service accept work? Checks DB and policy engine only."""
    try:
        db.execute(text("SELECT 1"))
        ok = _policy_probe_ok(db, "__ready_probe__")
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
