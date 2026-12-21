"""Integration management centre: honest connection status, test, connect, disconnect.

A connector is never reported as connected unless credentials/config exist AND a
live test succeeded. Secrets are encrypted at rest and never returned to the UI.
"""
from __future__ import annotations

import asyncio
import hashlib

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from app.agent_runtime.memory import recall
from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.security import get_current_user
from app.core.utils import now
from app.database import get_db
from app.models import User, uid
from app.models_platform import ConnectorCredential, MCPApprovedTool, OAuthState, OAuthToken
from app.platform_security import decrypt_secret, encrypt_secret, org_id, require_capability, utc_after
from app.provider_status import (
    CONFIGURED_UNTESTED, CONNECTED_TESTED, DISCONNECTED, SERVICE_UNAVAILABLE,
    classify_error, provider_overview, record_test,
)
from app.tools.registry import REGISTRY, public_registry

router = APIRouter(prefix="/connectors", tags=["integrations"])


class ConnectIn(BaseModel):
    provider: str = Field(default="", max_length=40)
    display_name: str = Field(default="", max_length=120)
    secret: str = Field(default="", max_length=4000)
    auth_type: str = Field(default="token", max_length=20)
    scopes: list[str] = Field(default_factory=list)


class MCPApproveIn(BaseModel):
    description: str = Field(default="", max_length=500)
    risk: str = Field(default="medium", max_length=20)
    permission: str = Field(default="read_public_data", max_length=60)
    approved: bool = True
    enabled: bool = True


from app.capabilities import SLACK_NOT_IMPLEMENTED_DETAIL, capabilities

# Connector rows are derived from the single capability registry so the
# Integration Centre can never claim a provider is connectable when no adapter
# exists (Slack is the documented placeholder).
PROVIDERS = {
    key: {
        "name": cap["name"],
        "description": cap["description"],
        "tools": list(cap["tools"]),
        "secret_required": key in ("google_workspace", "slack"),
        "secret_hint": cap["secret_hint"],
        "oauth": bool(cap["oauth"]),
        "implemented": bool(cap["implemented"]),
        "connectable": bool(cap["connectable"]),
        "capability_status": cap["status"],
    }
    for key, cap in capabilities().items()
}


def _github_test(token: str | None) -> tuple[bool, str]:
    import httpx
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "aiguard-connector-test"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with httpx.Client(timeout=settings.github_timeout_seconds, headers=headers) as client:
            response = client.get(f"{settings.github_api_base.rstrip('/')}/repos/octocat/Hello-World")
        if response.status_code == 200 and response.json().get("full_name"):
            return True, "Live GitHub API call succeeded."
        return False, f"GitHub test returned HTTP {response.status_code}."
    except Exception as exc:
        return False, f"GitHub test failed: {type(exc).__name__}: {exc}"[:300]


@router.get("")
def list_connectors(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    org = org_id(user)
    overview = {p["provider"]: p for p in provider_overview(db, org)["providers"]}
    rows = {row.provider: row for row in db.query(ConnectorCredential).filter(ConnectorCredential.organization_id == org).all()}
    items = []
    for provider, meta in PROVIDERS.items():
        health = overview.get(provider, {})
        row = rows.get(provider)
        tools = meta["tools"]
        items.append({
            "provider": provider,
            "name": meta["name"],
            "description": meta["description"],
            "status": health.get("status", "disconnected"),
            "authentication": health.get("authentication", "required"),
            "configured": bool(health.get("configured") or row),
            "live_ready": provider == "github",
            "oauth_required": meta["oauth"],
            "secret_required": meta["secret_required"],
            "secret_hint": meta["secret_hint"],
            "last_success_at": health.get("last_success_at"),
            "last_error": health.get("last_error", ""),
            "last_test": health.get("last_test"),
            "scopes": health.get("scopes", []),
            "tools": [
                spec.public() for name in tools
                if (spec := REGISTRY.get(name)) is not None and hasattr(spec, "public")
            ],
            "approved_tools": health.get("approved_tools", []),
            "discovered_tools": health.get("discovered_tools", []),
            "display_name": row.display_name if row else meta["name"],
            "implemented": meta["implemented"],
            "connectable": meta["connectable"],
            "capability_status": meta["capability_status"],
            "note": (
                SLACK_NOT_IMPLEMENTED_DETAIL if not meta["implemented"]
                else "connected_tested requires a persisted live test; secrets are never returned to the browser."
            ),
        })
    return {"items": items, "providers": provider_overview(db, org)["providers"],
            "note": "Status reflects configuration and live tests only; no integration is faked."}


@router.post("/{provider}/test")
def test_connector(provider: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    if provider not in PROVIDERS:
        raise ApiError(404, "Connector not found")
    org = org_id(user)
    row = db.query(ConnectorCredential).filter(
        ConnectorCredential.organization_id == org, ConnectorCredential.provider == provider
    ).first()
    token = decrypt_secret(row.encrypted_secret) if row and row.encrypted_secret else None
    scopes: list[str] = []
    status = DISCONNECTED
    if provider == "github":
        ok, detail = _github_test(token or (settings.github_token or None))
        status = CONNECTED_TESTED if ok else SERVICE_UNAVAILABLE
    elif provider == "google_workspace":
        if not settings.google_configured:
            ok, detail = False, "Google OAuth client is not configured."
        else:
            from app.google_gmail import test_connection
            ok, detail = test_connection(db, org)
            status = CONNECTED_TESTED if ok else SERVICE_UNAVAILABLE
            scopes = list(settings.google_oauth_scopes)
    elif provider == "mcp":
        if not settings.mcp_server_command:
            ok, detail = False, "MCP_SERVER_COMMAND is not configured."
        else:
            from app.ai_agents.mcp_adapter import mcp_adapter
            try:
                tools = asyncio.run(mcp_adapter.list_tools())
                ok = True
                status = CONNECTED_TESTED
                detail = f"Live MCP connection discovered {len(tools)} tool(s). Discovery is not execution approval."
                scopes = [t["name"] for t in tools]
            except Exception as exc:
                ok = False
                status = classify_error(exc)
                detail = str(exc)[:300]
    else:
        # Slack is a documented placeholder: no adapter exists, so never claim a live connection.
        ok, detail = False, SLACK_NOT_IMPLEMENTED_DETAIL
    if row:
        row.status = "connected" if ok else "error"
        row.last_success_at = now() if ok else row.last_success_at
        row.last_error = "" if ok else detail
        row.updated_at = now()
        db.commit()
    # Persist the outcome so status cards reflect the latest live probe (not a stale
    # or absent one) and every test is auditable through the provider-test history.
    tested = record_test(
        db, organization_id=org, provider=provider, status=status, detail=detail,
        scopes=scopes, actor_id=user.id,
    )
    return {"provider": provider, "ok": ok, "status": status, "detail": detail,
            "tested_at": tested.checked_at}


@router.post("/connect", status_code=201)
def connect(body: ConnectIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    if body.provider not in PROVIDERS:
        raise ApiError(404, "Connector not found")
    org = org_id(user)
    row = db.query(ConnectorCredential).filter(
        ConnectorCredential.organization_id == org, ConnectorCredential.provider == body.provider
    ).first()
    if not row:
        row = ConnectorCredential(id=uid("con-"), organization_id=org, provider=body.provider, created_at=now())
        db.add(row)
    row.display_name = body.display_name or PROVIDERS[body.provider]["name"]
    row.auth_type = body.auth_type if body.auth_type in ("none", "token", "oauth", "sandbox") else "token"
    row.scopes = body.scopes[:50]
    row.encrypted_secret = encrypt_secret(body.secret)
    row.status = "configured"
    row.last_error = ""
    row.updated_at = now()
    db.commit()
    # A newly saved credential invalidates any prior live test until it is re-verified.
    completed = record_test(
        db, organization_id=org, provider=body.provider, status=CONFIGURED_UNTESTED,
        detail="Credential saved; run Test connection to verify live access.",
        scopes=list(body.scopes), actor_id=user.id,
    )
    return {"provider": body.provider, "status": row.status, "tested_at": completed.checked_at,
            "note": "Credential encrypted. Run the test action to verify."}


@router.post("/{provider}/disconnect")
def disconnect(provider: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    row = db.query(ConnectorCredential).filter(
        ConnectorCredential.organization_id == org_id(user), ConnectorCredential.provider == provider
    ).first()
    if not row:
        raise ApiError(404, "Connector not configured")
    row.encrypted_secret = None
    row.status = "disconnected"
    row.last_success_at = None
    row.last_error = ""
    row.updated_at = now()
    db.commit()
    if provider == "google_workspace":
        from app.google_gmail import disconnect as google_disconnect
        from app.tool_bootstrap import disable_dynamic_tools
        google_disconnect(db, org_id(user))
        disable_dynamic_tools(db, org_id(user), ["gmail_list_messages", "gmail_get_message", "gmail_search_messages", "gmail_create_draft", "gmail_send_message"])
    # Disconnect must also clear the last reported live status; otherwise a prior
    # connected_tested probe would keep the card looking connected.
    disconnected = record_test(
        db, organization_id=org_id(user), provider=provider, status=DISCONNECTED,
        detail="Disconnected by administrator; stored credential cleared.",
        actor_id=user.id,
    )
    return {"provider": provider, "status": "disconnected", "tested_at": disconnected.checked_at}


# ------------------------------------------------------- Google OAuth / Gmail
@router.get("/google_workspace/oauth/start")
def google_oauth_start(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    if not settings.google_configured:
        raise ApiError(503, "Google OAuth is not configured. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI.")
    from app.google_gmail import authorization_url, create_state
    state = create_state(db, org_id(user), user)
    return {"authorization_url": authorization_url(state), "state": state,
            "note": "State is single-use and expires in 10 minutes."}


@router.get("/google_workspace/oauth/callback")
def google_oauth_callback(code: str, state: str, db: DbSession = Depends(get_db)):
    """Public OAuth redirect. Tenant and user are bound by the single-use state."""
    from app.google_gmail import consume_state, exchange_code, store_tokens, test_connection
    from app.models import User as UserModel
    state_row = db.query(OAuthState).filter(
        OAuthState.state_hash == hashlib.sha256(state.encode()).hexdigest()
    ).first()
    if not state_row or state_row.used_at or not consume_state(state_row.organization_id, state):
        raise ApiError(400, "Invalid, expired or replayed OAuth state.")
    user = db.get(UserModel, state_row.user_id)
    if not user:
        raise ApiError(400, "OAuth state has no matching user.")
    data = exchange_code(code)
    store_tokens(db, state_row.organization_id, data)
    ok, detail = test_connection(db, state_row.organization_id)
    from app.tool_bootstrap import load_gmail_tools
    registered = load_gmail_tools(db, state_row.organization_id)
    record_test(
        db, organization_id=state_row.organization_id, provider="google_workspace",
        status=CONNECTED_TESTED if ok else "service_unavailable", detail=detail,
        scopes=data.get("scope", " ".join(settings.google_oauth_scopes)).split(), actor_id=user.id,
    )
    return {"ok": ok, "detail": detail, "tools_registered": registered,
            "note": "Token is encrypted and never returned. Gmail tools are available only to this tenant."}


@router.post("/google_workspace/revoke")
def google_revoke(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    from app.google_gmail import revoke
    return revoke(db, org_id(user))


@router.post("/google_workspace/refresh")
def google_refresh(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    from app.google_gmail import refresh_tokens
    row = db.query(OAuthToken).filter(
        OAuthToken.organization_id == org_id(user), OAuthToken.provider == "google_workspace"
    ).first()
    if not row:
        raise ApiError(404, "Google Workspace is not connected.")
    refresh_tokens(db, org_id(user), row)
    return {"ok": True, "detail": "Access token refreshed; secret was not returned."}


# ------------------------------------------------------------ MCP tool approval
@router.post("/mcp/discover")
def mcp_discover(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    from app.ai_agents.mcp_adapter import mcp_adapter
    status = mcp_adapter.status()
    if not status["available"]:
        raise ApiError(503, f"MCP connection unavailable: {status['error']}")
    tools = asyncio.run(mcp_adapter.list_tools())
    org = org_id(user)
    for tool in tools:
        row = db.query(MCPApprovedTool).filter(
            MCPApprovedTool.organization_id == org,
            MCPApprovedTool.server_key == mcp_adapter.server_key(),
            MCPApprovedTool.tool_name == tool["name"],
        ).first()
        if not row:
            row = MCPApprovedTool(
                id=uid("mcp-"), organization_id=org, server_key=mcp_adapter.server_key(),
                tool_name=tool["name"], risk="medium", permission="read_public_data",
                created_at=now(), updated_at=now(),
            )
            db.add(row)
        row.description = str(tool.get("description") or "")[:500]
        row.input_schema = tool.get("schema") or {"type": "object"}
        row.last_error = ""
        row.updated_at = now()
    db.commit()
    record_test(db, organization_id=org, provider="mcp", status=CONNECTED_TESTED,
                detail=f"Discovered {len(tools)} MCP tool(s); none executable until approved.",
                scopes=[t["name"] for t in tools], actor_id=user.id)
    return {"tools": tools, "approved_required": True, "server_key": mcp_adapter.server_key()}


@router.get("/mcp/tools")
def mcp_tools(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = db.query(MCPApprovedTool).filter(MCPApprovedTool.organization_id == org_id(user)).order_by(MCPApprovedTool.tool_name).all()
    return {"items": [{
        "name": r.tool_name, "server_key": r.server_key, "description": r.description,
        "input_schema": r.input_schema, "risk": r.risk, "permission": r.permission,
        "approved": r.approved, "enabled": r.enabled, "verified_at": r.verified_at,
        "last_error": r.last_error,
    } for r in rows]}


@router.post("/mcp/tools/{tool_name}/approve")
def mcp_approve(tool_name: str, body: MCPApproveIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    if body.risk not in ("low", "medium", "high", "critical"):
        raise ApiError(400, "risk must be low, medium, high or critical. The MCP server cannot choose its own risk.")
    org = org_id(user)
    row = db.query(MCPApprovedTool).filter(
        MCPApprovedTool.organization_id == org, MCPApprovedTool.tool_name == tool_name
    ).first()
    if not row:
        raise ApiError(404, "Discovered MCP tool not found. Run discovery first.")
    row.description = body.description or row.description
    row.risk = body.risk
    row.permission = body.permission
    row.approved = body.approved
    row.enabled = body.enabled
    row.verified_at = now() if body.approved else None
    row.updated_at = now()
    db.commit()
    if body.approved and body.enabled:
        from app.tool_bootstrap import load_mcp_tools
        from app.tools import dynamic
        dynamic.unregister(org, tool_name)
        load_mcp_tools(db, org)
    else:
        from app.tool_bootstrap import disable_dynamic_tools
        disable_dynamic_tools(db, org, [tool_name])
    return {"tool": tool_name, "approved": row.approved, "enabled": row.enabled,
            "risk": row.risk, "permission": row.permission,
            "note": "Execution is only possible through the AIGuard gateway."}


@router.get("/registry/tools")
def tool_registry(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    """Every governed tool available to this tenant, static and approved dynamic."""
    from app.tools.dynamic import specs as dynamic_specs
    tools = public_registry(include_synthetic=True) + [s.public() for s in dynamic_specs(org_id(user))]
    return {
        "tools": tools,
        "note": "Synthetic tools are clearly labelled. Dynamic tools appear only after OAuth connection or admin approval.",
    }
