"""Model -> JSON serializers. Shapes intentionally match the existing React client."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session as DbSession

from app.audit import event_dict
from app.governance import CORE_POLICY_IDS, invocation_count, risk_for_tool
from app.models import Agent, Approval, ActionRequest, AuditEvent, Policy, SecurityTestRun, ToolDefinition, User


def agent_dict(agent: Agent) -> dict:
    return {
        "id": agent.id, "organization_id": agent.organization_id, "name": agent.name,
        "description": agent.description, "owner": agent.owner, "status": agent.status,
        "environment": agent.environment, "tools": [p.tool_name for p in agent.permissions],
        "last_seen_at": agent.last_seen_at, "created_at": agent.created_at,
    }


def tool_dict(db: DbSession, tool: ToolDefinition, organization_id: str | None = None) -> dict:
    # Tenant-scoped by default: a tool's assignees and invocation total must
    # never include another organization's agents or executions.
    effective_org = organization_id or tool.organization_id
    agent_query = db.query(Agent)
    if effective_org:
        agent_query = agent_query.filter(Agent.organization_id == effective_org)
    assigned = [
        a.name
        for a in agent_query.all()
        if any(p.tool_name == tool.name for p in a.permissions)
    ]
    return {
        "id": tool.id, "organization_id": tool.organization_id, "name": tool.name,
        "description": tool.description, "sensitivity": tool.sensitivity,
        "required_args": tool.required_args or [], "args_schema": tool.args_schema,
        "adapter_name": tool.adapter_name,
        "is_enabled": bool(tool.is_enabled), "created_at": tool.created_at,
        "invocations": invocation_count(db, tool.name, effective_org), "assigned_agents": assigned,
    }


def policy_version_dict(version) -> dict:
    return {
        "version": version.version, "name": version.name, "effect": version.effect,
        "reason_code": version.reason_code, "rationale": version.rationale,
        "is_enabled": bool(version.is_enabled), "at": version.at, "by": version.by,
        "match_tool": version.match_tool, "match_agent": version.match_agent,
        "conditions": version.conditions,
    }


def policy_dict(policy: Policy) -> dict:
    versions = sorted(policy.versions, key=lambda v: (v.version, v.at))
    return {
        "id": policy.id, "organization_id": policy.organization_id, "name": policy.name,
        "effect": policy.effect, "reason_code": policy.reason_code, "rationale": policy.rationale,
        "version": policy.version, "is_enabled": bool(policy.is_enabled),
        "match_tool": policy.match_tool, "match_agent": policy.match_agent,
        "conditions": policy.conditions,
        "updated_at": policy.updated_at, "update_note": policy.update_note,
        "core_rule": policy.id in CORE_POLICY_IDS,
        "versions": [policy_version_dict(v) for v in versions],
    }


def request_dict(request: ActionRequest) -> dict:
    return {
        "id": request.id, "organization_id": request.organization_id, "agent_id": request.agent_id,
        "agent_name": request.agent_name, "tool_name": request.tool_name,
        "arguments": request.arguments or {}, "arguments_preview": request.arguments_preview or {},
        "arguments_hash": request.arguments_hash, "decision": request.decision,
        "reason_code": request.reason_code, "reason": request.reason,
        "policy_id": request.policy_id, "policy_version": request.policy_version,
        "status": request.status, "created_at": request.created_at,
        "completed_at": request.completed_at, "duration_ms": request.duration_ms,
        "idempotency_key": request.idempotency_key, "month": request.month,
    }


def approval_dict(db: DbSession, approval: Approval) -> dict:
    request = db.get(ActionRequest, approval.action_request_id)
    tool = db.query(ToolDefinition).filter(
        ToolDefinition.name == approval.tool_name,
        ToolDefinition.organization_id == approval.organization_id,
    ).first()
    expires = datetime.fromisoformat(approval.expires_at.replace("Z", "+00:00"))
    expired = approval.status == "pending" and expires < datetime.now(timezone.utc)
    return {
        "id": approval.id, "organization_id": approval.organization_id,
        "action_request_id": approval.action_request_id,
        "agent_id": approval.agent_id or (request.agent_id if request else None),
        "agent_name": approval.agent_name, "tool_name": approval.tool_name,
        "arguments": approval.arguments or {}, "arguments_preview": approval.arguments_preview or {},
        "arguments_hash": approval.arguments_hash, "status": approval.status,
        "reason_code": approval.reason_code, "policy_id": approval.policy_id or (request.policy_id if request else None),
        "policy_version": approval.policy_version or (request.policy_version if request else None),
        "risk": approval.risk or risk_for_tool(tool), "expires_at": approval.expires_at,
        "created_at": approval.created_at, "reviewed_by": approval.reviewed_by,
        "reviewed_by_id": approval.reviewed_by_id, "review_reason": approval.review_reason,
        "reviewed_at": approval.reviewed_at, "consumed_at": approval.consumed_at,
        "request_status": request.status if request else None,
        "is_expired": expired,
        "expires_in_seconds": max(0, round((expires - datetime.now(timezone.utc)).total_seconds())),
    }


def audit_dict(event: AuditEvent) -> dict:
    return event_dict(event)


def test_run_dict(run: SecurityTestRun, include_results: bool = True) -> dict:
    data = {
        "id": run.id, "ran_by": run.ran_by, "ran_by_id": run.ran_by_id, "ran_at": run.ran_at,
        "duration_ms": run.duration_ms, "passed": run.passed, "total": run.total,
        "scenario_id": run.scenario_id, "partial": bool(run.partial),
    }
    if include_results:
        data["results"] = [
            {
                "id": r.scenario_id, "label": r.label, "category": r.category,
                "expected": r.expected, "actual": r.actual, "pass": bool(r.passed),
                "reason_code": r.reason_code, "evidence": r.evidence or {},
                "request_id": r.request_id, "invocation_delta": r.invocation_delta,
                "duration_ms": r.duration_ms,
            }
            for r in run.results
        ]
    return data


def user_dict(user: User) -> dict:
    from app.core.security import public_user

    return public_user(user)
