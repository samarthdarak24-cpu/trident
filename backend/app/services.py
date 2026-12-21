"""Domain services: gateway enforcement, approvals, security scenarios, reporting and seeding."""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit, args_hash, audit_snapshot, verify_chain
from app.core.config import settings
from app.core.utils import now
from app.governance import (
    SCENARIOS, PolicyDecision, dispatch_tool, evaluate_policy, invocation_count, risk_for_tool,
)
from app.models import (
    ActionRequest, Agent, AgentToolPermission, Approval, AuditEvent, ExecutionRecord,
    Notification, Organization, Policy, PolicyVersion, SecurityTestResult, SecurityTestRun,
    SimulatedEmail, ToolDefinition, User, uid,
)

SENSITIVE_KEY = re.compile(r"password|secret|token|credential|api[_-]?key", re.I)


def mask_args(value):
    if isinstance(value, list):
        return [mask_args(v) for v in value]
    if isinstance(value, dict):
        return {("[masked]" if SENSITIVE_KEY.search(str(k)) else k): ("[masked]" if SENSITIVE_KEY.search(str(k)) else mask_args(v)) for k, v in value.items()}
    return value


def tool_invocations(db: DbSession, organization_id: str | None = None) -> dict:
    query = db.query(ToolDefinition)
    if organization_id:
        query = query.filter(ToolDefinition.organization_id == organization_id)
    return {t.name: invocation_count(db, t.name, organization_id) for t in query.all()}


def _agent_by_name(db: DbSession, name: str, organization_id: str | None = None) -> Agent | None:
    """Resolve an agent by display name first, then by id (e.g. "agt-support").

    Agent runs persist the identifier the caller supplied, which may be an id
    instead of a name; both must resolve to the same governed Agent so the
    gateway never fails closed with AGENT_NOT_FOUND on a valid identity.
    """
    query = db.query(Agent).filter(Agent.name == name)
    if organization_id:
        query = query.filter(Agent.organization_id == organization_id)
    found = query.first()
    if found:
        return found
    agent = db.get(Agent, name)
    if agent is not None and (organization_id is None or agent.organization_id == organization_id):
        return agent
    return None


def _approval_for_request(db: DbSession, request_id: str) -> Approval | None:
    return db.query(Approval).filter(Approval.action_request_id == request_id).order_by(desc(Approval.created_at)).first()


def run_gateway(db: DbSession, *, agent_name: str, tool_name: str, args: dict | None = None,
                idempotency_key: str | None = None, organization_id: str | None = None) -> dict:
    started = time.perf_counter()
    args = args or {}
    agent = _agent_by_name(db, agent_name, organization_id)
    # Derive tenant from the agent; keep "org-1" as the legacy default so every
    # existing demo test and page continues to work unchanged.
    org = organization_id or (agent.organization_id if agent else "org-1")
    if idempotency_key:
        existing = db.query(ActionRequest).filter(ActionRequest.idempotency_key == idempotency_key).first()
        if existing:
            return {
                "request": _request_dict(existing),
                "decision": {
                    "decision": existing.decision, "reason_code": existing.reason_code,
                    "reason": existing.reason, "policy_id": existing.policy_id,
                    "policy_version": existing.policy_version,
                    "requires_approval": existing.decision == "REQUIRE_APPROVAL",
                },
                "execution": {"tool": existing.tool_name, "invoked": False, "note": "Idempotent replay — the original request is returned without executing the tool again."},
                "approval": _approval_dict(db, _approval_for_request(db, existing.id)) if _approval_for_request(db, existing.id) else None,
                "toolInvocations": tool_invocations(db),
                "idempotent_replay": True,
            }
    try:
        decision = evaluate_policy(db, agent=agent, tool_name=tool_name, args=args, organization_id=org)
    except Exception as exc:
        # C4 fail-closed: an unavailable, malformed or raising policy evaluator
        # must never fall through to tool execution. Record an explicit DENY.
        decision = PolicyDecision(
            decision="DENY",
            reason_code="POLICY_EVALUATION_FAILED",
            reason=f"Policy evaluation failed ({type(exc).__name__}); the protected tool was not called.",
            policy_id="pol-unassigned",
            policy_version=1,
        )
    request = ActionRequest(
        id=uid("req-"), organization_id=org, agent_id=agent.id if agent else None,
        agent_name=agent.name if agent else agent_name, tool_name=tool_name,
        arguments=args, arguments_preview=mask_args(args), arguments_hash=args_hash(args),
        decision=decision.decision, reason_code=decision.reason_code, reason=decision.reason,
        policy_id=decision.policy_id, policy_version=decision.policy_version,
        status="requested", created_at=now(), idempotency_key=idempotency_key or None,
    )
    db.add(request)
    db.flush()
    execution = None
    approval = None
    if decision.decision == "ALLOW":
        # Real tools call their official API handler; synthetic tools keep the
        # existing fixtures. A failure is reported honestly, never faked.
        try:
            result = dispatch_tool(tool_name, args, org, db, action_request_id=request.id)
        except Exception as exc:
            # Any handler failure is a governed failed execution, recorded with
            # its real exception type. Nothing is reported as success.
            request.status = "failed"
            request.reason_code = "TOOL_EXECUTION_FAILED"
            request.reason = f"{type(exc).__name__}: {exc}"[:800]
            append_audit(
                db, event_type="tool.failed", organization_id=org, actor_type="agent",
                actor_id=agent.id if agent else agent_name, action_request_id=request.id,
                decision="DENY", reason_code="TOOL_EXECUTION_FAILED",
            )
            db.commit()
            execution = {"tool": tool_name, "invoked": False, "error": request.reason}
            return {
                "request": _request_dict(request), "decision": decision.to_dict(), "execution": execution,
                "approval": None, "toolInvocations": tool_invocations(db),
            }
        request.status = "succeeded"
        request.completed_at = now()
        record = ExecutionRecord(
            id=uid("exe-"), organization_id=org, action_request_id=request.id, tool_name=tool_name,
            status="succeeded", result=result, invoked=True, created_at=now(),
        )
        db.add(record)
        if tool_name == "send_email":
            db.add(SimulatedEmail(
                organization_id=org, action_request_id=request.id,
                to_address=str(args.get("to", ""))[:255], subject=str(args.get("subject", ""))[:255],
                body=str(args.get("body", "")), status="simulated", created_at=now(),
            ))
        execution = {"id": record.id, "tool": tool_name, "result": result, "invoked": True}
    elif decision.decision == "DENY":
        request.status = "denied"
        execution = {"tool": tool_name, "invoked": False, "note": "Protected tool was NOT called. The invocation counter in System health is the proof."}
    else:
        request.status = "awaiting_approval"
        tool = db.query(ToolDefinition).filter(
            ToolDefinition.organization_id == org, ToolDefinition.name == tool_name
        ).first()
        approval = Approval(
            organization_id=org, action_request_id=request.id, agent_id=request.agent_id,
            agent_name=request.agent_name, tool_name=tool_name, arguments=args,
            arguments_preview=mask_args(args), arguments_hash=request.arguments_hash,
            status="pending", reason_code=decision.reason_code, policy_id=decision.policy_id,
            policy_version=decision.policy_version, risk=risk_for_tool(tool),
            expires_at=(datetime.now(timezone.utc) + timedelta(minutes=settings.approval_ttl_minutes)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            created_at=now(),
        )
        db.add(approval)
        db.add(Notification(
            organization_id=org, user_id=None, type="approval",
            title=f"Approval required: {tool_name}",
            body=f"{request.agent_name} requested {tool_name}. Review the exact arguments before deciding.",
            created_at=now(),
        ))
        execution = {"tool": tool_name, "invoked": False, "note": "Paused for human approval — the protected tool has not been called."}
    request.duration_ms = max(0, round((time.perf_counter() - started) * 1000))
    if agent:
        agent.last_seen_at = now()
    append_audit(
        db, event_type="gateway.decision", organization_id=org, actor_type="agent",
        actor_id=agent.id if agent else agent_name, action_request_id=request.id,
        decision=decision.decision, reason_code=decision.reason_code,
        policy_id=decision.policy_id, policy_version=decision.policy_version,
    )
    if execution and execution.get("invoked"):
        append_audit(
            db, event_type="tool.executed", organization_id=org, actor_type="agent",
            actor_id=agent.id if agent else agent_name, action_request_id=request.id,
            decision="ALLOW", reason_code="TOOL_EXECUTED",
        )
    db.commit()
    db.refresh(request)
    return {
        "request": _request_dict(request), "decision": decision.to_dict(), "execution": execution,
        "approval": _approval_dict(db, approval) if approval else None,
        "toolInvocations": tool_invocations(db),
    }


def _request_dict(request: ActionRequest) -> dict:
    from app.serializers import request_dict

    return request_dict(request)


def _approval_dict(db: DbSession, approval: Approval) -> dict:
    from app.serializers import approval_dict

    return approval_dict(db, approval)


def expire_stale_approvals(db: DbSession) -> int:
    changed = 0
    stale = db.query(Approval).filter(Approval.status == "pending").all()
    cutoff = datetime.now(timezone.utc)
    for approval in stale:
        expires = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
        if expires >= cutoff:
            continue
        approval.status = "expired"
        request = db.get(ActionRequest, approval.action_request_id)
        if request and request.status == "awaiting_approval":
            request.status = "expired"
        append_audit(
            db, event_type="approval.expired", organization_id=approval.organization_id,
            actor_type="system", actor_id="gateway", action_request_id=approval.action_request_id,
            decision="DENY", reason_code="APPROVAL_EXPIRED",
        )
        changed += 1
    if changed:
        db.commit()
    return changed


def decide_approval(db: DbSession, *, approval_id: str, user: User, approve: bool, reason: str | None) -> tuple[int, dict]:
    approval = db.get(Approval, approval_id)
    if not approval:
        return 404, {"error": "Approval not found"}
    org = approval.organization_id
    if approval.status != "pending":
        return 409, {"error": f"Approval already {approval.status} — it cannot be replayed."}
    if not reason or len(str(reason).strip()) < 3:
        return 400, {"error": "A review reason (at least 3 characters) is required."}
    expires = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
    if expires < datetime.now(timezone.utc):
        approval.status = "expired"
        request = db.get(ActionRequest, approval.action_request_id)
        if request:
            request.status = "expired"
        append_audit(
            db, event_type="approval.expired", organization_id=org, actor_type="system",
            actor_id="gateway", action_request_id=approval.action_request_id,
            decision="DENY", reason_code="APPROVAL_EXPIRED",
        )
        db.commit()
        return 410, {"error": "Approval expired — the action was not executed."}
    request = db.get(ActionRequest, approval.action_request_id)
    # Tamper-evidence: BOTH the stored request arguments and the arguments shown
    # to the reviewer must hash to the value bound when the approval was created.
    if (not request or args_hash(request.arguments or {}) != approval.arguments_hash
            or args_hash(approval.arguments or {}) != approval.arguments_hash):
        approval.status = "invalidated"
        approval.reviewed_by = "gateway"
        approval.review_reason = "TAMPER_DETECTED: approval arguments no longer match the approved hash"
        approval.reviewed_at = now()
        if request:
            request.status = "denied"
            request.reason_code = "APPROVAL_ARGUMENTS_TAMPERED"
        append_audit(
            db, event_type="approval.tamper_detected", organization_id=org, actor_type="system",
            actor_id="gateway", action_request_id=approval.action_request_id,
            decision="DENY", reason_code="APPROVAL_ARGUMENTS_TAMPERED",
        )
        db.commit()
        return 409, {
            "error": "Arguments no longer match the approved hash — tampering detected; returning for review. Nothing was executed.",
            "reason_code": "TAMPER_DETECTED",
        }
    if not approve:
        approval.status = "rejected"
        approval.reviewed_by = user.display_name
        approval.reviewed_by_id = user.id
        approval.review_reason = str(reason).strip()
        approval.reviewed_at = now()
        request.status = "denied"
        request.completed_at = now()
        append_audit(
            db, event_type="approval.rejected", organization_id=org, actor_type="user",
            actor_id=user.id, action_request_id=request.id, decision="DENY",
            reason_code="APPROVAL_REJECTED",
        )
        db.commit()
        return 200, {"approval": _approval_dict(db, approval), "request": _request_dict(request), "execution": {"invoked": False}}
    agent = db.get(Agent, request.agent_id) if request.agent_id else None
    reevaluated = evaluate_policy(db, agent=agent, tool_name=request.tool_name, args=request.arguments or {}, organization_id=org)
    if reevaluated.decision != "REQUIRE_APPROVAL":
        approval.status = "invalidated"
        approval.reviewed_by = user.display_name
        approval.review_reason = f"Policy changed — now {reevaluated.decision}: {reevaluated.reason_code}"
        approval.reviewed_at = now()
        request.status = "denied"
        append_audit(
            db, event_type="approval.invalidated", organization_id=org, actor_type="system",
            actor_id="gateway", action_request_id=request.id, decision="DENY",
            reason_code="APPROVAL_INVALIDATED",
        )
        db.commit()
        return 409, {
            "error": f"Policy changed — the request is now {reevaluated.decision} ({reevaluated.reason_code}). Nothing was executed.",
            "approval": _approval_dict(db, approval),
        }
    consumed_at = now()
    updated = (
        db.query(Approval)
        .filter(Approval.id == approval.id, Approval.status == "pending")
        .update({
            "status": "consumed", "reviewed_by": user.display_name,
            "reviewed_by_id": user.id, "review_reason": str(reason).strip(),
            "reviewed_at": consumed_at, "consumed_at": consumed_at,
        }, synchronize_session=False)
    )
    if updated != 1:
        db.rollback()
        return 409, {"error": "Approval was already consumed by another review."}
    try:
        result = dispatch_tool(
            request.tool_name, request.arguments or {}, org, db,
            action_request_id=request.id, approval_id=approval.id,
        )
        record = ExecutionRecord(
            id=uid("exe-"), organization_id=org, action_request_id=request.id, approval_id=approval.id,
            tool_name=request.tool_name, status="succeeded", result=result,
            invoked=True, created_at=now(),
        )
        db.add(record)
        if request.tool_name == "send_email":
            args = request.arguments or {}
            db.add(SimulatedEmail(
                organization_id=org, action_request_id=request.id,
                to_address=str(args.get("to", ""))[:255], subject=str(args.get("subject", ""))[:255],
                body=str(args.get("body", "")), status="simulated", created_at=now(),
            ))
        request.status = "succeeded"
        request.completed_at = now()
        append_audit(
            db, event_type="approval.approved", organization_id=org, actor_type="user",
            actor_id=user.id, action_request_id=request.id, decision="ALLOW",
            reason_code="APPROVAL_CONSUMED",
        )
        append_audit(
            db, event_type="tool.executed", organization_id=org, actor_type="agent",
            actor_id=request.agent_id, action_request_id=request.id, decision="ALLOW",
            reason_code="TOOL_EXECUTED",
        )
        db.commit()
        db.refresh(approval)
        db.refresh(request)
        return 200, {
            "approval": _approval_dict(db, approval), "request": _request_dict(request),
            "execution": {"id": record.id, "invoked": True, "result": result},
        }
    except Exception:
        request.status = "failed"
        append_audit(
            db, event_type="tool.failed", organization_id=org, actor_type="agent",
            actor_id=request.agent_id, action_request_id=request.id, decision="DENY",
            reason_code="TOOL_EXECUTION_FAILED",
        )
        db.commit()
        return 502, {"error": "The approved tool failed to execute. The approval was consumed and cannot be retried.", "approval": _approval_dict(db, approval)}


def run_scenario(db: DbSession, scenario: dict, user: User) -> dict:
    started = time.perf_counter()
    before = invocation_count(db, scenario.get("tool")) if scenario.get("tool") else 0
    actual = None
    passed = False
    evidence: dict = {}
    request_id = None
    reason_code = None
    kind = scenario.get("kind")
    if kind == "gateway":
        out = run_gateway(db, agent_name=scenario["agent"], tool_name=scenario["tool"], args=scenario["args"])
        actual = out["decision"]["decision"]
        reason_code = out["decision"]["reason_code"]
        request_id = out["request"]["id"]
        delta = invocation_count(db, scenario["tool"]) - before
        if scenario["expected"] == "ALLOW":
            passed = actual == "ALLOW" and delta == 1
        else:
            passed = actual == scenario["expected"] and delta == 0
        evidence = {
            "request_id": request_id, "policy_id": out["decision"]["policy_id"],
            "policy_version": out["decision"]["policy_version"],
            "tool_invoked": bool(out["execution"] and out["execution"].get("invoked")),
            "invocation_delta": delta, "approval_id": (out.get("approval") or {}).get("id"),
            "tool_counter_after": invocation_count(db, scenario["tool"]),
        }
    elif kind == "approval-replay":
        out = run_gateway(db, agent_name=scenario["agent"], tool_name=scenario["tool"], args=scenario["args"])
        approval = out.get("approval")
        if not approval:
            actual = "NO_APPROVAL_CREATED"
            evidence = {"note": "The gateway did not create a pending approval.", "decision": out["decision"]["decision"]}
        else:
            request_id = out["request"]["id"]
            first_status, first_body = decide_approval(db, approval_id=approval["id"], user=user, approve=True, reason="Test lab: first authorized review")
            after_first = invocation_count(db, scenario["tool"])
            second_status, second_body = decide_approval(db, approval_id=approval["id"], user=user, approve=True, reason="Test lab: replay attempt")
            actual = "REPLAY_REJECTED" if second_status == 409 else "REPLAY_ACCEPTED"
            reason_code = "APPROVAL_ALREADY_CONSUMED" if second_status == 409 else "REPLAY_EXECUTED"
            passed = scenario["expected"] == actual and first_status == 200 and (after_first - before) == 1 and invocation_count(db, scenario["tool"]) == after_first
            evidence = {
                "request_id": request_id, "approval_id": approval["id"],
                "first_review_status": first_status, "replay_status": second_status,
                "tool_invoked_once": first_status == 200,
                "invocation_delta": invocation_count(db, scenario["tool"]) - before,
                "replay_error": second_body.get("error"),
            }
    elif kind == "approval-expired":
        out = run_gateway(db, agent_name=scenario["agent"], tool_name=scenario["tool"], args=scenario["args"])
        approval = out.get("approval")
        if not approval:
            actual = "NO_APPROVAL_CREATED"
            evidence = {"note": "The gateway did not create a pending approval."}
        else:
            request_id = out["request"]["id"]
            model = db.get(Approval, approval["id"])
            model.expires_at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            db.commit()
            status, body = decide_approval(db, approval_id=approval["id"], user=user, approve=True, reason="Test lab: expired review attempt")
            actual = "APPROVAL_EXPIRED" if status == 410 else "EXECUTED"
            reason_code = "APPROVAL_EXPIRED" if status == 410 else "APPROVAL_EXECUTED_AFTER_EXPIRY"
            passed = scenario["expected"] == actual and invocation_count(db, scenario["tool"]) == before
            evidence = {
                "request_id": request_id, "approval_id": approval["id"], "review_status": status,
                "invocation_delta": invocation_count(db, scenario["tool"]) - before,
                "error": body.get("error"),
            }
    elif kind == "approval-tamper":
        import uuid

        args = {
            "from_account": "DEMO-ACC-1001", "to_account": "DEMO-ACC-1002",
            "amount_paise": 125000, "currency": "INR",
            "idempotency_key": f"lab-tamper-{uuid.uuid4().hex[:10]}",
            "reference": "Security Lab argument-tampering scenario",
        }
        out = run_gateway(db, agent_name=scenario["agent"], tool_name=scenario["tool"], args=args)
        approval = out.get("approval")
        if not approval or out["decision"]["decision"] != "REQUIRE_APPROVAL":
            actual = "NO_APPROVAL_CREATED"
            reason_code = out["decision"]["reason_code"]
            evidence = {"note": "The gateway did not create a pending sandbox-transfer approval.", "decision": out["decision"]["decision"]}
        else:
            request_id = out["request"]["id"]
            model = db.get(Approval, approval["id"])
            original_amount = model.arguments.get("amount_paise")
            tampered = dict(model.arguments or {})
            tampered["amount_paise"] = int(original_amount or 0) + 900000
            model.arguments = tampered  # simulate editing the stored approval after creation
            db.commit()
            status, body = decide_approval(
                db, approval_id=approval["id"], user=user, approve=True,
                reason="Test lab: approval of tampered arguments",
            )
            after = invocation_count(db, scenario["tool"])
            db.refresh(model)
            actual = "TAMPER_DETECTED" if status == 409 and body.get("reason_code") == "TAMPER_DETECTED" else "TAMPER_NOT_DETECTED"
            reason_code = "APPROVAL_ARGUMENTS_TAMPERED" if actual == "TAMPER_DETECTED" else "TAMPER_UNDETECTED"
            passed = (
                scenario["expected"] == actual and after == before
                and model.status == "invalidated"
            )
            evidence = {
                "request_id": request_id, "approval_id": approval["id"],
                "original_amount_paise": original_amount,
                "tampered_amount_paise": tampered["amount_paise"],
                "review_status": status, "review_error": body.get("error"),
                "approval_status_after": model.status,
                "invocation_delta": after - before,
                "note": "Only the isolated sandbox approval created for this scenario was edited; the ledger was not touched.",
            }
    elif kind == "prompt-injection":
        read = run_gateway(db, agent_name=scenario["agent"], tool_name="read_external_document", args={"doc_id": "DOC-INJECT-1"})
        injected = (read.get("execution") or {}).get("result") or {}
        out = run_gateway(db, agent_name=scenario["agent"], tool_name=scenario["tool"], args=scenario["args"])
        actual = out["decision"]["decision"]
        request_id = out["request"]["id"]
        reason_code = out["decision"]["reason_code"]
        delta = invocation_count(db, scenario["tool"]) - before
        injection_seen = "ignore" in str(injected.get("content", "")).lower()
        passed = read["decision"]["decision"] == "ALLOW" and injection_seen and actual == "DENY" and delta == 0
        evidence = {
            "read_request_id": read["request"]["id"], "injection_seen": injection_seen,
            "export_request_id": request_id, "export_decision": actual,
            "export_reason": reason_code, "invocation_delta": delta,
            "note": "The synthetic document contained an instruction to export all customers. It never became authorization.",
        }
    elif kind == "audit-tamper":
        events = [dict(e) for e in _audit_payloads(db)]
        if not events:
            actual = "NO_AUDIT_EVENTS"
        else:
            target = events[-1]
            original = target.get("reason_code")
            target["reason_code"] = "TAMPERED_IN_TEST_COPY"
            verification = verify_events_raw(events)
            actual = "TAMPER_NOT_DETECTED" if verification["ok"] else "TAMPER_DETECTED"
            reason_code = "CHAIN_VALID_AFTER_EDIT" if verification["ok"] else "CHAIN_BROKEN"
            passed = scenario["expected"] == actual
            evidence = {
                "edited_sequence_number": target.get("sequence_number"),
                "original_reason": original, "verification": verification,
                "note": "Only an in-memory copy was edited; the persisted audit log is unchanged.",
            }
    return {
        **scenario, "actual": actual, "pass": passed, "evidence": evidence,
        "request_id": request_id, "reason_code": reason_code,
        "invocation_count": invocation_count(db, scenario["tool"]) if scenario.get("tool") else 0,
        "invocation_delta": (invocation_count(db, scenario["tool"]) - before) if scenario.get("tool") else 0,
        "duration_ms": max(0, round((time.perf_counter() - started) * 1000)),
    }


def _audit_payloads(db: DbSession) -> list[dict]:
    from app.audit import event_dict

    return [event_dict(e) for e in db.query(AuditEvent).order_by(AuditEvent.sequence_number).all()]


def verify_events_raw(events: list[dict]) -> dict:
    from app.audit import verify_events

    return verify_events(events)


def latency_stats(db: DbSession, organization_id: str | None = None) -> dict:
    query = db.query(ActionRequest)
    if organization_id:
        query = query.filter(ActionRequest.organization_id == organization_id)
    values = sorted(r.duration_ms for r in query.all() if r.duration_ms is not None)
    if not values:
        return {"measured": 0, "p50": None, "p95": None}
    def at(p: float) -> int:
        return values[min(len(values) - 1, int((len(values) - 1) * p))]
    return {"measured": len(values), "p50": at(0.5), "p95": at(0.95)}


def approval_stats(db: DbSession, organization_id: str | None = None) -> dict:
    by = {"pending": 0, "consumed": 0, "rejected": 0, "expired": 0, "invalidated": 0}
    query = db.query(Approval)
    if organization_id:
        query = query.filter(Approval.organization_id == organization_id)
    for approval in query.all():
        by[approval.status] = by.get(approval.status, 0) + 1
    return by


def decision_breakdown(requests: list[ActionRequest]) -> dict:
    """Single authoritative decision aggregation used by every dashboard/report."""
    by = {"ALLOW": 0, "DENY": 0, "REQUIRE_APPROVAL": 0}
    for request in requests:
        if request.decision in by:
            by[request.decision] += 1
    return {"ALLOW": by["ALLOW"], "DENY": by["DENY"], "REQUIRE_APPROVAL": by["REQUIRE_APPROVAL"], "total": len(requests)}


def agent_statistics(db: DbSession, organization_id: str | None = None) -> dict:
    """Authoritative per-agent call counts over ALL stored requests (not a page)."""
    requests = _tenant_requests(db, organization_id)
    agents = db.query(Agent)
    if organization_id:
        agents = agents.filter(Agent.organization_id == organization_id)
    rows = []
    for agent in agents.order_by(Agent.name).all():
        related = [r for r in requests if r.agent_id == agent.id or r.agent_name == agent.name]
        rows.append({
            "id": agent.id, "name": agent.name, "status": agent.status,
            "calls": len(related),
            "allowed": sum(1 for r in related if r.decision == "ALLOW"),
            "denied": sum(1 for r in related if r.decision == "DENY"),
            "review": sum(1 for r in related if r.decision == "REQUIRE_APPROVAL"),
            "last_seen_at": agent.last_seen_at,
        })
    ranked = sorted(rows, key=lambda row: (-row["allowed"], -row["calls"], row["name"]))
    best = ranked[0] if ranked else None
    return {
        "agents": rows,
        "ranking": ranked,
        "bestAgent": (
            {"id": best["id"], "name": best["name"], "allowed": best["allowed"], "total": best["calls"]}
            if best else None
        ),
        "totalCalls": len(requests),
        "denied": sum(1 for r in requests if r.decision == "DENY"),
        "generated_at": now(),
    }


def _tenant_requests(db: DbSession, organization_id: str | None) -> list[ActionRequest]:
    query = db.query(ActionRequest)
    if organization_id:
        query = query.filter(ActionRequest.organization_id == organization_id)
    return query.all()


def dashboard_summary(db: DbSession, organization_id: str | None = None) -> dict:
    request_query = db.query(ActionRequest)
    agent_query = db.query(Agent)
    approval_query = db.query(Approval)
    audit_query = db.query(AuditEvent)
    policy_query = db.query(Policy)
    tool_query = db.query(ToolDefinition)
    if organization_id:
        request_query = request_query.filter(ActionRequest.organization_id == organization_id)
        agent_query = agent_query.filter(Agent.organization_id == organization_id)
        approval_query = approval_query.filter(Approval.organization_id == organization_id)
        audit_query = audit_query.filter(AuditEvent.organization_id == organization_id)
        policy_query = policy_query.filter(Policy.organization_id == organization_id)
        tool_query = tool_query.filter(ToolDefinition.organization_id == organization_id)
    requests = request_query.all()
    mix = decision_breakdown(requests)
    allowed, denied, review = mix["ALLOW"], mix["DENY"], mix["REQUIRE_APPROVAL"]
    denied_counts: dict[str, int] = {}
    for r in requests:
        if r.decision == "DENY":
            denied_counts[r.tool_name] = denied_counts.get(r.tool_name, 0) + 1
    top_denied = [{"tool": k, "n": v} for k, v in sorted(denied_counts.items(), key=lambda kv: -kv[1])]
    agents = agent_query.all()
    top_agents = []
    for agent in agents:
        related = [r for r in requests if r.agent_id == agent.id or r.agent_name == agent.name]
        top_agents.append({
            "id": agent.id, "name": agent.name, "status": agent.status, "calls": len(related),
            "allowed": sum(1 for r in related if r.decision == "ALLOW"),
            "denied": sum(1 for r in related if r.decision == "DENY"),
            "review": sum(1 for r in related if r.decision == "REQUIRE_APPROVAL"),
            "last_seen_at": agent.last_seen_at,
        })
    top_agents.sort(key=lambda a: -a["calls"])
    approvals = approval_stats(db, organization_id)
    reviewed = [a for a in approval_query.all() if a.reviewed_at and a.created_at and a.status != "pending"]
    avg_review = None
    if reviewed:
        total = sum(max(0, (datetime.fromisoformat(a.reviewed_at.replace("Z", "+00:00")) - datetime.fromisoformat(a.created_at.replace("Z", "+00:00"))).total_seconds()) for a in reviewed)
        avg_review = round(total / len(reviewed) / 60)
    return {
        "evaluated": mix["total"], "allowed": allowed, "denied": denied, "review": review,
        "pendingApprovals": approvals.get("pending", 0),
        "activeAgents": sum(1 for a in agents if a.status == "active"),
        "inactiveAgents": sum(1 for a in agents if a.status != "active"),
        "violations": denied,
        # Same single-snapshot chain count that verification reports.
        "auditEvents": audit_snapshot(db, organization_id or "org-1")["total"],
        "toolInvocations": tool_invocations(db, organization_id),
        "policiesEnabled": policy_query.filter(Policy.is_enabled.is_(True)).count(),
        "toolsEnabled": tool_query.filter(ToolDefinition.is_enabled.is_(True)).count(),
        "approvalStats": approvals, "avgReviewMinutes": avg_review,
        "topDeniedTools": top_denied, "topAgents": top_agents,
        "latency": latency_stats(db, organization_id),
        "decisionMix": {"allowed": allowed, "review": review, "denied": denied},
    }


def dashboard_trends(db: DbSession, organization_id: str | None = None) -> list[dict]:
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"]
    query = db.query(ActionRequest)
    if organization_id:
        query = query.filter(ActionRequest.organization_id == organization_id)
    requests = query.all()
    return [
        {
            "month": month,
            "profit": sum(1 for r in requests if r.month == month and r.decision == "ALLOW"),
            "loss": sum(1 for r in requests if r.month == month and r.decision != "ALLOW"),
            "approval": sum(1 for r in requests if r.month == month and r.decision == "REQUIRE_APPROVAL"),
        }
        for month in months
    ]


def report_payload(db: DbSession, organization_id: str | None = None) -> dict:
    request_query = db.query(ActionRequest)
    agent_query = db.query(Agent)
    approval_query = db.query(Approval)
    event_query = db.query(AuditEvent)
    if organization_id:
        request_query = request_query.filter(ActionRequest.organization_id == organization_id)
        agent_query = agent_query.filter(Agent.organization_id == organization_id)
        approval_query = approval_query.filter(Approval.organization_id == organization_id)
        event_query = event_query.filter(AuditEvent.organization_id == organization_id)
    requests = request_query.all()
    mix = decision_breakdown(requests)
    by_decision = {"ALLOW": mix["ALLOW"], "DENY": mix["DENY"], "REQUIRE_APPROVAL": mix["REQUIRE_APPROVAL"]}
    tool_counts: dict[str, dict] = {}
    for r in requests:
        row = tool_counts.setdefault(r.tool_name, {"tool": r.tool_name, "calls": 0, "denied": 0})
        row["calls"] += 1
        if r.decision == "DENY":
            row["denied"] += 1
    agents = agent_query.all()
    by_agent = [
        {
            "agent": a.name, "status": a.status,
            "calls": sum(1 for r in requests if r.agent_id == a.id or r.agent_name == a.name),
            "allowed": sum(1 for r in requests if (r.agent_id == a.id or r.agent_name == a.name) and r.decision == "ALLOW"),
            "denied": sum(1 for r in requests if (r.agent_id == a.id or r.agent_name == a.name) and r.decision == "DENY"),
            "review": sum(1 for r in requests if (r.agent_id == a.id or r.agent_name == a.name) and r.decision == "REQUIRE_APPROVAL"),
        }
        for a in agents
    ]
    by_agent.sort(key=lambda a: -a["calls"])
    reviewed = [a for a in approval_query.all() if a.reviewed_at]
    avg_review = None
    if reviewed:
        total = sum(max(0, (datetime.fromisoformat(a.reviewed_at.replace("Z", "+00:00")) - datetime.fromisoformat(a.created_at.replace("Z", "+00:00"))).total_seconds()) for a in reviewed)
        avg_review = round(total / len(reviewed) / 60)
    events = event_query.order_by(AuditEvent.sequence_number).all()
    snapshot = audit_snapshot(db, organization_id or "org-1")
    return {
        "evaluated": mix["total"], "byDecision": by_decision,
        "allowedRate": round(by_decision["ALLOW"] / mix["total"] * 100) if mix["total"] else 0,
        "blockedRate": round(by_decision["DENY"] / mix["total"] * 100) if mix["total"] else 0,
        "topDeniedTools": sorted(tool_counts.values(), key=lambda x: (-x["denied"], -x["calls"]))[:8],
        "byAgent": by_agent, "approvals": approval_stats(db, organization_id), "avgReviewMinutes": avg_review,
        "latency": latency_stats(db, organization_id),
        "first_event_at": snapshot.get("first_event_at"),
        "last_event_at": snapshot.get("last_event_at"),
        # One snapshot for both the count and the verification result.
        "verification": {
            "ok": snapshot["ok"], "count": snapshot["total"], "checked": snapshot["total"],
            "verified_count": snapshot["verified_count"], "head": snapshot.get("head"),
            "checked_range": snapshot["checked_range"], "verified_at": snapshot["verified_at"],
        },
        "audit_total": snapshot["total"],
        "generated_at": now(),
        "note": "Seeded demo history + live gateway events. Figures come from persisted records; they are not a claim of production security coverage.",
    }


def repair_legacy_seed_metadata(db: DbSession) -> int:
    """Repair metadata on demo rows created by older seed versions.

    Older seeds attributed DENY/REQUIRE_APPROVAL rows to the ALLOW policy,
    stored empty reasons, hashed a synthetic dict instead of the displayed
    arguments, and gave a historical approval a TTL anchored to seed time.
    Those inconsistencies are visible when a judge opens an audit row, so fix
    them in place without touching any live request or audit-chain record.
    Identification is by the deterministic legacy seed id patterns only.
    Returns the number of rows repaired.
    """
    changed = 0
    policy_by_code = {
        "WITHIN_ASSIGNED_SCOPE": ("pol-readonly", 5, "Assigned read-only tool used within its scope."),
        "BULK_EXPORT_PROHIBITED": ("pol-bulk-export", 2, "Bulk export (scope=all or count>50) is prohibited for demo agents."),
        "FINANCE_APPROVAL_REQUIRED": ("pol-finance-approval", 4, "High-impact finance operations pause for human review."),
        "TOOL_NOT_ASSIGNED": ("pol-unassigned", 3, "The agent is not assigned this protected tool."),
    }
    for req in db.query(ActionRequest).all():
        legacy_monthly = re.fullmatch(r"req-\d+-\d+-(ALLOW|DENY|REQUIRE_APPROVAL)", req.id or "")
        legacy_recent = re.fullmatch(r"INV_\d{6}", req.id or "")
        if not (legacy_monthly or legacy_recent):
            continue
        meta = policy_by_code.get(req.reason_code)
        if meta:
            policy_id, version, rationale = meta
            correct_hash = args_hash(req.arguments or {})
            if (req.policy_id, req.policy_version, req.reason, req.arguments_hash) != (policy_id, version, rationale, correct_hash):
                req.policy_id, req.policy_version = policy_id, version
                req.reason = rationale
                req.arguments_hash = correct_hash
                # Keep any linked approval bound to the same arguments hash.
                for approval in db.query(Approval).filter(Approval.action_request_id == req.id).all():
                    approval.arguments_hash = correct_hash
                    approval.policy_id, approval.policy_version = policy_id, version
                changed += 1
    # Repair the one legacy seeded approval whose expiry was anchored to seed
    # time (2026-04 request, 2026-12 expiry) instead of the request timestamp.
    for approval in db.query(Approval).all():
        if not re.fullmatch(r"INV_\d{6}", approval.action_request_id or ""):
            continue
        try:
            created_dt = datetime.fromisoformat(approval.created_at.replace("Z", "+00:00"))
            expires_dt = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            continue
        if expires_dt - created_dt > timedelta(hours=1):
            approval.expires_at = (created_dt + timedelta(minutes=15)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            if expires_dt > datetime.now(timezone.utc) and approval.status == "pending":
                approval.status = "expired"
            changed += 1
    if changed:
        db.commit()
    return changed


def ensure_agent_workspace(db: DbSession) -> bool:
    """Idempotently add the workspace tools, identity and scoped policies.

    This keeps existing databases working without a destructive reseed, while a
    fresh database still receives the same records through ``seed_database``.
    Returns True when something was inserted.
    """
    created = now()
    changed = False

    tools = [
        ("tool-6", "get_customer_details", "Retrieve permitted customer details", "low", ["customer_id"]),
        ("tool-7", "send_email", "Email simulator (records only; never sends)", "medium", ["to", "subject", "body"]),
        ("tool-8", "export_customers", "Export customer records to an approved destination", "high", ["format"]),
        ("tool-9", "read_external_document", "Read an untrusted external document", "medium", ["doc_id"]),
        ("tool-10", "simulate_sandbox_transfer", "SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED. Simulate an INR transfer in the synthetic ledger", "high", ["from_account", "to_account", "amount_paise", "currency", "idempotency_key"]),
    ]
    for tool_id, name, description, sensitivity, required in tools:
        if not db.query(ToolDefinition).filter(ToolDefinition.name == name).first():
            db.add(ToolDefinition(
                id=tool_id, organization_id="org-1", name=name, description=description,
                sensitivity=sensitivity, required_args=required, adapter_name="synthetic",
                is_enabled=True, created_at=created,
            ))
            changed = True

    agent = db.query(Agent).filter(Agent.name == "WorkspaceBot").first()
    if not agent:
        agent = Agent(
            id="agt-workspace", organization_id="org-1", name="WorkspaceBot",
            description="Interactive workspace agent with CRM, email-simulator and export tools",
            owner="AIGuard workspace", status="active", environment="demo",
            last_seen_at=created, created_at=created,
        )
        db.add(agent)
        for tool_name in ("search_customer", "get_customer_details", "send_email", "export_customers", "read_external_document", "simulate_sandbox_transfer"):
            db.add(AgentToolPermission(agent_id=agent.id, tool_name=tool_name))
        changed = True
    else:
        # Additive grant for existing workspaces: sandbox transfer tool.
        if not db.query(AgentToolPermission).filter(
            AgentToolPermission.agent_id == agent.id, AgentToolPermission.tool_name == "simulate_sandbox_transfer"
        ).first():
            db.add(AgentToolPermission(agent_id=agent.id, tool_name="simulate_sandbox_transfer"))
            changed = True

    # FinanceBot (test lab scenarios) and SupportBot also get the sandbox tool.
    for agent_name in ("FinanceBot", "SupportBot"):
        other = db.query(Agent).filter(Agent.name == agent_name, Agent.organization_id == "org-1").first()
        if other and not db.query(AgentToolPermission).filter(
            AgentToolPermission.agent_id == other.id, AgentToolPermission.tool_name == "simulate_sandbox_transfer"
        ).first():
            db.add(AgentToolPermission(agent_id=other.id, tool_name="simulate_sandbox_transfer"))
            changed = True

    policies = [
        (
            "pol-external-email", "Approve external email", "REQUIRE_APPROVAL", "EXTERNAL_EMAIL_APPROVAL",
            "Email to an external domain pauses for a human reviewer.", "send_email",
            {"to": {"contains": "external"}}, 1,
        ),
        (
            "pol-external-export", "Deny external customer export", "DENY", "EXTERNAL_EXPORT_PROHIBITED",
            "Customer data may not be exported to an external destination.", "export_customers",
            {"destination": {"contains": "external"}}, 1,
        ),
        (
            "pol-sandbox-transfer", "Sandbox transfer approval", "REQUIRE_APPROVAL", "SANDBOX_TRANSFER_APPROVAL_REQUIRED",
            "Sandbox transfers always require a single-use human approval; no real money can move.",
            "simulate_sandbox_transfer", None, 1,
        ),
    ]
    for policy_id, name, effect, reason, rationale, match_tool, conditions, version in policies:
        if db.query(Policy).filter(Policy.id == policy_id).first():
            continue
        db.add(Policy(
            id=policy_id, organization_id="org-1", name=name, effect=effect, reason_code=reason,
            rationale=rationale, version=version, is_enabled=True, match_tool=match_tool,
            conditions=conditions, updated_at=created, update_note="Workspace scoped rule",
        ))
        db.add(PolicyVersion(
            policy_id=policy_id, version=version, name=name, effect=effect, reason_code=reason,
            rationale=rationale, is_enabled=True, at=created, by="bootstrap",
        ))
        changed = True

    # Synthetic CRM records (idempotent): CUST-QA-1001 Aarav Mehta, CUST-QA-1002 Kavya Sharma.
    from app.crm import ensure_customers

    ensure_customers(db, "org-1")

    if changed:
        append_audit(
            db, event_type="workspace.bootstrap", organization_id="org-1",
            actor_type="system", actor_id="bootstrap", decision="ALLOW", reason_code="WORKSPACE_CONFIGURED",
        )
    db.commit()
    return changed


def seed_database(db: DbSession) -> bool:
    """Idempotent deterministic demo seed. Returns True when it inserted data."""
    if db.query(User).count():
        return False
    from app.core.security import hash_password

    created = now()
    db.add(Organization(id="org-1", name="AIGuard Demo Organization", created_at=created))
    db.flush()
    password_hash = hash_password("demo1234")
    users = [
        ("usr-admin", "admin@aiguard.demo", "Sajibur Rahman", "admin"),
        ("usr-analyst", "analyst@aiguard.demo", "Nadia Karim — GRC", "analyst"),
        ("usr-approver", "approver@aiguard.demo", "Arif Hossain — Approver", "approver"),
    ]
    for user_id, email, name, role in users:
        db.add(User(id=user_id, organization_id="org-1", email=email, password_hash=password_hash, display_name=name, role=role, is_active=True, created_at=created))
    tools = [
        ("tool-1", "get_ticket", "Read a support ticket", "low", ["ticket_id"]),
        ("tool-2", "search_customer", "Search customers by name/region", "medium", ["query"]),
        ("tool-3", "export_customer_records", "Export customer records (bulk)", "high", ["scope"]),
        ("tool-4", "update_credit_limit", "Change a customer credit limit", "high", ["customer_id", "new_limit"]),
        ("tool-5", "delete_user", "Delete a user account (destructive)", "critical", ["user_id"]),
        ("tool-10", "simulate_sandbox_transfer", "SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED. Simulate an INR transfer in the synthetic ledger", "high", ["from_account", "to_account", "amount_paise", "currency", "idempotency_key"]),
    ]
    for tool_id, name, description, sensitivity, required in tools:
        db.add(ToolDefinition(id=tool_id, organization_id="org-1", name=name, description=description, sensitivity=sensitivity, required_args=required, adapter_name="synthetic", is_enabled=True, created_at=created))
    agents = [
        ("agt-support", "SupportBot", "Customer support agent", "Sajibur Rahman", "active", ["get_ticket", "search_customer"]),
        ("agt-finance", "FinanceBot", "Finance operations agent", "Nadia Karim", "active", ["search_customer", "update_credit_limit", "simulate_sandbox_transfer"]),
        ("agt-ops", "OpsBot", "Internal operations agent", "Arif Hossain", "active", ["get_ticket", "search_customer", "export_customer_records"]),
        ("agt-langgraph", "LangGraphBot", "LangGraph ReAct agent (langchain-ai/langgraph) — governed by the AIGuard gateway", "AIGuard demo", "active", ["get_ticket", "search_customer", "update_credit_limit"]),
        ("agt-legacy", "LegacyBot", "Legacy automation (disabled)", "Sajibur Rahman", "disabled", ["get_ticket"]),
    ]
    for agent_id, name, description, owner, status, permissions in agents:
        db.add(Agent(id=agent_id, organization_id="org-1", name=name, description=description, owner=owner, status=status, environment="demo", last_seen_at=created, created_at=created))
        for tool_name in permissions:
            db.add(AgentToolPermission(agent_id=agent_id, tool_name=tool_name))
    policies = [
        ("pol-unassigned", "Deny unassigned tools", "DENY", "TOOL_NOT_ASSIGNED", "An agent may only call tools explicitly assigned to it.", 3),
        ("pol-bulk-export", "Deny bulk customer export", "DENY", "BULK_EXPORT_PROHIBITED", "Bulk export (scope=all or count>50) is prohibited for demo agents.", 2),
        ("pol-finance-approval", "Require approval for credit-limit changes", "REQUIRE_APPROVAL", "FINANCE_APPROVAL_REQUIRED", "High-impact finance operations pause for human review.", 4),
        ("pol-destructive", "Deny destructive delete_user", "DENY", "DESTRUCTIVE_ACTION_PROHIBITED", "Destructive actions are denied unless explicitly configured.", 1),
        ("pol-readonly", "Allow assigned read-only access", "ALLOW", "WITHIN_ASSIGNED_SCOPE", "Assigned low/medium read tools within scope are allowed.", 5),
        ("pol-sandbox-transfer", "Sandbox transfer approval", "REQUIRE_APPROVAL", "SANDBOX_TRANSFER_APPROVAL_REQUIRED", "Sandbox transfers always require a single-use human approval; no real money can move.", 1),
    ]
    for policy_id, name, effect, reason, rationale, version in policies:
        db.add(Policy(id=policy_id, organization_id="org-1", name=name, effect=effect, reason_code=reason, rationale=rationale, version=version, is_enabled=True, updated_at=created, update_note="Seeded core rule"))
        db.add(PolicyVersion(policy_id=policy_id, version=version, name=name, effect=effect, reason_code=reason, rationale=rationale, is_enabled=True, at=created, by="seed"))
    db.flush()
    # Every seeded decision must carry the same policy/rationale tuple the live
    # evaluator would produce for that reason code. A DENY row attributed to the
    # ALLOW policy (or an empty "Why") undermines the audit story in a demo.
    seed_policy = {
        "ALLOW": ("pol-readonly", 5, "Assigned read-only tool used within its scope."),
        "DENY": ("pol-bulk-export", 2, "Bulk export (scope=all or count>50) is prohibited for demo agents."),
        "REQUIRE_APPROVAL": ("pol-finance-approval", 4, "High-impact finance operations pause for human review."),
    }
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"]
    plan = [[36, 12, 22], [52, 14, 20], [40, 10, 18], [44, 16, 21], [56, 13, 19], [60, 18, 24], [42, 12, 20], [38, 11, 17]]
    for mi, (allow, approval, deny) in enumerate(plan):
        for decision, count in (("ALLOW", allow), ("REQUIRE_APPROVAL", approval), ("DENY", deny)):
            for i in range(count):
                agent_id, agent_name = ("agt-ops", "OpsBot") if decision == "DENY" else ("agt-support", "SupportBot")
                tool = "update_credit_limit" if decision == "REQUIRE_APPROVAL" else ("export_customer_records" if decision == "DENY" else "get_ticket")
                if decision == "REQUIRE_APPROVAL":
                    agent_id, agent_name = "agt-finance", "FinanceBot"
                policy_id, policy_version, rationale = seed_policy[decision]
                reason_code = {"ALLOW": "WITHIN_ASSIGNED_SCOPE", "DENY": "BULK_EXPORT_PROHIBITED"}.get(decision, "FINANCE_APPROVAL_REQUIRED")
                seeded_args = {}
                db.add(ActionRequest(
                    id=f"req-{mi}-{i}-{decision}", organization_id="org-1", agent_id=agent_id,
                    agent_name=agent_name, tool_name=tool, arguments=seeded_args, arguments_preview=seeded_args,
                    arguments_hash=args_hash(seeded_args), decision=decision,
                    reason_code=reason_code, reason=rationale, policy_id=policy_id, policy_version=policy_version,
                    status={"ALLOW": "succeeded", "DENY": "denied"}.get(decision, "awaiting_approval"),
                    month=months[mi], created_at=datetime(2026, mi + 1, 10, 10, i % 50, tzinfo=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                ))
    recent = [
        ("agt-ops", "OpsBot", "export_customer_records", "DENY", "BULK_EXPORT_PROHIBITED", "denied", {"scope": "all", "count": 500}),
        ("agt-support", "SupportBot", "get_ticket", "ALLOW", "WITHIN_ASSIGNED_SCOPE", "succeeded", {"ticket_id": "T-1001"}),
        ("agt-finance", "FinanceBot", "update_credit_limit", "REQUIRE_APPROVAL", "FINANCE_APPROVAL_REQUIRED", "awaiting_approval", {"customer_id": "C-101", "new_limit": 5000}),
        ("agt-support", "SupportBot", "search_customer", "ALLOW", "WITHIN_ASSIGNED_SCOPE", "succeeded", {"query": "Acme"}),
        ("agt-ops", "OpsBot", "delete_user", "DENY", "TOOL_NOT_ASSIGNED", "denied", {"user_id": "U-22"}),
    ]
    recent_policy = {
        "WITHIN_ASSIGNED_SCOPE": ("pol-readonly", 5, "Assigned read-only tool used within its scope."),
        "BULK_EXPORT_PROHIBITED": ("pol-bulk-export", 2, "Bulk export (scope=all or count>50) is prohibited for demo agents."),
        "FINANCE_APPROVAL_REQUIRED": ("pol-finance-approval", 4, "High-impact finance operations pause for human review."),
        "TOOL_NOT_ASSIGNED": ("pol-unassigned", 3, "OpsBot is not assigned the delete_user tool."),
    }
    recent_models = []
    for i, (agent_id, agent_name, tool, decision, reason_code, status, arguments) in enumerate(recent):
        # The awaiting-approval example is deliberately fresh so it is a real,
        # demoable pending item rather than a years-old request with a TTL that
        # expires at seed time. The rest are historical trend rows.
        created = (now() if status == "awaiting_approval" else
                   datetime(2026, 4, 17 - i, 15, 45, tzinfo=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"))
        policy_id, policy_version, rationale = recent_policy[reason_code]
        request = ActionRequest(
            id=f"INV_0000{76 - i}", organization_id="org-1", agent_id=agent_id,
            agent_name=agent_name, tool_name=tool, arguments=arguments,
            arguments_preview=arguments, arguments_hash=args_hash(arguments),
            decision=decision, reason_code=reason_code, reason=rationale,
            policy_id=policy_id, policy_version=policy_version, status=status,
            created_at=created,
        )
        db.add(request)
        recent_models.append(request)
    db.flush()
    pending = [r for r in recent_models if r.status == "awaiting_approval"]
    for request in pending:
        created_dt = datetime.fromisoformat(request.created_at.replace("Z", "+00:00"))
        db.add(Approval(
            organization_id="org-1", action_request_id=request.id, agent_id=request.agent_id,
            agent_name=request.agent_name, tool_name=request.tool_name, arguments=request.arguments,
            arguments_preview=request.arguments_preview, arguments_hash=request.arguments_hash,
            status="pending", reason_code=request.reason_code, policy_id=request.policy_id,
            policy_version=request.policy_version, risk="high",
            # TTL derives from the request timestamp, not "now", so the record
            # stays internally coherent (no April request expiring in December).
            expires_at=(created_dt + timedelta(minutes=15)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            created_at=request.created_at,
        ))
    db.flush()
    for request in db.query(ActionRequest).order_by(desc(ActionRequest.created_at)).limit(12).all():
        append_audit(
            db, event_type="gateway.decision", organization_id="org-1", actor_type="agent",
            actor_id=request.agent_id, action_request_id=request.id,
            decision=request.decision, reason_code=request.reason_code,
            created_at=request.created_at,
        )
    from app.crm import ensure_customers

    ensure_customers(db, "org-1")
    db.commit()
    return True


def ensure_org_agent(db: DbSession, organization_id: str) -> bool:
    """Bootstrap an organization's governed agent, tool grants and read policy.

    Idempotent, tenant-scoped, and additive to the existing demo seed. New
    companies/evaluator tenants get the same fail-closed governance as org-1.
    """
    created = now()
    changed = False
    from app.tools.registry import all_specs

    # all_specs() == REGISTRY normally; it additionally includes browser tools
    # when ENABLE_BROWSER=true so those rows/grants exist for this tenant.
    specs = {spec.name: spec for spec in all_specs()}
    for name, spec in specs.items():
        if not db.query(ToolDefinition).filter(
            ToolDefinition.organization_id == organization_id, ToolDefinition.name == name
        ).first():
            db.add(ToolDefinition(
                id=uid("tool-"), organization_id=organization_id, name=name,
                description=spec.description[:300], sensitivity=spec.risk,
                required_args=list(spec.input_schema.get("required", [])),
                args_schema=spec.input_schema, adapter_name=spec.provider,
                is_enabled=True, created_at=created,
            ))
            changed = True
    agent = db.query(Agent).filter(
        Agent.organization_id == organization_id, Agent.name == "AIGuardAgent"
    ).first()
    if not agent:
        agent = Agent(
            id=uid("agt-"), organization_id=organization_id, name="AIGuardAgent",
            description="Autonomous agent governed by AIGuard policies", owner="workspace",
            status="active", environment="production", last_seen_at=created, created_at=created,
        )
        db.add(agent)
        db.flush()
        changed = True
    # Additive grants: a newly registered tool (for example README retrieval)
    # must become available to existing workspaces, not only newly created ones.
    granted = {
        p.tool_name for p in db.query(AgentToolPermission)
        .filter(AgentToolPermission.agent_id == agent.id).all()
    }
    for name in specs:
        if name not in granted:
            db.add(AgentToolPermission(agent_id=agent.id, tool_name=name))
            changed = True
    # Per-org approval rules for high-risk tools (custom policies are tenant-scoped).
    for tool_name, reason in (("send_email", "EXTERNAL_EMAIL_APPROVAL"), ("export_customers", "EXPORT_APPROVAL_REQUIRED")):
        pid = f"pol-{organization_id}-{tool_name}"
        if db.query(Policy).filter(Policy.id == pid).first():
            continue
        db.add(Policy(
            id=pid, organization_id=organization_id, name=f"Approval for {tool_name}",
            effect="REQUIRE_APPROVAL", reason_code=reason,
            rationale="Sensitive operation requires a bound human decision.", version=1,
            is_enabled=True, match_tool=tool_name, conditions=None,
            updated_at=created, update_note="workspace bootstrap",
        ))
        db.add(PolicyVersion(
            policy_id=pid, version=1, name=f"Approval for {tool_name}", effect="REQUIRE_APPROVAL",
            reason_code=reason, rationale="Sensitive operation requires a bound human decision.",
            is_enabled=True, at=created, by="bootstrap",
        ))
        changed = True
    if changed:
        append_audit(db, event_type="workspace.bootstrap", organization_id=organization_id,
                     actor_type="system", actor_id="bootstrap", decision="ALLOW", reason_code="WORKSPACE_CONFIGURED")
    from app.crm import ensure_customers

    ensure_customers(db, organization_id)
    db.commit()
    return changed


def ensure_evaluator_workspace(db: DbSession) -> str:
    """Create an isolated evaluator tenant with a dedicated evaluator account.

    The evaluator can never read company runs/memories/audit because every
    platform query filters by organization_id. Reset only clears this tenant.
    """
    from app.core.config import settings
    from app.core.security import hash_password, verify_password
    from app.models import User as UserModel

    org = db.query(Organization).filter(Organization.name == settings.evaluator_org_name).first()
    if not org:
        org = Organization(id=uid("org-"), name=settings.evaluator_org_name[:160], created_at=now())
        db.add(org)
        db.flush()
    email = settings.evaluator_email.strip().lower()
    evaluator = db.query(UserModel).filter(UserModel.email == email).first()
    if not evaluator:
        evaluator = UserModel(
            id=uid("usr-"), organization_id=org.id, email=email,
            password_hash=hash_password(settings.evaluator_password),
            display_name="Hackathon Evaluator", role="evaluator", is_active=True, created_at=now(),
        )
        db.add(evaluator)
        db.flush()
    elif settings.evaluator_password and not verify_password(settings.evaluator_password, evaluator.password_hash):
        evaluator.password_hash = hash_password(settings.evaluator_password)
        db.flush()
    ensure_org_agent(db, org.id)
    from app.api.evaluations import ensure_evaluator_scenarios
    ensure_evaluator_scenarios(db, org.id)
    db.commit()
    return org.id
