"""Gateway enforcement endpoints and the action-request feed."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.governance import evaluate_policy
from app.models import ActionRequest, Agent, User
from app.platform_security import org_id
from app.schemas import GatewayCallIn
from app.serializers import request_dict
from app.services import run_gateway, tool_invocations

gateway = APIRouter(prefix="/gateway", tags=["gateway"])
requests_router = APIRouter(prefix="/action-requests", tags=["gateway"])


@gateway.post("/demo")
def demo(body: GatewayCallIn, db: DbSession = Depends(get_db)):
    """Public, side-effect-free policy preview for the landing page.

    Security invariant C4 (no direct bypass): this unauthenticated route must
    never execute a protected tool, persist an action request, create an
    approval, or append audit events. It evaluates the same deterministic
    policy as the real gateway and returns the decision only.
    """
    tool_name = body.tool or "get_ticket"
    args = body.args or {}
    agent = db.query(Agent).filter(Agent.name == (body.agent or "SupportBot")).first()
    decision = evaluate_policy(db, agent=agent, tool_name=tool_name, args=args)
    return {
        "request": None,
        "decision": decision.to_dict(),
        "execution": {
            "tool": tool_name,
            "invoked": False,
            "note": "Public demonstration — policy evaluation only. No request stored, no approval created, no tool invoked.",
        },
        "approval": None,
        "toolInvocations": tool_invocations(db),
        "simulation": True,
    }


@gateway.post("/evaluate")
def evaluate(body: GatewayCallIn, _user: User = Depends(require_roles("admin", "analyst")), db: DbSession = Depends(get_db)):
    tenant = org_id(_user)
    agent = db.query(Agent).filter(
        Agent.organization_id == tenant, Agent.name == body.agent
    ).first() or db.get(Agent, body.agent)
    if agent and agent.organization_id != tenant:
        agent = None
    decision = evaluate_policy(db, agent=agent, tool_name=body.tool, args=body.args, organization_id=tenant)
    return {
        "decision": decision.to_dict(), "dry_run": True, "tool_invoked": False,
        "note": "Evaluation only — no action request was stored and no tool was called.",
    }


@gateway.post("/execute")
def execute(body: GatewayCallIn, _user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    key = body.idempotency_key[:100] if isinstance(body.idempotency_key, str) and body.idempotency_key else None
    return run_gateway(
        db, agent_name=body.agent, tool_name=body.tool, args=body.args,
        idempotency_key=key, organization_id=org_id(_user),
    )


@requests_router.get("")
def list_requests(
    q: str | None = None, decision: str | None = None, agent: str | None = None,
    tool: str | None = None, offset: int = 0, limit: int = Query(default=200, ge=1, le=200),
    user: User = Depends(get_current_user), db: DbSession = Depends(get_db),
):
    rows = (
        db.query(ActionRequest)
        .filter(ActionRequest.organization_id == org_id(user))
        .order_by(desc(ActionRequest.created_at))
        .all()
    )
    items = [request_dict(r) for r in rows]
    if decision:
        items = [r for r in items if r["decision"] == decision]
    if agent:
        items = [r for r in items if r["agent_name"] == agent]
    if tool:
        items = [r for r in items if r["tool_name"] == tool]
    if q:
        needle = q.lower()
        items = [r for r in items if needle in str(r).lower()]
    total = len(items)
    offset = max(0, offset)
    return {"items": items[offset:offset + limit], "total": total, "offset": offset, "limit": limit}


@requests_router.get("/{request_id}")
def get_request(request_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    request = db.get(ActionRequest, request_id)
    if not request or request.organization_id != org_id(user):
        raise ApiError(404, "Action request not found")
    return request_dict(request)
