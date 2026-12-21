"""Honest provider status model.

A provider is only ``connected_tested`` after a live call succeeded and that result
was persisted. Presence of a key is never reported as a successful connection.
"""
from __future__ import annotations

from sqlalchemy.orm import Session as DbSession

from app.capabilities import SLACK_NOT_IMPLEMENTED_DETAIL
from app.core.config import settings
from app.core.utils import now
from app.models_platform import ConnectorCredential, MCPApprovedTool, OAuthToken, ProviderTest, uid

CONNECTED_TESTED = "connected_tested"
CONFIGURED_UNTESTED = "configured_untested"
DISCONNECTED = "disconnected"
AUTH_FAILURE = "authentication_failure"
RATE_LIMIT = "rate_limit"
SERVICE_UNAVAILABLE = "service_unavailable"
SANDBOX_ACTIVE = "sandbox_planner_active"

ALL_STATUSES = (
    CONNECTED_TESTED, CONFIGURED_UNTESTED, DISCONNECTED, AUTH_FAILURE,
    RATE_LIMIT, SERVICE_UNAVAILABLE, SANDBOX_ACTIVE,
)


def classify_error(exc: Exception) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(m in text for m in ("401", "403", "invalid api key", "unauthorized", "authentication", "invalid_client")):
        return AUTH_FAILURE
    if any(m in text for m in ("429", "rate limit", "quota", "resource_exhausted")):
        return RATE_LIMIT
    return SERVICE_UNAVAILABLE


def latest_test(db: DbSession, organization_id: str, provider: str) -> ProviderTest | None:
    return (
        db.query(ProviderTest)
        .filter(ProviderTest.organization_id == organization_id, ProviderTest.provider == provider)
        .order_by(ProviderTest.checked_at.desc())
        .first()
    )


def record_test(
    db: DbSession, *, organization_id: str, provider: str, status: str, detail: str,
    model: str | None = None, scopes: list | None = None, actor_id: str | None = None,
) -> ProviderTest:
    if status not in ALL_STATUSES:
        raise ValueError(f"Unknown provider status: {status}")
    row = ProviderTest(
        id=uid("pht-"), organization_id=organization_id, provider=provider, status=status,
        detail=(detail or "")[:800], model=model, scopes=list(scopes or []),
        checked_at=now(), actor_id=actor_id,
    )
    db.add(row)
    db.commit()
    return row


def test_view(row: ProviderTest | None) -> dict:
    if not row:
        return {"status": None, "detail": "No live test has been run.", "checked_at": None, "model": None, "scopes": []}
    return {
        "status": row.status, "detail": row.detail, "checked_at": row.checked_at,
        "model": row.model, "scopes": list(row.scopes or []),
    }


def gemini_status(db: DbSession, organization_id: str) -> dict:
    if not settings.gemini_configured:
        return {
            "provider": "gemini", "status": SANDBOX_ACTIVE, "configured": False,
            "model": settings.gemini_model, "mode": "sandbox",
            "detail": "GEMINI_API_KEY is not set; the labelled local sandbox planner is active.",
            "requires_credentials": True, "last_test": test_view(None),
        }
    last = latest_test(db, organization_id, "gemini")
    return {
        "provider": "gemini", "status": last.status if last else CONFIGURED_UNTESTED, "configured": True,
        "model": settings.gemini_model, "mode": "gemini" if last and last.status == CONNECTED_TESTED else "configured",
        "detail": last.detail if last else "GEMINI_API_KEY is configured but no live request has succeeded yet.",
        "requires_credentials": True, "last_test": test_view(last),
    }


def provider_overview(db: DbSession, organization_id: str) -> dict:
    """Return every provider with explicit status, auth, scopes, tools and health."""
    connectors = {
        row.provider: row for row in db.query(ConnectorCredential)
        .filter(ConnectorCredential.organization_id == organization_id).all()
    }
    oauth = {
        row.provider: row for row in db.query(OAuthToken)
        .filter(OAuthToken.organization_id == organization_id).all()
    }
    mcp_rows = db.query(MCPApprovedTool).filter(MCPApprovedTool.organization_id == organization_id).all()

    def connector(name: str, *, configured: bool, live_ready: bool, auth: str, scopes: list | None = None) -> dict:
        row = connectors.get(name)
        token = oauth.get(name)
        last = latest_test(db, organization_id, name)
        status = last.status if last else (CONNECTED_TESTED if row and row.status == "connected" else (CONFIGURED_UNTESTED if configured else DISCONNECTED))
        return {
            "provider": name,
            "status": status,
            "configured": bool(configured or row or token),
            "authentication": auth,
            "scopes": list(scopes or (token.scopes if token else (row.scopes if row else []))),
            "tools": [],
            "approved_tools": [],
            "last_success_at": (last.checked_at if last and last.status == CONNECTED_TESTED else (row.last_success_at if row else None)),
            "last_error": (row.last_error if row else (token.last_error if token else (last.detail if last else ""))),
            "last_test": test_view(last),
        }

    github = connector("github", configured=True, live_ready=True, auth="optional token")
    github["status"] = (latest_test(db, organization_id, "github").status
                        if latest_test(db, organization_id, "github") else CONFIGURED_UNTESTED)
    github["tools"] = [
        "github_repo_info", "github_search_repos", "github_get_readme", "github_research_readme",
    ]

    google = connector(
        "google_workspace", configured=bool(settings.google_configured or oauth.get("google_workspace")),
        live_ready=False, auth="oauth2" if oauth.get("google_workspace") else "required",
        scopes=list(settings.google_oauth_scopes),
    )
    google["tools"] = [
        "gmail_list_messages", "gmail_get_message", "gmail_search_messages",
        "gmail_create_draft", "gmail_send_message",
    ] if google["configured"] else []
    if not oauth.get("google_workspace") and not settings.google_configured:
        google["status"] = DISCONNECTED

    slack = connector("slack", configured=bool(connectors.get("slack")), live_ready=False, auth="required")
    slack["detail"] = SLACK_NOT_IMPLEMENTED_DETAIL
    slack["implemented"] = False
    mcp = connector("mcp", configured=bool(settings.mcp_server_command), live_ready=False, auth="trusted command allowlist")
    mcp["discovered_tools"] = [
        {"name": r.tool_name, "server": r.server_key, "approved": r.approved, "enabled": r.enabled,
         "risk": r.risk, "permission": r.permission, "last_error": r.last_error}
        for r in mcp_rows
    ]
    mcp["approved_tools"] = [r.tool_name for r in mcp_rows if r.approved and r.enabled]

    browser = connector("browser", configured=settings.enable_browser, live_ready=False, auth="none")
    browser["allowed_domains"] = list(settings.browser_allowed_domains)

    resend = connector("resend", configured=bool(settings.resend_configured),
                       live_ready=False, auth="api key" if settings.resend_api_key else "required")
    resend["status"] = CONFIGURED_UNTESTED if settings.resend_configured else DISCONNECTED
    resend["detail"] = ("Resend key configured; sender domain and recipient must be verified with a real send."
                        if settings.resend_configured else "RESEND_API_KEY / RESEND_FROM_EMAIL not configured")
    resend["tools"] = ["resend_send_email"]

    return {
        "providers": [gemini_status(db, organization_id), github, google, slack, mcp, browser, resend],
        "note": "connected_tested requires a persisted successful live test. Sandbox is never reported as live Gemini.",
    }
