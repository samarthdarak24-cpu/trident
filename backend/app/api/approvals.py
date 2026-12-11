"""Human approval inbox and the single-use approval decision endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.models import Approval, User
from app.schemas import ApprovalIn
from app.serializers import approval_dict
from app.services import decide_approval, expire_stale_approvals

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("")
def list_approvals(
    status: str | None = None, agent: str | None = None, tool: str | None = None,
    q: str | None = None, _user: User = Depends(get_current_user), db: DbSession = Depends(get_db),
):
    expire_stale_approvals(db)
    items = [approval_dict(db, a) for a in db.query(Approval).order_by(desc(Approval.created_at)).all()]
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
def get_approval(approval_id: str, _user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    approval = db.get(Approval, approval_id)
    if not approval:
        raise ApiError(404, "Approval not found")
    return approval_dict(db, approval)


@router.post("/{approval_id}/approve")
def approve(approval_id: str, body: ApprovalIn, user: User = Depends(require_roles("approver", "admin")), db: DbSession = Depends(get_db)):
    status, payload = decide_approval(db, approval_id=approval_id, user=user, approve=True, reason=body.reason)
    return JSONResponse(status_code=status, content=payload)


@router.post("/{approval_id}/reject")
def reject(approval_id: str, body: ApprovalIn, user: User = Depends(require_roles("approver", "admin")), db: DbSession = Depends(get_db)):
    status, payload = decide_approval(db, approval_id=approval_id, user=user, approve=False, reason=body.reason)
    return JSONResponse(status_code=status, content=payload)
