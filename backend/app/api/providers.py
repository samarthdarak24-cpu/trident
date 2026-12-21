"""AI/integration provider status and live health tests."""
from __future__ import annotations

import asyncio

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.ai_agents.gemini_adapter import gemini_adapter
from app.ai_agents.mcp_adapter import mcp_adapter
from app.capabilities import SLACK_NOT_IMPLEMENTED_DETAIL
from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.security import get_current_user
from app.database import get_db
from app.models import User
from app.platform_security import org_id, require_capability
from app.provider_status import (
    AUTH_FAILURE, CONFIGURED_UNTESTED, CONNECTED_TESTED, DISCONNECTED, RATE_LIMIT,
    SANDBOX_ACTIVE, SERVICE_UNAVAILABLE, classify_error, latest_test, provider_overview,
    record_test, test_view,
)

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("")
def list_providers(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    from app.provider_manager import PROVIDERS, get_provider, resolve_selection
    data = provider_overview(db, org_id(user))
    selection = resolve_selection(db, org_id(user))
    provider_data = []
    for name in PROVIDERS:
        instance = get_provider(name)
        try:
            info = instance.get_model_information()
        except Exception as exc:
            info = {"model": None, "pricing": {}, "detail": f"{type(exc).__name__}: {str(exc)[:180]}"}
        last = latest_test(db, org_id(user), name)
        configured = bool(
            settings.openrouter_configured if name == "openrouter"
            else settings.gemini_configured if name == "gemini"
            else True
        )
        if last:
            status = last.status
            detail = last.detail
        elif configured:
            status = CONFIGURED_UNTESTED
            detail = "Configured; run Test connection to earn connected_tested."
        else:
            status = DISCONNECTED
            detail = f"{name.upper()} credentials are not configured."
        provider_data.append({
            "provider": name,
            "model": (selection.model if selection and selection.provider == name else
                      info.get("model") or settings.active_ai_provider),
            "status": status,
            "detail": detail,
            "configured": configured,
            "active": bool(selection and selection.provider == name),
            "free_only": settings.free_only_mode,
            "confirmed_free": bool(info.get("pricing", {}).get("confirmed_free")),
            "request_count": selection.request_count if selection and selection.provider == name else 0,
            "total_tokens": selection.total_tokens if selection and selection.provider == name else 0,
            "estimated_cost": selection.estimated_cost if selection and selection.provider == name else 0,
            "last_success_at": selection.last_success_at if selection and selection.provider == name else None,
            "last_error": last.detail if last and last.status != CONNECTED_TESTED else "",
            "last_test": test_view(last),
            "available_models": info.get("free_models") or info.get("available_models"),
            "catalogue_fetched_at": info.get("catalogue_fetched_at"),
            "catalogue_stale": bool(info.get("catalogue_stale")),
        })
    data["ai_providers"] = provider_data
    data["active_provider"] = selection.provider if selection else settings.active_ai_provider
    data["free_only_mode"] = settings.free_only_mode
    return data


# Per-provider default models for selection when the caller omits "model".
# ACTIVE_AI_PROVIDER is a *provider name* (e.g. "ollama"), never a model id —
# using it as a model fallback made "select ollama" fail with
# "Model ollama is not installed locally" for any direct API caller.
_DEFAULT_MODELS = {
    "ollama": "ollama_model",
    "openrouter": "openrouter_model",
    "gemini": "gemini_model",
}


@router.put("/select")
def select_ai_provider(body: dict, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    from app.provider_manager import ProviderError, select_provider
    require_capability(user, "manage_integrations")
    try:
        provider = body["provider"]
        default_model = getattr(settings, _DEFAULT_MODELS.get(provider, ""), "") or ""
        row = select_provider(db, organization_id=org_id(user), provider=provider,
                              model=body.get("model") or default_model,
                              selected_by=user.id)
    except (ProviderError, KeyError) as exc:
        raise ApiError(400, str(exc))
    return {"provider": row.provider, "model": row.model, "selected": True}


@router.post("/resend/test-send")
def resend_test_send(body: dict, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    """Send a real Resend test email to an explicitly authorized recipient."""
    require_capability(user, "manage_integrations")
    to = str(body.get("to", "")).strip()
    if not to or "@" not in to:
        raise ApiError(400, "A valid authorized test recipient address is required")
    from app.resend_mail import ResendError, send_email
    try:
        result = send_email(to=to, subject="AIGuard Resend live test",
                            body="This is a real transactional test email from AIGuard.", kind="live_test")
        record_test(db, organization_id=org_id(user), provider="resend", status=CONNECTED_TESTED,
                    detail=f"Real Resend message accepted: {result['message_id']}",
                    scopes=["send"], actor_id=user.id)
        return {"ok": True, "status": "connected_tested", "message_id": result["message_id"],
                "provider": "resend", "to": to}
    except ResendError as exc:
        record_test(db, organization_id=org_id(user), provider="resend", status=SERVICE_UNAVAILABLE,
                    detail=str(exc)[:500], actor_id=user.id)
        raise ApiError(400, str(exc))


@router.get("/usage")
def provider_usage(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    from app.provider_manager import resolve_selection
    row = resolve_selection(db, org_id(user))
    if not row:
        return {"provider": None, "request_count": 0, "total_tokens": 0, "estimated_cost": 0}
    return {"provider": row.provider, "model": row.model, "request_count": row.request_count,
            "prompt_tokens": row.prompt_tokens, "completion_tokens": row.completion_tokens,
            "total_tokens": row.total_tokens, "estimated_cost": row.estimated_cost,
            "last_success_at": row.last_success_at, "daily_request_limit": settings.tenant_daily_request_limit,
            "daily_task_limit": settings.tenant_daily_task_limit}


def _github_test(token: str | None = None) -> tuple[bool, str]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "aiguard-provider-test"}
    effective = token or settings.github_token
    if effective:
        headers["Authorization"] = f"Bearer {effective}"
    try:
        with httpx.Client(timeout=settings.github_timeout_seconds, headers=headers) as client:
            response = client.get(f"{settings.github_api_base.rstrip('/')}/repos/octocat/Hello-World")
        if response.status_code == 200 and response.json().get("full_name"):
            return True, "Live GitHub REST call succeeded."
        return False, f"GitHub returned HTTP {response.status_code}."
    except Exception as exc:
        return False, f"GitHub test failed: {type(exc).__name__}: {exc}"


@router.post("/{provider}/test")
def test_provider(provider: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    require_capability(user, "manage_integrations")
    org = org_id(user)
    scopes: list[str] = []
    model: str | None = None
    try:
        if provider in ("gemini", "openrouter", "ollama"):
            from app.provider_manager import get_provider, resolve_selection
            instance = get_provider(provider)
            selection = resolve_selection(db, org)
            requested = selection.model if selection and selection.provider == provider else None
            health = instance.health_check(requested)
            model = health.get("model")
            status = CONNECTED_TESTED if health["ok"] else (
                RATE_LIMIT if health["status"] == "rate_limit" else
                (DISCONNECTED if health["status"] == "disconnected" else SERVICE_UNAVAILABLE)
            )
            detail = health["detail"]
        elif provider == "github":
            from app.models_platform import ConnectorCredential
            from app.platform_security import decrypt_secret
            row = db.query(ConnectorCredential).filter(
                ConnectorCredential.organization_id == org, ConnectorCredential.provider == "github"
            ).first()
            token = decrypt_secret(row.encrypted_secret) if row and row.encrypted_secret else None
            ok, detail = _github_test(token)
            status = CONNECTED_TESTED if ok else SERVICE_UNAVAILABLE
        elif provider == "google_workspace":
            if not settings.google_configured:
                status, detail = DISCONNECTED, "Google OAuth client is not configured."
            else:
                from app.google_gmail import test_connection
                ok, detail = test_connection(db, org)
                status = CONNECTED_TESTED if ok else SERVICE_UNAVAILABLE
                scopes = list(settings.google_oauth_scopes)
        elif provider == "mcp":
            if not settings.mcp_server_command:
                status, detail = DISCONNECTED, "MCP_SERVER_COMMAND is not configured."
            else:
                tools = asyncio.run(mcp_adapter.list_tools())
                status = CONNECTED_TESTED
                detail = f"Live MCP connection discovered {len(tools)} tool(s). Discovery is not execution approval."
                scopes = [t["name"] for t in tools]
        elif provider == "browser":
            from app.tools.browser import browser_adapter
            result = browser_adapter.probe()
            status = CONNECTED_TESTED if result["ok"] else SERVICE_UNAVAILABLE
            detail = f"Browser {result['browser']} launched and rendered a local probe."
        elif provider == "resend":
            from app.resend_mail import health_check as resend_health
            health = resend_health()
            status = health["status"] if health["status"] in (DISCONNECTED, "configured_untested") else (
                CONNECTED_TESTED if health["ok"] else SERVICE_UNAVAILABLE
            )
            detail = health["detail"]
        elif provider == "slack":
            status, detail = DISCONNECTED, SLACK_NOT_IMPLEMENTED_DETAIL
        else:
            raise ApiError(404, "Unknown provider")
    except Exception as exc:
        status = classify_error(exc)
        detail = str(exc)[:500]
    row = record_test(db, organization_id=org, provider=provider, status=status, detail=detail,
                      model=model, scopes=scopes, actor_id=user.id)
    return {"provider": provider, "ok": status == CONNECTED_TESTED, "status": status,
            "detail": detail, "checked_at": row.checked_at, "model": model, "scopes": scopes}
