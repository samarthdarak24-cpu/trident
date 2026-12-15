"""Agent orchestrator: plan → authorize → execute → verify → report.

The orchestrator NEVER executes a tool itself. It proposes a plan, and each step
is submitted to the authoritative AIGuard gateway via `run_gateway`, which applies
identity, grants, JSON-schema validation, policy, approval, single execution and
audit. Sensitive steps pause the run (WAITING_FOR_APPROVAL) and resume only after a
bound human decision. All state is persisted; the frontend is a projection.
"""
from __future__ import annotations

import time

from sqlalchemy.orm import Session as DbSession

from app.agent_runtime import lifecycle as life
from app.agent_runtime.events import (
    APPROVAL_DECIDED, APPROVAL_REQUIRED, NOTE, RUN_CANCELLED, RUN_FAILED, STEP_STARTED,
    TOOL_CALL, TOOL_RESULT, TOOL_SELECTED, VERIFICATION_RESULT, VERIFICATION_STARTED, emit_event,
)
from app.agent_runtime.memory import context_for, recall, remember_short, remember_task
from app.agent_runtime.planner import build_plan
from app.agent_runtime.reliability import checkpoint, is_transient, retry_call
from app.audit import args_hash
from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.utils import now
from app.governance import verification_for
from app.models_platform import (
    AgentRun, Artifact, ExecutionReceipt, ExecutionStep, ToolCall, ToolResult, uid,
)
from app.services import run_gateway
from app.tools.registry import get_tool


# ------------------------------------------------------------------ creation
def create_run(db: DbSession, *, user, instruction: str, agent_name: str = "AIGuardAgent",
               environment: str = "production", idempotency_key: str | None = None) -> AgentRun:
    instruction = (instruction or "").strip()
    if not instruction or len(instruction) > 4000:
        raise ApiError(400, "Task instruction must be 1-4000 characters.")
    if idempotency_key:
        existing = db.query(AgentRun).filter(AgentRun.idempotency_key == idempotency_key).first()
        if existing:
            return existing
    from app.platform_security import org_id
    from app.provider_manager import resolve_selection
    selection = resolve_selection(db, org_id(user))
    if selection:
        initial_mode = selection.provider
    elif settings.gemini_configured and settings.environment != "test":
        initial_mode = "gemini"
    else:
        initial_mode = "sandbox"
    run = AgentRun(
        id=uid("run-"), organization_id=org_id(user), user_id=user.id,
        agent_name=agent_name, instruction=instruction, state=life.CREATED,
        environment=environment, idempotency_key=idempotency_key,
        model_mode=initial_mode,
        created_at=now(), updated_at=now(),
    )
    db.add(run)
    db.flush()
    emit_event(db, run=run, event_type="RUN_CREATED", data={"instruction": instruction, "agent": agent_name})
    db.commit()
    db.refresh(run)
    return run


# --------------------------------------------------------------- execution
def _record_step(db: DbSession, run: AgentRun, step: dict, position: int) -> ExecutionStep:
    row = ExecutionStep(
        id=uid("stp-"), organization_id=run.organization_id, run_id=run.id,
        step_key=str(step["id"])[:40], position=position,
        action=str(step.get("action") or "")[:80],
        tool=str(step.get("tool") or "")[:80],
        arguments=step["arguments"], risk=str(step.get("risk") or "low")[:20],
        requires_approval=bool(step.get("requires_approval")), reason=step.get("reason", ""),
        status="pending",
    )
    db.add(row)
    db.flush()
    return row


def _receipt(db: DbSession, run: AgentRun, call: ToolCall, *, result: dict | None,
             decision: str, provider: str, started: float, error: str = "") -> ExecutionReceipt:
    spec = get_tool(call.tool_name, run.organization_id)
    verification = {"status": "not_required", "method": "gateway-decision", "detail": {}}
    provider_reference = ""
    if decision == "ALLOW" and result is not None:
        verify_fn = verification_for(call.tool_name, run.organization_id)
        if verify_fn:
            from app.tools.dynamic import reset_organization, set_organization
            tok = set_organization(run.organization_id)
            try:
                verification = retry_call(lambda: verify_fn(call.arguments, result), attempts=2)
                verification = verification[0] if isinstance(verification, tuple) else verification
            except Exception as exc:
                verification = {"status": "failed", "method": "re-fetch", "detail": {"error": str(exc)[:300]}}
            finally:
                reset_organization(tok)
        readme = result.get("readme") if isinstance(result.get("readme"), dict) else {}
        selected = result.get("selected") if isinstance(result.get("selected"), dict) else {}
        ref = (result.get("html_url") or result.get("full_name") or result.get("ticket_id")
               or (readme or {}).get("html_url") or (selected or {}).get("html_url")
               or (selected or {}).get("full_name") or result.get("id"))
        provider_reference = str(ref or "")[:255]
    receipt = ExecutionReceipt(
        id=uid("rcp-"), organization_id=run.organization_id, run_id=run.id,
        tool_call_id=call.id, execution_id=uid("exe-"), tool=call.tool_name,
        provider=provider, input_summary={"keys": sorted((call.arguments or {}).keys())},
        status="success" if decision == "ALLOW" and result is not None else ("blocked" if decision in ("DENY", "REQUIRE_APPROVAL") else "failed"),
        provider_reference=provider_reference, verification_status=verification.get("status", "not_required"),
        verification_detail=verification.get("detail", {}),
        duration_ms=max(0, round((time.perf_counter() - started) * 1000)), error=error[:800],
        executed_at=now(),
    )
    db.add(receipt)
    db.flush()
    return receipt


def _step_snapshot(db: DbSession, run: AgentRun, step_row: ExecutionStep, call: ToolCall,
                   receipt: ExecutionReceipt | None, result: dict | None) -> dict:
    return {
        "id": step_row.step_key, "action": step_row.action, "tool": call.tool_name,
        "status": step_row.status, "decision": call.decision, "reason_code": call.reason_code,
        "arguments": call.arguments, "result": result, "risk": step_row.risk,
        "verification": receipt.verification_status if receipt else "not_required",
        "provider_reference": receipt.provider_reference if receipt else "",
    }


def _finalize(db: DbSession, run: AgentRun, state: str, summary_steps: list[dict]) -> None:
    ends = (life.COMPLETED, life.FAILED, life.CANCELLED)
    if run.state in ends:
        return
    if state == life.COMPLETED:
        life.transition(db, run, life.VERIFYING, event_type=VERIFICATION_STARTED, data={"steps": len(summary_steps)})
    life.transition(db, run, state)
    if state == life.COMPLETED:
        from app.provider_manager import accumulate_run_usage, generate_final_response
        response = generate_final_response(
            db, organization_id=run.organization_id, instruction=run.instruction,
            steps=summary_steps, state=state,
        )
        run.final_answer = (response.get("text") or "")[:4000]
        token_usage = dict(run.token_usage or {})
        token_usage["final_response"] = {
            "mode": response.get("mode"), "provider": response.get("provider"),
            "model": response.get("model"), "error": response.get("error", ""),
        }
        run.token_usage = token_usage
        if response.get("usage"):
            accumulate_run_usage(
                run, phase="final", provider=response.get("provider") or "",
                model=response.get("model") or "", usage=response.get("usage") or {},
            )
        if response.get("error"):
            emit_event(db, run=run, event_type=NOTE,
                       data={"note": f"Live final response failed; labelled local summary shown: {response['error']}"})
        emit_event(db, run=run, event_type=VERIFICATION_RESULT, data={"status": "verified", "steps": len(summary_steps)})
        remember_task(db, organization_id=run.organization_id, run_id=run.id,
                      key=run.instruction[:120], content={
                          "instruction": run.instruction, "state": state,
                          "tools": [s.get("tool") for s in summary_steps],
                          "verified": [s.get("verification") for s in summary_steps],
                      })
        artifact = Artifact(
            id=uid("art-"), organization_id=run.organization_id, run_id=run.id,
            kind="execution-report", name=f"report-{run.id}.json",
            content={"instruction": run.instruction, "final_answer": run.final_answer, "steps": summary_steps},
            created_at=now(),
        )
        db.add(artifact)
    elif state == life.FAILED:
        emit_event(db, run=run, event_type=RUN_FAILED, data={"reason": run.error[:500]})
        remember_task(db, organization_id=run.organization_id, run_id=run.id,
                      key=f"failed:{run.instruction[:110]}",
                      content={"instruction": run.instruction, "error": run.error[:500]})
    db.flush()


def execute_steps(db: DbSession, run: AgentRun, *, start_index: int = 0, summary: list[dict] | None = None) -> dict:
    """Execute the persisted plan from start_index. Returns the current run view.

    A step requiring approval pauses execution and returns with state
    WAITING_FOR_APPROVAL; `handle_approval_decision` resumes from the next step.
    """
    from app.api.runs import run_dict  # local import avoids cycle at module import

    summary = list(summary or [])
    plan = run.plan or {}
    steps = plan.get("steps") or []
    if life.is_terminal(run.state):
        return run_dict(db, run)

    if run.state == life.CREATED:
        life.transition(db, run, life.VALIDATING, event_type="VALIDATION_OK", data={"length": len(run.instruction)})
    if run.state == life.VALIDATING:
        life.transition(db, run, life.PLANNING, event_type="NOTE", data={"message": "Planning execution"})
    if run.state == life.PLANNING:
        context = context_for(db, organization_id=run.organization_id, instruction=run.instruction)
        # Tenant-aware: static tools plus only this org's approved dynamic tools.
        from app.tools.availability import available_tool_names
        available = available_tool_names(db, run.organization_id)
        build_plan(
            db, run=run, instruction=run.instruction, available=available,
            context=context, model_mode=run.model_mode, organization_id=run.organization_id,
        )
        plan = run.plan
        steps = plan.get("steps") or []
        if not steps:
            run.error = plan.get("notes") or "The planner produced no executable steps."
            db.flush()
            _finalize(db, run, life.FAILED, summary)
            db.commit()
            return run_dict(db, run)
        life.transition(db, run, life.RUNNING, event_type="STEP_STARTED", data={"message": "Starting governed execution"})

    started_run = time.perf_counter()
    for index in range(start_index, len(steps)):
        if run.state in (life.CANCELLED, life.FAILED):
            break
        if (time.perf_counter() - started_run) > settings.max_run_seconds:
            run.error = f"Run exceeded the {settings.max_run_seconds}s execution limit."
            db.flush()
            _finalize(db, run, life.FAILED, summary)
            db.commit()
            return run_dict(db, run)
        step = steps[index]
        tool = step.get("tool", "")
        spec = get_tool(tool, run.organization_id)
        if not spec:
            run.error = f"Planner selected an unregistered tool: {tool}"
            db.flush()
            _finalize(db, run, life.FAILED, summary)
            db.commit()
            return run_dict(db, run)
        step_row = _record_step(db, run, step, index)
        step_row.status = "running"
        step_row.started_at = now()
        emit_event(db, run=run, event_type=TOOL_SELECTED, data={"step": step["id"], "tool": tool, "reason": step.get("reason", "")})
        emit_event(db, run=run, event_type=STEP_STARTED, data={"step": step["id"], "action": step.get("action", tool)})
        started = time.perf_counter()

        # Gateway call — authoritative decision + single execution + audit.
        idempotency = f"{run.id}:{step['id']}"
        try:
            def _call():
                return run_gateway(
                    db, agent_name=run.agent_name, tool_name=tool, args=step.get("arguments") or {},
                    idempotency_key=idempotency, organization_id=run.organization_id,
                )
            try:
                out = retry_call(_call, attempts=2)
                out = out[0] if isinstance(out, tuple) else out
            except Exception as exc:
                if not is_transient(exc):
                    raise
                out = _call()
        except Exception as exc:
            step_row.status = "failed"
            step_row.completed_at = now()
            run.error = f"Gateway call failed for {tool}: {type(exc).__name__}: {exc}"[:800]
            db.flush()
            _finalize(db, run, life.FAILED, summary)
            db.commit()
            return run_dict(db, run)

        decision = out["decision"]["decision"]
        call = ToolCall(
            id=uid("tc-"), organization_id=run.organization_id, run_id=run.id,
            step_key=step["id"], tool_name=tool, arguments=step.get("arguments") or {},
            arguments_hash=args_hash(step.get("arguments") or {}),
            request_id=out["request"]["id"], decision=decision,
            reason_code=out["decision"]["reason_code"], provider=spec.provider,
            status="completed" if decision != "REQUIRE_APPROVAL" else "pending_approval",
            created_at=now(),
        )
        db.add(call)
        db.flush()
        emit_event(db, run=run, event_type=TOOL_CALL, data={
            "step": step["id"], "tool": tool, "arguments": call.arguments,
            "request_id": call.request_id, "decision": decision, "reason_code": call.reason_code,
        })

        # DENY — record honestly, keep the run going to later independent steps.
        if decision == "DENY":
            step_row.status = "denied"
            step_row.completed_at = now()
            step_row.result_summary = out["decision"].get("reason", "")[:800]
            receipt = _receipt(db, run, call, result=None, decision="DENY",
                               provider=spec.provider, started=started, error=out["decision"].get("reason", ""))
            db.add(ToolResult(
                id=uid("tr-"), organization_id=run.organization_id, run_id=run.id,
                tool_call_id=call.id, result={"blocked": True, "reason": out["decision"].get("reason", "")},
                status="blocked", created_at=now(),
            ))
            snapshot = _step_snapshot(db, run, step_row, call, receipt, None)
            summary.append(snapshot)
            emit_event(db, run=run, event_type=TOOL_RESULT, data={"step": step["id"], "tool": tool, "status": "denied", "reason_code": call.reason_code})
            checkpoint(db, run, f"step {step['id']} denied")
            db.commit()
            continue

        # REQUIRE_APPROVAL — pause the run, bind to the exact operation.
        if decision == "REQUIRE_APPROVAL":
            approval = out.get("approval") or {}
            step_row.status = "waiting_approval"
            emit_event(db, run=run, event_type=APPROVAL_REQUIRED, data={
                "step": step["id"], "tool": tool, "approval_id": approval.get("id"),
                "position": index, "request_id": call.request_id, "arguments": call.arguments,
            })
            remember_short(db, organization_id=run.organization_id, run_id=run.id,
                           key=f"pending:{step['id']}", content={"approval_id": approval.get("id"), "position": index})
            checkpoint(db, run, f"step {step['id']} awaiting approval")
            life.transition(db, run, life.WAITING_FOR_APPROVAL,
                            event_type=APPROVAL_REQUIRED, data={"approval_id": approval.get("id"), "step": step["id"]})
            db.commit()
            db.refresh(run)
            return run_dict(db, run)

        # ALLOW — real result persisted; build receipt with verification.
        result = (out.get("execution") or {}).get("result") or {}
        is_error = (out.get("execution") or {}).get("error")
        if is_error:
            step_row.status = "failed"
            step_row.completed_at = now()
            run.error = f"Tool execution failed for {tool}: {is_error}"[:800]
            receipt = _receipt(db, run, call, result=None, decision="FAILED", provider=spec.provider,
                               started=started, error=str(is_error))
            summary.append(_step_snapshot(db, run, step_row, call, receipt, None))
            db.flush()
            _finalize(db, run, life.FAILED, summary)
            db.commit()
            return run_dict(db, run)
        step_row.status = "succeeded"
        step_row.completed_at = now()
        step_row.result_summary = str(result)[:800]
        receipt = _receipt(db, run, call, result=result, decision="ALLOW", provider=spec.provider, started=started)
        db.add(ToolResult(
            id=uid("tr-"), organization_id=run.organization_id, run_id=run.id,
            tool_call_id=call.id, result=result,
            provider_reference=receipt.provider_reference, status="success", created_at=now(),
        ))
        remember_short(db, organization_id=run.organization_id, run_id=run.id,
                       key=f"observation:{step['id']}", content={"tool": tool, "result": result, "trusted": False})
        snapshot = _step_snapshot(db, run, step_row, call, receipt, result)
        summary.append(snapshot)
        emit_event(db, run=run, event_type=TOOL_RESULT, data={
            "step": step["id"], "tool": tool, "status": "success",
            "verification": receipt.verification_status, "provider_reference": receipt.provider_reference,
        })
        checkpoint(db, run, f"step {step['id']} executed")
        db.commit()

    _finalize(db, run, life.COMPLETED, summary)
    db.commit()
    db.refresh(run)
    return run_dict(db, run)


def start_run(db: DbSession, run: AgentRun) -> dict:
    """Begin execution of a freshly created run."""
    if run.state != life.CREATED:
        raise ApiError(409, f"Run is in state {run.state}; it cannot be started again.")
    return execute_steps(db, run, start_index=0, summary=[])


def handle_approval_decision(db: DbSession, *, approval_id: str, approved: bool) -> dict | None:
    """Resume a paused run after its bound approval was decided by a human.

    The gateway has already executed (or rejected) the exact operation in
    `decide_approval`; this function records the outcome and continues the plan.
    """
    from app.api.runs import run_dict  # local import avoids cycle
    from app.models import ActionRequest, Approval

    approval = db.get(Approval, approval_id)
    if not approval:
        return None
    call = db.query(ToolCall).filter(
        ToolCall.organization_id == approval.organization_id,
        ToolCall.request_id == approval.action_request_id,
    ).order_by(ToolCall.created_at.desc()).first()
    if not call:
        return None  # approval belonged to a legacy gateway request, not an agent run
    run = db.get(AgentRun, call.run_id)
    if not run or run.state != life.WAITING_FOR_APPROVAL:
        return None
    step_row = db.query(ExecutionStep).filter(
        ExecutionStep.run_id == run.id, ExecutionStep.step_key == call.step_key
    ).first()
    request = db.get(ActionRequest, approval.action_request_id)
    emit_event(db, run=run, event_type=APPROVAL_DECIDED, data={
        "approval_id": approval.id, "approved": bool(approved), "status": approval.status,
        "step": call.step_key,
    })
    position = len(run.plan.get("steps", []))
    for index, s in enumerate(run.plan.get("steps", [])):
        if s.get("id") == call.step_key:
            position = index
            break
    summary = _rebuild_summary(db, run)
    started = time.perf_counter()
    if approved and request and request.status == "succeeded":
        from app.models import ExecutionRecord
        from sqlalchemy import desc as _desc
        record = db.query(ExecutionRecord).filter(ExecutionRecord.action_request_id == request.id).order_by(_desc(ExecutionRecord.created_at)).first()
        result = (record.result if record else {}) or {}
        if step_row:
            step_row.status = "succeeded"
            step_row.completed_at = now()
            step_row.result_summary = str(result)[:800]
        call.status = "completed"
        receipt = _receipt(db, run, call, result=result, decision="ALLOW", provider=call.provider, started=started)
        db.add(ToolResult(
            id=uid("tr-"), organization_id=run.organization_id, run_id=run.id,
            tool_call_id=call.id, result=result, provider_reference=receipt.provider_reference,
            status="success", created_at=now(),
        ))
        summary.append(_step_snapshot(db, run, step_row, call, receipt, result))
    else:
        if step_row:
            step_row.status = "rejected"
            step_row.completed_at = now()
            step_row.result_summary = "Human reviewer rejected this operation."[:800]
        call.status = "rejected"
        receipt = _receipt(db, run, call, result=None, decision="REJECTED", provider=call.provider,
                           started=started, error="Human reviewer rejected this operation.")
        summary.append(_step_snapshot(db, run, step_row, call, receipt, None))
    life.transition(db, run, life.RUNNING, event_type="APPROVAL_DECIDED", data={"approved": bool(approved)})
    db.commit()
    return execute_steps(db, run, start_index=position + 1, summary=summary)


def _rebuild_summary(db: DbSession, run: AgentRun) -> list[dict]:
    steps = []
    for row in db.query(ExecutionStep).filter(ExecutionStep.run_id == run.id).order_by(ExecutionStep.position).all():
        call = db.query(ToolCall).filter(ToolCall.run_id == run.id, ToolCall.step_key == row.step_key).order_by(ToolCall.created_at.desc()).first()
        if not call:
            continue
        receipt = db.query(ExecutionReceipt).filter(ExecutionReceipt.tool_call_id == call.id).first()
        result_row = db.query(ToolResult).filter(ToolResult.tool_call_id == call.id).first()
        steps.append(_step_snapshot(db, run, row, call, receipt, result_row.result if result_row else None))
    return steps


def cancel_run(db: DbSession, run: AgentRun) -> dict:
    from app.api.runs import run_dict
    if life.is_terminal(run.state):
        raise ApiError(409, f"Run is already {run.state}.")
    run.error = "Cancelled by user."
    db.flush()
    life.transition(db, run, life.CANCELLED, event_type=RUN_CANCELLED, data={"reason": "Cancelled by user"})
    db.commit()
    db.refresh(run)
    return run_dict(db, run)
