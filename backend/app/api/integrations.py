"""Integration catalogue and credential-status endpoint.

Everything returned here is derived from the running process or the database:
installed SDKs, environment presence (booleans only), real tool registrations and
live counters. No secret value is ever returned.
"""
from __future__ import annotations

import shutil
from importlib.metadata import PackageNotFoundError, version

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.ai_agents.langgraph_adapter import langgraph_adapter
from app.ai_agents.mcp_adapter import mcp_adapter
from app.ai_agents.openai_adapter import openai_adapter
from app.audit import audit_snapshot, verify_anchors, verify_chain
from app.capabilities import capabilities
from app.core.config import settings
from app.core.security import get_current_user
from app.database import get_db
from app.governance import agt_adapter, SCENARIOS
from app.models import Agent, IntegrationConfiguration, Policy, SimulatedEmail, ToolDefinition, User
from app.serializers import tool_dict
from app.services import tool_invocations

router = APIRouter(prefix="/integrations", tags=["integrations"])

_SECRET_HINTS = ("key", "secret", "token", "password", "credential", "authorization")


def _package(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _redact(value):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if any(hint in str(key).lower() for hint in _SECRET_HINTS):
                out[key] = "***redacted***" if item else None
            else:
                out[key] = _redact(item)
        return out
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


@router.get("")
def list_integrations(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    langgraph = langgraph_adapter.status()
    openai = openai_adapter.status()
    mcp = mcp_adapter.status()
    agt = agt_adapter.status()
    opa_path = shutil.which("opa")

    org = user.organization_id
    tools = db.query(ToolDefinition).filter(ToolDefinition.organization_id == org).order_by(ToolDefinition.name).all()
    agents = db.query(Agent).filter(Agent.organization_id == org).order_by(Agent.name).all()
    policies = db.query(Policy).filter(Policy.organization_id == org).all()
    emails = db.query(SimulatedEmail).filter(SimulatedEmail.organization_id == org).count()
    audit = verify_chain(db, user.organization_id)
    snapshot = audit_snapshot(db, user.organization_id)
    anchors = verify_anchors(db, user.organization_id)
    registered = {
        integration.kind: integration
        for integration in db.query(IntegrationConfiguration)
        .filter(IntegrationConfiguration.organization_id == user.organization_id)
        .all()
    }

    def configured(kind: str) -> dict:
        record = registered.get(kind)
        if not record:
            return {"configured": False, "enabled": False, "name": None, "config": {}}
        return {
            "configured": True, "enabled": bool(record.enabled), "name": record.name,
            "config": _redact(record.config or {}),
        }

    return {
        "checked_at": audit.get("verified_at"),
        "organization_id": user.organization_id,
        "principals": {
            "authenticated_user": {"email": user.email, "role": user.role},
            "note": "Every integration below sits behind cookie-authenticated, role-checked routes.",
        },
        "frameworks": [
            {
                "id": "langgraph",
                "name": "LangGraph ReAct agent",
                "category": "Agent orchestration",
                "repo": "langchain-ai/langgraph",
                "license": "MIT",
                "installed": bool(langgraph.get("available")),
                "version": langgraph.get("version") or _package("langgraph"),
                "status": "ready" if langgraph.get("available") else "unavailable",
                "mode": langgraph.get("model") or "deterministic",
                "live_model_ready": bool(langgraph.get("live_model_ready")),
                "detail": langgraph.get("error") or langgraph.get("note"),
                "operations": ["agent → tools → agent loop", "every tool call → AIGuard gateway", "persisted workspace threads"],
            },
            {
                "id": "openai-agents",
                "name": "OpenAI Agents SDK (optional proposer)",
                "category": "Agent orchestration",
                "license": "MIT",
                "installed": bool(openai.get("sdk_installed")),
                "version": _package("openai-agents"),
                "status": "ready" if openai.get("available") else "optional",
                "credentials": {"OPENAI_API_KEY": bool(openai.get("api_key_present"))},
                "detail": openai.get("error") or openai.get("note"),
                "operations": ["model proposes one structured call", "gateway still decides and executes"],
            },
            {
                "id": "mcp",
                "name": "MCP Python SDK (discovery)",
                "category": "Tool interoperability",
                "repo": "modelcontextprotocol/python-sdk",
                "license": "MIT",
                "installed": bool(mcp.get("sdk_installed")),
                "version": _package("mcp"),
                "status": "ready" if mcp.get("available") else "optional",
                "credentials": {"MCP_SERVER_COMMAND": bool(mcp.get("server_configured"))},
                "detail": mcp.get("error") or mcp.get("note"),
                "operations": ["list remote tools", "no direct invocation route", "register → authorize → gateway"],
            },
        ],
        "policy_engines": [
            {
                "id": "native",
                "name": "AIGuard native deterministic evaluator",
                "authoritative": True,
                "status": "enforcing",
                "policies": {
                    "total": len(policies),
                    "enabled": sum(1 for policy in policies if policy.is_enabled),
                    "explicit_deny": sum(1 for policy in policies if policy.is_enabled and policy.effect == "DENY"),
                    "require_approval": sum(1 for policy in policies if policy.is_enabled and policy.effect == "REQUIRE_APPROVAL"),
                },
                "detail": "Server-side, fail-closed precedence. Custom rules can only add restrictions, never grant access.",
            },
            {
                "id": "opa",
                "name": "Open Policy Agent / Rego",
                "authoritative": False,
                "installed": bool(opa_path),
                "version": _package("opa") if not opa_path else "binary on PATH",
                "status": "optional-adapter" if opa_path else "not-installed",
                "detail": (
                    "OPA binary found; the native evaluator remains authoritative until an adapter is explicitly enabled."
                    if opa_path else
                    "OPA is not installed in this environment. AIGuard documents the Rego mapping but enforces policy with the native evaluator; no OPA decision is claimed."
                ),
            },
            {
                "id": "agt",
                "name": "Microsoft Agent Governance Toolkit adapter",
                "authoritative": False,
                "installed": bool(agt.get("available")),
                "status": "guard-active" if agt.get("available") else "optional",
                "detail": agt.get("note") or agt.get("error"),
            },
        ],
        "protected_tools": [
            {
                **{k: tool[k] for k in ("id", "name", "description", "sensitivity", "adapter_name", "is_enabled", "invocations", "assigned_agents")},
                "operations": tool.get("required_args") or [],
            }
            for tool in (tool_dict(db, row, org) for row in tools)
        ],
        "adapters": [
            {
                "id": "crm-synthetic",
                "name": "Synthetic CRM (database-backed)",
                "category": "Protected data source",
                "status": "ready",
                "mode": "synthetic",
                "detail": "Database-backed synthetic CRM: CUST-QA-1001 Aarav Mehta and CUST-QA-1002 Kavya Sharma. No production data is present.",
                "operations": ["search_customer", "get_customer_details", "get_ticket"],
            },
            {
                "id": "sandbox-transfer",
                "name": "Sandbox transfer ledger",
                "category": "Protected side effect",
                "status": "ready",
                "mode": "simulated",
                "detail": "SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED. Integer paise INR ledger; always requires single-use approval; idempotency keys prevent double posting.",
                "operations": ["simulate_sandbox_transfer"],
            },
            {
                "id": "email-simulator",
                "name": "Email simulator",
                "category": "Protected side effect",
                "status": "ready",
                "mode": "simulated",
                "counter": emails,
                "detail": "Messages are persisted to a reviewable outbox; no SMTP connection exists.",
                "operations": ["send_email"],
            },
            {
                "id": "export-simulator",
                "name": "Customer export simulator",
                "category": "Protected side effect",
                "status": "ready",
                "mode": "synthetic",
                "detail": "Records the requested export shape. Denied exports never reach the adapter.",
                "operations": ["export_customers", "export_customer_records"],
            },
            {
                "id": "untrusted-document",
                "name": "Untrusted document reader",
                "category": "Untrusted input",
                "status": "ready",
                "mode": "synthetic",
                "detail": "Returns a document containing a prompt-injection payload for the Security Lab. Content is always treated as data.",
                "operations": ["read_external_document"],
            },
        ],
        "live_events": {
            "transport": "SSE",
            "endpoint": "/api/v1/events/stream",
            "mode": "database-tail",
            "status": "ready",
            "detail": "Streams newly persisted audit records. Reconnect uses Last-Event-ID; no synthetic events.",
        },
        "audit": {
            "status": "valid" if audit.get("ok") and anchors.get("ok") else "invalid",
            "checked": snapshot["total"],
            "verified_count": snapshot["verified_count"],
            "head": snapshot.get("head"),
            "anchors": anchors.get("checked"),
            "detail": "Single-snapshot SHA-256 hash chain verification with signed in-database checkpoints. Write access to the database is still a documented trust limit.",
        },
        "database": {
            "engine": "postgresql" if settings.is_postgres else "sqlite",
            "status": "ready",
            "agents": len(agents),
            "tools": len(tools),
            "policies": len(policies),
        },
        "security_lab": {
            "scenarios": len(SCENARIOS),
            "categories": sorted({scenario["category"] for scenario in SCENARIOS}),
        },
        "invocations": tool_invocations(db, org),
        "capabilities": capabilities(),
        "external_integrations": {
            "count": len(registered),
            "items": [
                {
                    "id": record.id, "name": record.name, "kind": record.kind,
                    "enabled": bool(record.enabled), "config": _redact(record.config or {}),
                }
                for record in registered.values()
            ],
            "note": "External side effects stay disabled until an integration is deliberately configured and scoped.",
        },
        "secrets_policy": "Only presence booleans are returned. Secret values never leave the server.",
    }
