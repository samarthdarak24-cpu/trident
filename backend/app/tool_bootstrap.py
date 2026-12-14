"""Register tenant tools in both the database (governance) and memory (planner)."""
from __future__ import annotations

from sqlalchemy.orm import Session as DbSession

from app.core.utils import now
from app.models import Agent, AgentToolPermission, Policy, PolicyVersion, ToolDefinition, uid
from app.models_platform import MCPApprovedTool, OAuthToken
from app.tools import dynamic


def ensure_tool_definition(db: DbSession, organization_id: str, spec) -> None:
    row = db.query(ToolDefinition).filter(
        ToolDefinition.organization_id == organization_id, ToolDefinition.name == spec.name
    ).first()
    if not row:
        row = ToolDefinition(
            id=uid("tool-"), organization_id=organization_id, name=spec.name, created_at=now(),
        )
        db.add(row)
    row.description = spec.description[:300]
    row.sensitivity = spec.risk
    row.required_args = list(spec.input_schema.get("required", []))
    row.args_schema = spec.input_schema
    row.adapter_name = spec.provider
    row.is_enabled = True
    db.flush()


def ensure_agent_permission(db: DbSession, organization_id: str, tool_name: str) -> None:
    agent = db.query(Agent).filter(
        Agent.organization_id == organization_id, Agent.name == "AIGuardAgent"
    ).first()
    if not agent:
        return
    if not db.query(AgentToolPermission).filter(
        AgentToolPermission.agent_id == agent.id, AgentToolPermission.tool_name == tool_name
    ).first():
        db.add(AgentToolPermission(id=uid("perm-"), agent_id=agent.id, tool_name=tool_name))
        db.flush()


def ensure_approval_policy(db: DbSession, organization_id: str, tool_name: str, reason_code: str) -> None:
    policy_id = f"pol-{organization_id}-{tool_name}"
    if db.query(Policy).filter(Policy.id == policy_id).first():
        return
    created = now()
    db.add(Policy(
        id=policy_id, organization_id=organization_id, name=f"Approval for {tool_name}",
        effect="REQUIRE_APPROVAL", reason_code=reason_code,
        rationale="Sensitive external operation requires a bound human decision.", version=1,
        is_enabled=True, match_tool=tool_name, conditions=None,
        updated_at=created, update_note="integration bootstrap",
    ))
    db.add(PolicyVersion(
        policy_id=policy_id, version=1, name=f"Approval for {tool_name}", effect="REQUIRE_APPROVAL",
        reason_code=reason_code, rationale="Sensitive external operation requires a bound human decision.",
        is_enabled=True, at=created, by="bootstrap",
    ))


def register_spec(db: DbSession, organization_id: str, spec, *, approval_reason: str | None = None) -> None:
    """Persist the governed tool definition and register the tenant-scoped handler."""
    dynamic_register(organization_id, spec)
    ensure_tool_definition(db, organization_id, spec)
    ensure_agent_permission(db, organization_id, spec.name)
    if approval_reason:
        ensure_approval_policy(db, organization_id, spec.name, approval_reason)
    db.commit()


def dynamic_register(organization_id: str, spec) -> None:
    from app.tools import dynamic
    dynamic.register(organization_id, spec)


def load_gmail_tools(db: DbSession, organization_id: str) -> int:
    from app.google_gmail import gmail_tool_specs
    from app.models_platform import OAuthToken
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == organization_id,
        OAuthToken.provider == "google_workspace",
        OAuthToken.status.in_(("connected", "configured")),
        OAuthToken.access_token_enc.isnot(None),
    ).first()
    if not row:
        return 0
    count = 0
    for spec in gmail_tool_specs(organization_id):
        reason = "EXTERNAL_EMAIL_APPROVAL" if spec.name == "gmail_send_message" else None
        register_spec(db, organization_id, spec, approval_reason=reason)
        count += 1
    return count


def load_mcp_tools(db: DbSession, organization_id: str) -> int:
    from app.mcp_execution import mcp_tool_spec
    from app.models_platform import MCPApprovedTool
    rows = db.query(MCPApprovedTool).filter(
        MCPApprovedTool.organization_id == organization_id,
        MCPApprovedTool.approved.is_(True), MCPApprovedTool.enabled.is_(True),
    ).all()
    for row in rows:
        spec = mcp_tool_spec(row)
        register_spec(db, organization_id, spec, approval_reason="MCP_WRITE_APPROVAL" if row.risk in ("high", "critical") else None)
    return len(rows)


def disable_dynamic_tools(db: DbSession, organization_id: str, tool_names: list[str]) -> None:
    for name in tool_names:
        dynamic.unregister(organization_id, name)
        row = db.query(ToolDefinition).filter(
            ToolDefinition.organization_id == organization_id, ToolDefinition.name == name
        ).first()
        if row:
            row.is_enabled = False
    db.commit()


def load_all(db: DbSession) -> dict:
    from app.core.config import settings
    from app.models import Organization
    orgs = {r[0] for r in db.query(OAuthToken.organization_id).all()}
    orgs.update(r[0] for r in db.query(MCPApprovedTool.organization_id).all())
    if settings.enable_browser:
        orgs.update(r[0] for r in db.query(Organization.id).all())
    result = {}
    for org in orgs:
        entry = {"gmail": load_gmail_tools(db, org), "mcp": load_mcp_tools(db, org)}
        if settings.enable_browser:
            from app.tools.browser import browser_tool_specs
            count = 0
            for spec in browser_tool_specs():
                register_spec(
                    db, org, spec,
                    approval_reason="BROWSER_FORM_SUBMISSION_APPROVAL" if spec.name == "browser_fill_form" else None,
                )
                count += 1
            entry["browser"] = count
        result[org] = entry
    return result
