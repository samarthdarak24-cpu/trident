"""Integration and regression tests for live-capability plumbing.

Tests requiring real provider credentials are marked integration and skip cleanly
when credentials are absent. Unit tests use mocks only for storage/parser checks
and never claim a live provider success.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AIGUARD_ENV", "test")
os.environ.setdefault("ALLOW_DEMO_LOGIN", "true")

from app.core.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ExecutionRecord, ToolDefinition, User  # noqa: E402
from app.models_platform import AgentRun, MCPApprovedTool, OAuthToken  # noqa: E402
from app.tools import dynamic  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def new_company(client, prefix="live"):
    email = f"{prefix}{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(f"{API}/auth/register", json={
        "email": email, "password": "strongpass123", "display_name": prefix.title(),
        "company": f"{prefix.title()} Live Workspace",
    })
    assert r.status_code == 201, r.text
    body = r.json()
    client.post(f"{API}/auth/login", json={"email": email, "password": "strongpass123"})
    return body


def test_local_env_file_is_loaded_and_process_environment_wins(monkeypatch, tmp_path):
    from app.core import config as config_module

    (tmp_path / ".env").write_text(
        "AIGUARD_DOTENV_PROBE=from-file\nAIGUARD_DOTENV_OVERRIDE=from-file\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config_module, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(config_module, "BASE_DIR", tmp_path)
    monkeypatch.delenv("AIGUARD_DOTENV_PROBE", raising=False)
    monkeypatch.setenv("AIGUARD_DOTENV_OVERRIDE", "from-process")

    config_module._load_environment()

    assert os.environ["AIGUARD_DOTENV_PROBE"] == "from-file"
    assert os.environ["AIGUARD_DOTENV_OVERRIDE"] == "from-process"


def test_gemini_default_model_is_current_and_obsolete_model_fails_honestly(monkeypatch):
    from dataclasses import replace
    from app.ai_agents import gemini_adapter as adapter_module

    assert settings.gemini_model == "gemini-3.8-flash"
    fake = replace(settings, gemini_api_key="fake-key-not-live", gemini_model="gemini-2.0-flash")
    monkeypatch.setattr(adapter_module, "settings", fake)
    status = adapter_module.gemini_adapter.status()
    assert status["configured"] is False
    assert status["mode"] == "sandbox"
    assert "shut down" in status["error"]
    with pytest.raises(adapter_module.GeminiError, match="shut down"):
        adapter_module.gemini_adapter._client()


def test_gemini_plain_json_fallback_is_still_a_live_plan(monkeypatch):
    from dataclasses import replace
    from types import SimpleNamespace
    from app.ai_agents import gemini_adapter as mod

    fake = replace(settings, gemini_api_key="fake-not-live", gemini_model="gemini-3.8-flash")
    monkeypatch.setattr(mod, "settings", fake)

    structured_failure = RuntimeError("503 UNAVAILABLE")

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            if config.get("response_schema") is not None:
                raise structured_failure
            return SimpleNamespace(text='{"objective":"live","steps":[]}')

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(mod.GeminiAdapter, "_client", lambda self: FakeClient())
    plan = mod.gemini_adapter.generate_plan(instruction="anything", tools=[])
    assert plan["task"] == "live"
    assert plan["steps"] == []


def test_provider_status_never_reports_sandbox_as_live(client):
    new_company(client, "prov")
    data = client.get(f"{API}/providers").json()
    gemini = next(p for p in data["providers"] if p["provider"] == "gemini")
    if settings.gemini_configured:
        # A configured key is never reported as sandbox merely because no test
        # has succeeded yet; it stays configured_untested until proven live.
        assert gemini["status"] in ("configured_untested", "connected_tested", "service_unavailable")
        assert gemini["mode"] in ("configured", "gemini")
    else:
        assert gemini["status"] == "sandbox_planner_active"
        assert gemini["mode"] == "sandbox"
    google = next(p for p in data["providers"] if p["provider"] == "google_workspace")
    assert google["status"] == "disconnected"


def test_connector_test_persists_honest_status(client, monkeypatch):
    """Connector tests must persist their result so the UI shows the latest live probe."""
    from app.api import connectors as connectors_api

    new_company(client, "conntest")
    github = next(i for i in client.get(f"{API}/connectors").json()["items"] if i["provider"] == "github")
    assert github["status"] == "configured_untested"
    assert github["last_test"]["checked_at"] is None

    monkeypatch.setattr(connectors_api, "_github_test", lambda token=None: (True, "Mocked live GitHub check"))
    r = client.post(f"{API}/connectors/github/test")
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True and r.json()["status"] == "connected_tested"
    assert r.json()["tested_at"]

    github = next(i for i in client.get(f"{API}/connectors").json()["items"] if i["provider"] == "github")
    assert github["status"] == "connected_tested"
    assert github["last_test"]["status"] == "connected_tested"
    assert github["last_test"]["detail"] == "Mocked live GitHub check"
    assert github["last_success_at"]
    providers = client.get(f"{API}/providers").json()["providers"]
    assert next(p for p in providers if p["provider"] == "github")["status"] == "connected_tested"

    # Saving a credential invalidates the previous live result until it is re-tested.
    r = client.post(f"{API}/connectors/connect", json={
        "provider": "github", "display_name": "GitHub", "secret": "tok", "auth_type": "token",
    })
    assert r.status_code == 201, r.text
    github = next(i for i in client.get(f"{API}/connectors").json()["items"] if i["provider"] == "github")
    assert github["status"] == "configured_untested"

    monkeypatch.setattr(connectors_api, "_github_test", lambda token=None: (True, "Mocked retest"))
    assert client.post(f"{API}/connectors/github/test").json()["status"] == "connected_tested"
    disc = client.post(f"{API}/connectors/github/disconnect")
    assert disc.status_code == 200 and disc.json()["status"] == "disconnected"
    github = next(i for i in client.get(f"{API}/connectors").json()["items"] if i["provider"] == "github")
    assert github["status"] == "disconnected"
    assert github["last_test"]["status"] == "disconnected"

    # A test against an unimplemented/unconfigured provider is recorded honestly.
    r = client.post(f"{API}/connectors/slack/test")
    assert r.status_code == 200 and r.json()["ok"] is False and r.json()["status"] == "disconnected"
    slack = next(i for i in client.get(f"{API}/connectors").json()["items"] if i["provider"] == "slack")
    assert slack["status"] == "disconnected"
    assert slack["last_test"]["checked_at"] is not None


def test_oauth_state_single_use_and_token_encryption(client):
    body = new_company(client, "oauth")
    org = body["organization"]["id"]
    from app.google_gmail import consume_state, create_state, store_tokens

    with SessionLocal() as db:
        user = db.get(User, body["user"]["id"])
        state = create_state(db, org, user)
        assert consume_state(db, org, state) is True
        assert consume_state(db, org, state) is False  # replay rejected
        row = store_tokens(db, org, {
            "access_token": "fake-access-token-not-live", "refresh_token": "fake-refresh-token-not-live",
            "expires_in": 3600, "scope": "https://www.googleapis.com/auth/gmail.readonly",
        })
        assert row.access_token_enc and row.access_token_enc != "fake-access-token-not-live"
        assert row.refresh_token_enc and row.refresh_token_enc != "fake-refresh-token-not-live"
        stored = db.get(OAuthToken, row.id)
        assert "fake-access-token" not in (stored.access_token_enc or "")
        assert "fake-refresh-token" not in (stored.refresh_token_enc or "")


def test_gmail_tools_register_only_after_connection_and_disconnect_removes_them(client):
    body = new_company(client, "gmailreg")
    org = body["organization"]["id"]
    from app.google_gmail import store_tokens
    from app.tool_bootstrap import disable_dynamic_tools, load_gmail_tools

    with SessionLocal() as db:
        store_tokens(db, org, {"access_token": "fake", "refresh_token": "fake-refresh", "expires_in": 3600})
        count = load_gmail_tools(db, org)
        assert count == 5
        assert "gmail_send_message" in dynamic.names(org)
        assert db.query(ToolDefinition).filter(ToolDefinition.organization_id == org, ToolDefinition.name == "gmail_send_message").first()
        disable_dynamic_tools(db, org, ["gmail_list_messages", "gmail_get_message", "gmail_search_messages", "gmail_create_draft", "gmail_send_message"])
        assert "gmail_send_message" not in dynamic.names(org)


def test_google_oauth_start_honest_when_unconfigured(client):
    new_company(client, "oauthstart")
    r = client.get(f"{API}/connectors/google_workspace/oauth/start")
    if settings.google_configured:
        assert r.status_code == 200 and "accounts.google.com" in r.json()["authorization_url"]
    else:
        assert r.status_code == 503
        assert "GOOGLE_CLIENT_ID" in r.json()["error"]


@pytest.mark.integration
@pytest.mark.skipif(not settings.google_configured, reason="Google OAuth credentials are not configured")
def test_live_google_oauth_start_when_configured(client):
    new_company(client, "oauthlive")
    r = client.get(f"{API}/connectors/google_workspace/oauth/start")
    assert r.status_code == 200
    assert "accounts.google.com" in r.json()["authorization_url"]
    # Completing consent requires an interactive browser and a real test account.


def test_mcp_discovery_approval_and_governed_execution(client, monkeypatch):
    new_company(client, "mcplive")
    from app.ai_agents import mcp_adapter as mcp_module
    from app.ai_agents.mcp_adapter import mcp_adapter

    original = mcp_adapter.command
    server = Path(__file__).resolve().parents[1] / "mcp_demo_server.py"
    test_command = f"{sys.executable} {server.as_posix()}"
    # Deterministic allowlist for the repository's demo server, independent of local .env config.
    monkeypatch.setattr(
        mcp_module, "settings",
        SimpleNamespace(mcp_server_command=test_command, mcp_allowed_commands=(test_command,)),
    )
    mcp_adapter.command = test_command
    try:
        discovered = client.post(f"{API}/connectors/mcp/discover")
        assert discovered.status_code == 200, discovered.text
        names = {t["name"] for t in discovered.json()["tools"]}
        assert {"echo_ticket", "customer_lookup"} <= names

        tools = client.get(f"{API}/connectors/mcp/tools").json()["items"]
        echo = next(t for t in tools if t["name"] == "echo_ticket")
        assert echo["approved"] is False

        # Unapproved tool cannot be planned or executed.
        denied = client.post(f"{API}/runs", json={"instruction": "Use MCP tool echo_ticket with ticket_id T-1001"})
        assert denied.json()["state"] == "FAILED"

        approved = client.post(f"{API}/connectors/mcp/tools/echo_ticket/approve", json={
            "risk": "medium", "permission": "read_public_data", "approved": True, "enabled": True,
        })
        assert approved.status_code == 200, approved.text
        run = client.post(f"{API}/runs", json={"instruction": "Use MCP tool echo_ticket with ticket_id T-1001"}).json()
        assert run["state"] == "COMPLETED", run
        assert run["steps"][0]["tool"] == "echo_ticket"
        assert run["steps"][0]["status"] == "succeeded"
        assert run["results"][0]["result"]["source"] == "mcp"
        assert run["receipts"][0]["verification_status"] == "verified"

        # Revoking approval removes availability again.
        client.post(f"{API}/connectors/mcp/tools/echo_ticket/approve", json={"approved": False, "enabled": False})
        denied_after = client.post(f"{API}/runs", json={"instruction": "Use MCP tool echo_ticket with ticket_id T-1001"}).json()
        assert denied_after["state"] == "FAILED"
    finally:
        mcp_adapter.command = original
        with SessionLocal() as db:
            rows = db.query(MCPApprovedTool).filter(MCPApprovedTool.tool_name == "echo_ticket").all()
            for row in rows:
                dynamic.unregister(row.organization_id, "echo_ticket")


def test_browser_probe_launches_system_chrome_when_configured(monkeypatch):
    from app.tools import browser as browser_module
    if importlib.util.find_spec("playwright") is None:
        pytest.skip("playwright optional extra is not installed (pip install '.[browser]')")
    executable = browser_module.browser_adapter.executable()
    if not executable:
        pytest.skip("No Chrome/Chromium executable available")
    fake_settings = SimpleNamespace(
        enable_browser=True, browser_allowed_domains=("example.com",),
        browser_executable=executable, tool_timeout_seconds=20,
    )
    monkeypatch.setattr(browser_module, "settings", fake_settings)
    result = browser_module.browser_adapter.probe()
    assert result["ok"] is True
    assert "aiguard-browser-probe" in result["text"]


def test_run_event_stream_reconnects_from_last_event_id(client):
    new_company(client, "sse")
    run = client.post(f"{API}/runs", json={"instruction": "Read ticket T-1001"}).json()
    events = client.get(f"{API}/runs/{run['id']}/events").json()["events"]
    assert len(events) >= 2
    last = events[-1]["sequence"]
    with client.stream("GET", f"{API}/events/runs/{run['id']}", params={"last": last - 1}) as response:
        assert response.status_code == 200
        lines = []
        seen_run = False
        for line in response.iter_lines():
            lines.append(line)
            if "event: run" in line:
                seen_run = True
            elif seen_run and line.startswith("data:"):
                break
            if len(lines) > 60:
                break
    joined = "\n".join(lines)
    assert "aiguard-custom-sse" in joined
    assert "event: run" in joined
    assert f'"sequence":{last}' in joined or f'"sequence": {last}' in joined


def test_approval_execution_record_uses_approval_tenant(client):
    body = new_company(client, "aprorg")
    org = body["organization"]["id"]
    run = client.post(f"{API}/runs", json={"instruction": "Send an email to x@external.example about tenant check"}).json()
    pending = client.get(f"{API}/approvals", params={"status": "pending"}).json()
    approval = pending[0]
    assert client.post(f"{API}/approvals/{approval['id']}/approve", json={"reason": "Tenant check"}).status_code == 200
    with SessionLocal() as db:
        record = db.query(ExecutionRecord).filter(ExecutionRecord.action_request_id == approval["action_request_id"]).first()
        assert record is not None and record.organization_id == org
        run_row = db.get(AgentRun, run["id"])
        assert run_row.organization_id == org


def test_retry_is_bounded_and_does_not_retry_validation_errors():
    from app.agent_runtime.reliability import retry_call
    attempts = {"n": 0}

    def transient():
        attempts["n"] += 1
        raise TimeoutError("timed out")

    with pytest.raises(TimeoutError):
        retry_call(transient, attempts=2, base_delay=0.01)
    assert attempts["n"] == 2

    def invalid():
        attempts["n"] += 1
        raise ValueError("invalid arguments")

    before = attempts["n"]
    with pytest.raises(ValueError):
        retry_call(invalid, attempts=3, base_delay=0.01)
    assert attempts["n"] == before + 1


def test_stale_run_recovery_does_not_reexecute(client):
    from datetime import datetime, timedelta, timezone
    from app.agent_runtime.reliability import recover_stale_runs
    from app.models import Organization

    body = new_company(client, "recover")
    org = body["organization"]["id"]
    old = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with SessionLocal() as db:
        run = AgentRun(
            id=f"run-recover-{uuid.uuid4().hex[:8]}", organization_id=org, user_id=body["user"]["id"],
            agent_name="AIGuardAgent", instruction="Long running task", state="RUNNING",
            plan={"steps": []}, final_answer="", error="", model_mode="sandbox", environment="production",
            token_usage={}, cost_estimate=0, attempt=1, created_at=old, updated_at=old, started_at=old,
        )
        db.add(run)
        db.commit()
        changed = recover_stale_runs(db)
        assert changed >= 1
        db.refresh(run)
        assert run.state == "FAILED"
        assert "NOT retried" in run.error
        assert db.query(ExecutionRecord).filter(ExecutionRecord.organization_id == org).count() == 0


def test_stale_planning_and_created_runs_recovered_fresh_and_waiting_untouched(client):
    from datetime import datetime, timedelta, timezone

    from app.agent_runtime.reliability import recover_stale_runs
    from app.models import AuditEvent

    body = new_company(client, "recover2")
    org = body["organization"]["id"]
    old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    fresh = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _mk(suffix, state, stamp):
        return AgentRun(
            id=f"run-{suffix}-{uuid.uuid4().hex[:8]}", organization_id=org, user_id=body["user"]["id"],
            agent_name="AIGuardAgent", instruction="Stale recovery probe", state=state,
            plan={"steps": []}, final_answer="", error="", model_mode="sandbox", environment="production",
            token_usage={}, cost_estimate=0, attempt=1, created_at=stamp, updated_at=stamp,
            started_at=stamp if state != "CREATED" else None,
        )

    with SessionLocal() as db:
        stale_planning = _mk("staleplan", "PLANNING", old)
        stale_created = _mk("stalecreated", "CREATED", old)
        live_planning = _mk("liveplan", "PLANNING", fresh)
        waiting = _mk("waiting", "WAITING_FOR_APPROVAL", old)
        db.add_all([stale_planning, stale_created, live_planning, waiting])
        db.commit()
        changed = recover_stale_runs(db)
        assert changed >= 2
        for run in (stale_planning, stale_created):
            db.refresh(run)
            assert run.state == "FAILED"
            assert "Recovered stale run" in run.error and "NOT retried" in run.error
            assert run.duration_ms is not None and run.duration_ms > 0
            assert run.completed_at
        db.refresh(live_planning)
        assert live_planning.state == "PLANNING"
        db.refresh(waiting)
        assert waiting.state == "WAITING_FOR_APPROVAL"
        recovered = db.query(AuditEvent).filter(
            AuditEvent.organization_id == org, AuditEvent.event_type == "run.recovered"
        ).count()
        assert recovered >= 2


def test_refresh_requires_stored_refresh_token():
    from app.google_gmail import refresh_tokens
    with SessionLocal() as db:
        row = OAuthToken(
            id=f"oat-test-{uuid.uuid4().hex[:8]}", organization_id="org-missing", provider="google_workspace",
            access_token_enc=None, refresh_token_enc=None, token_type="Bearer", scopes=[],
            status="disconnected", last_error="", created_at="2026-01-01T00:00:00Z", updated_at="2026-01-01T00:00:00Z",
        )
        with pytest.raises(RuntimeError, match="refresh token"):
            refresh_tokens(db, "org-missing", row)
