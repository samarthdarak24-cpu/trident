"""Agent run API: create, inspect, list, cancel, resume. Tenant-scoped."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.agent_runtime import lifecycle as life
from app.agent_runtime.events import list_events
from app.agent_runtime.orchestrator import cancel_run, create_run, start_run
from app.core.exceptions import ApiError
from app.core.security import get_current_user
from app.database import get_db
from app.models import ActionRequest, Approval, AuditEvent, User
from app.models_platform import (
    AgentRun, Artifact, ExecutionReceipt, ExecutionStep, ToolCall, ToolResult, UsageRecord,
)
from app.platform_security import assert_tenant, capabilities_for, org_id, require_capability

router = APIRouter(prefix="/runs", tags=["agent-runs"])


class RunIn(BaseModel):
    instruction: str = Field(default="", max_length=4000)
    agent: str = "AIGuardAgent"
    environment: str = "production"
    idempotency_key: str | None = Field(default=None, max_length=120)


def run_dict(db: DbSession, run: AgentRun) -> dict:
    from app.services import mask_args
    plan = dict(run.plan or {})
    if plan.get("steps"):
        plan["steps"] = [
            {**step, "arguments": mask_args(step.get("arguments") or {})}
            for step in plan["steps"]
        ]
    steps = (
        db.query(ExecutionStep)
        .filter(ExecutionStep.run_id == run.id)
        .order_by(ExecutionStep.position)
        .all()
    )
    receipts = (
        db.query(ExecutionReceipt)
        .filter(ExecutionReceipt.run_id == run.id)
        .order_by(ExecutionReceipt.executed_at)
        .all()
    )
    tool_calls = (
        db.query(ToolCall)
        .filter(ToolCall.run_id == run.id)
        .order_by(ToolCall.created_at)
        .all()
    )
    request_ids = [c.request_id for c in tool_calls if c.request_id]
    requests = {
        r.id: r for r in db.query(ActionRequest).filter(ActionRequest.id.in_(request_ids)).all()
    } if request_ids else {}
    approvals = {
        a.action_request_id: a for a in db.query(Approval)
        .filter(Approval.organization_id == run.organization_id,
                Approval.action_request_id.in_(request_ids)).all()
    } if request_ids else {}
    call_by_step: dict[str, ToolCall] = {}
    for call in tool_calls:
        call_by_step[call.step_key] = call
    receipt_by_call = {r.tool_call_id: r for r in receipts}
    return {
        "id": run.id,
        "organization_id": run.organization_id,
        "user_id": run.user_id,
        "agent": run.agent_name,
        "instruction": run.instruction,
        "state": run.state,
        "model_mode": run.model_mode,
        "ai_provider": getattr(run, "ai_provider", None),
        "ai_model": getattr(run, "ai_model", None),
        "provider_mode": getattr(run, "provider_mode", None),
        "environment": run.environment,
        "plan": plan,
        "steps": [
            {
                "id": s.step_key, "position": s.position, "action": s.action, "tool": s.tool,
                "arguments": mask_args(s.arguments), "risk": s.risk, "requires_approval": s.requires_approval,
                "reason": s.reason, "status": s.status, "result_summary": s.result_summary,
                "decision": call_by_step.get(s.step_key).decision if call_by_step.get(s.step_key) else "",
                "reason_code": call_by_step.get(s.step_key).reason_code if call_by_step.get(s.step_key) else "",
                "policy_reason": (
                    requests.get(call_by_step[s.step_key].request_id).reason
                    if call_by_step.get(s.step_key) and requests.get(call_by_step[s.step_key].request_id) else ""
                ),
                "approval_id": (
                    approvals.get(call_by_step[s.step_key].request_id).id
                    if call_by_step.get(s.step_key) and approvals.get(call_by_step[s.step_key].request_id) else None
                ),
                "verification": (
                    receipt_by_call.get(call_by_step[s.step_key].id).verification_status
                    if call_by_step.get(s.step_key) and receipt_by_call.get(call_by_step[s.step_key].id) else "not_required"
                ),
                "started_at": s.started_at, "completed_at": s.completed_at,
            }
            for s in steps
        ],
        "tool_calls": [
            {
                "id": c.id, "step": c.step_key, "tool": c.tool_name, "arguments": mask_args(c.arguments),
                "decision": c.decision, "reason_code": c.reason_code, "request_id": c.request_id,
                "provider": c.provider, "status": c.status, "created_at": c.created_at,
                "policy_id": requests.get(c.request_id).policy_id if requests.get(c.request_id) else "",
                "policy_version": requests.get(c.request_id).policy_version if requests.get(c.request_id) else None,
                "policy_reason": requests.get(c.request_id).reason if requests.get(c.request_id) else "",
                "approval_id": approvals.get(c.request_id).id if approvals.get(c.request_id) else None,
                "approval_status": approvals.get(c.request_id).status if approvals.get(c.request_id) else None,
            }
            for c in tool_calls
        ],
        "results": [
            {
                "id": r.id, "tool_call_id": r.tool_call_id, "result": r.result,
                "provider_reference": r.provider_reference, "status": r.status, "created_at": r.created_at,
            }
            for r in db.query(ToolResult).filter(ToolResult.run_id == run.id).order_by(ToolResult.created_at).all()
        ],
        "receipts": [
            {
                "id": r.id, "tool_call_id": r.tool_call_id, "execution_id": r.execution_id,
                "tool": r.tool, "provider": r.provider,
                "input_summary": r.input_summary, "status": r.status,
                "provider_reference": r.provider_reference, "verification_status": r.verification_status,
                "verification_detail": r.verification_detail, "duration_ms": r.duration_ms,
                "error": r.error, "executed_at": r.executed_at,
            }
            for r in receipts
        ],
        "final_answer": run.final_answer,
        "error": run.error,
        "token_usage": run.token_usage or {},
        "cost_estimate": run.cost_estimate,
        "duration_ms": run.duration_ms,
        "created_at": run.created_at,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "updated_at": run.updated_at,
    }


def _recover_stale(db: DbSession) -> None:
    """Lazily heal runs abandoned by a crashed/restarted process.

    Threshold-guarded inside recover_stale_runs (live runs untouched, steps
    never replayed); failures here must never break a read.
    """
    try:
        from app.agent_runtime.reliability import recover_stale_runs

        recover_stale_runs(db)
    except Exception:
        db.rollback()


@router.post("", status_code=201)
def submit_task(body: RunIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "run_tasks")
    environment = body.environment if body.environment in ("production", "sandbox", "evaluation") else "production"
    run = create_run(
        db, user=user, instruction=body.instruction, agent_name=body.agent or "AIGuardAgent",
        environment=environment, idempotency_key=body.idempotency_key,
    )
    if run.state == life.CREATED:
        return start_run(db, run)
    return run_dict(db, run)


@router.get("")
def list_runs(
    limit: int = Query(default=50, ge=1, le=200),
    state: str | None = Query(default=None),
    mine: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    _recover_stale(db)
    query = db.query(AgentRun).filter(AgentRun.organization_id == org_id(user))
    caps = capabilities_for(user)
    if "view_runs" not in caps or mine:
        query = query.filter(AgentRun.user_id == user.id)
    if state:
        query = query.filter(AgentRun.state == state)
    rows = query.order_by(desc(AgentRun.created_at)).limit(limit).all()
    return {"items": [run_dict(db, r) for r in rows]}


@router.get("/{run_id}")
def get_run(run_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    _recover_stale(db)
    run = assert_tenant(db.get(AgentRun, run_id), user, "run")
    if "view_runs" not in capabilities_for(user) and run.user_id != user.id:
        raise ApiError(404, "Run not found")
    return run_dict(db, run)


@router.get("/{run_id}/events")
def get_run_events(run_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    run = assert_tenant(db.get(AgentRun, run_id), user, "run")
    if run.user_id != user.id and "view_runs" not in capabilities_for(user):
        raise ApiError(404, "Run not found")
    return {"runId": run.id, "state": run.state, "events": list_events(db, run.id)}


@router.get("/{run_id}/evidence")
def get_evidence(run_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    run = assert_tenant(db.get(AgentRun, run_id), user, "run")
    receipts = db.query(ExecutionReceipt).filter(ExecutionReceipt.run_id == run.id).order_by(ExecutionReceipt.executed_at).all()
    artifacts = db.query(Artifact).filter(Artifact.run_id == run.id).all()
    return {
        "runId": run.id,
        "state": run.state,
        "receipts": [
            {
                "id": r.id, "tool_call_id": r.tool_call_id, "execution_id": r.execution_id,
                "tool": r.tool, "provider": r.provider,
                "provider_reference": r.provider_reference, "verification_status": r.verification_status,
                "verification_detail": r.verification_detail, "duration_ms": r.duration_ms,
                "executed_at": r.executed_at, "error": r.error,
            }
            for r in receipts
        ],
        "artifacts": [{"id": a.id, "kind": a.kind, "name": a.name, "content": a.content, "created_at": a.created_at} for a in artifacts],
        "audit_events": [
            {"id": e.id, "type": e.event_type, "decision": e.decision, "reason_code": e.reason_code,
             "sequence": e.sequence_number, "hash": e.event_hash}
            for e in db.query(AuditEvent)
            .filter(AuditEvent.organization_id == run.organization_id)
            .order_by(AuditEvent.sequence_number)
            .all()
            if e.action_request_id in {c.request_id for c in db.query(ToolCall).filter(ToolCall.run_id == run.id).all()}
        ],
    }


@router.post("/{run_id}/cancel")
def cancel(run_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    run = assert_tenant(db.get(AgentRun, run_id), user, "run")
    if run.user_id != user.id and "approve" not in capabilities_for(user):
        raise ApiError(404, "Run not found")
    return cancel_run(db, run)


@router.post("/{run_id}/resume")
def resume(run_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    """Resume a run left in RUNNING by an interrupted worker (no side effects replayed)."""
    from app.agent_runtime.orchestrator import execute_steps
    run = assert_tenant(db.get(AgentRun, run_id), user, "run")
    if run.state not in (life.RUNNING, life.PLANNING, life.VALIDATING):
        raise ApiError(409, f"Run in state {run.state} cannot be resumed here.")
    return execute_steps(db, run, start_index=len(run.plan.get("steps", [])), summary=[])
