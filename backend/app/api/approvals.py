"""Human approval inbox and the single-use approval decision endpoints.

Approval decisions are bound to exact validated arguments. When an approval
belongs to an agent run, the decision resumes that run through the orchestrator.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.core.exceptions import ApiError
from app.core.security import get_current_user
from app.database import get_db
from app.models import Approval, User
from app.platform_security import capabilities_for, org_id
from app.schemas import ApprovalIn
from app.serializers import approval_dict
from app.services import decide_approval, expire_stale_approvals

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _can_approve(user: User) -> bool:
    return "approve" in capabilities_for(user) or user.role in ("approver", "admin")


def _visible(db: DbSession, approval: Approval | None, user: User) -> Approval | None:
    """Evaluators see only their tenant; company users only their own org."""
    if not approval or approval.organization_id != org_id(user):
        return None
    return approval


@router.get("")
def list_approvals(
    status: str | None = None, agent: str | None = None, tool: str | None = None,
    q: str | None = None, _user: User = Depends(get_current_user), db: DbSession = Depends(get_db),
):
    expire_stale_approvals(db)
    rows = db.query(Approval).filter(Approval.organization_id == org_id(_user)).order_by(desc(Approval.created_at)).all()
    items = [approval_dict(db, a) for a in rows]
    if status:
        items = [a for a in items if a["status"] == status]
    if agent:
        items = [a for a in items if a["agent_name"] == agent]
    if tool:
        items = [a for a in items if a["tool_name"] == tool]
    if q:
        needle = q.lower()
        items = [a for a in items if needle in str(a).lower()]
    return items


@router.get("/{approval_id}")
def get_approval(approval_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    approval = _visible(db, db.get(Approval, approval_id), user)
    if not approval:
        raise ApiError(404, "Approval not found")
    return approval_dict(db, approval)


def _decide(approval_id: str, body: ApprovalIn, user: User, db: DbSession, approve: bool) -> JSONResponse:
    if not _can_approve(user):
        raise ApiError(403, "Your role cannot review approvals.")
    # Resolve tenant before deciding so one org cannot decide another's approval.
    approval = _visible(db, db.get(Approval, approval_id), user)
    if not approval:
        raise ApiError(404, "Approval not found")
    status, payload = decide_approval(db, approval_id=approval_id, user=user, approve=approve, reason=body.reason)
    response = JSONResponse(status_code=status, content=payload)
    if status == 200:
        # Resume the agent run bound to this approval, if any. The tool has already
        # been executed or rejected exactly once by decide_approval.
        try:
            from app.agent_runtime.orchestrator import handle_approval_decision
            result = handle_approval_decision(db, approval_id=approval_id, approved=approve)
            if result:
                payload["run"] = result
                response = JSONResponse(status_code=status, content=payload)
        except Exception:
            # Approval itself succeeded; a resume failure must not turn a real
            # decision into a false error. The run remains recoverable.
            pass
    return response


@router.post("/{approval_id}/approve")
def approve(approval_id: str, body: ApprovalIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    return _decide(approval_id, body, user, db, True)


@router.post("/{approval_id}/reject")
def reject(approval_id: str, body: ApprovalIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    return _decide(approval_id, body, user, db, False)
