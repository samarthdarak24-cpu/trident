"""Platform tests: registration, tenants, roles, agent lifecycle, approvals,
real tool execution, verification receipts, evidence, SSE and failure paths.

Mock services are used ONLY in controlled unit tests of the Gemini plan parser;
the integration tests below use real SQLite and the real GitHub public API where
network is available (skipped cleanly otherwise, never faked).
"""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.gettempdir()}/aiguard_test_{uuid.uuid4().hex[:8]}.db")
os.environ["AIGUARD_ENV"] = "test"
os.environ["ALLOW_DEMO_LOGIN"] = "true"

from app.main import app  # noqa: E402
from app.agent_runtime.lifecycle import (  # noqa: E402
    ALL_STATES, CANCELLED, COMPLETED, CREATED, FAILED, PLANNING, RUNNING,
    VALIDATING, VERIFYING, WAITING_FOR_APPROVAL, can_transition,
)
from app.ai_agents.gemini_adapter import GeminiError, parse_plan_response  # noqa: E402
from app.tools.registry import get_tool, validate_arguments  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def new_company(client, prefix="co"):
    email = f"{prefix}{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(f"{API}/auth/register", json={
        "email": email, "password": "strongpass123", "display_name": prefix.title(),
        "company": f"{prefix.title()} Workspace",
    })
    assert r.status_code == 201, r.text
    body = r.json()
    client.post(f"{API}/auth/login", json={"email": email, "password": "strongpass123"})
    return body


# --------------------------------------------------------------- unit tests
def test_state_transitions():
    assert can_transition(CREATED, VALIDATING)
    assert can_transition(VALIDATING, PLANNING)
    assert can_transition(PLANNING, RUNNING)
    assert can_transition(RUNNING, VERIFYING)
    assert can_transition(VERIFYING, COMPLETED)
    assert can_transition(RUNNING, WAITING_FOR_APPROVAL)
    assert can_transition(WAITING_FOR_APPROVAL, RUNNING)
    assert not can_transition(COMPLETED, RUNNING)
    assert not can_transition(CANCELLED, COMPLETED)
    assert len(ALL_STATES) == 9


def test_plan_parser_accepts_valid_json():
    plan = parse_plan_response('{"objective":"x","steps":[{"action":"a","tool":"github_repo_info","arguments":{"repo":"octocat/Hello-World"},"reason":"r"}],"notes":""}')
    assert plan["steps"][0]["tool"] == "github_repo_info"
    assert plan["steps"][0]["id"] == "step_1"


def test_plan_parser_rejects_malformed_output():
    with pytest.raises(GeminiError):
        parse_plan_response("not json")
    with pytest.raises(GeminiError):
        parse_plan_response('{"steps":"not-an-array"}')


def test_tool_schema_validation():
    spec = get_tool("github_repo_info")
    assert validate_arguments(spec, {"repo": "octocat/Hello-World"}) is None
    assert validate_arguments(spec, {"repo": "bad repo"}) is not None
    assert validate_arguments(spec, {}) is not None


def test_risk_is_registry_derived():
    assert get_tool("github_repo_info").risk == "low"
    assert get_tool("send_email").risk == "high"
    assert get_tool("delete_user") is None  # not in governed registry


# ------------------------------------------------------- registration/auth
def test_registration_creates_company_admin_and_tenant(client):
    body = new_company(client, "reg")
    assert body["user"]["role"] == "company_admin"
    assert body["organization"]["id"].startswith("org-")
    me = client.get(f"{API}/auth/me").json()
    assert me["user"]["organization_id"] == body["organization"]["id"]


def test_registration_rejects_duplicate_email(client):
    body = new_company(client, "dup")
    email = body["user"]["email"]
    r = client.post(f"{API}/auth/register", json={
        "email": email, "password": "strongpass123", "company": "Other",
    })
    assert r.status_code == 409


def test_forgot_password_returns_token_and_reset_works(client):
    body = new_company(client, "forgot")
    email = body["user"]["email"]
    r = client.post(f"{API}/auth/forgot-password", json={"email": email})
    assert r.status_code == 200
    token = r.json().get("reset_token_dev_only")
    assert token
    r = client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "brandnewpass1"})
    assert r.status_code == 200
    assert client.post(f"{API}/auth/login", json={"email": email, "password": "brandnewpass1"}).status_code == 200


def test_team_create_and_role_capabilities(client):
    new_company(client, "team")
    r = client.post(f"{API}/auth/team/create", json={
        "email": f"emp{uuid.uuid4().hex[:8]}@example.com", "password": "strongpass123",
        "display_name": "Employee", "role": "employee",
    })
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "employee"


# --------------------------------------------------------- real external tool
def test_real_github_tool_end_to_end_with_verified_receipt(client):
    """Genuine external integration. Skips without network, never fakes a result."""
    import httpx
    try:
        probe = httpx.get("https://api.github.com/repos/octocat/Hello-World", timeout=8,
                          headers={"User-Agent": "aiguard-test"})
        if probe.status_code != 200:
            pytest.skip("GitHub API not reachable")
    except Exception:
        pytest.skip("GitHub API not reachable")

    new_company(client, "gh")
    r = client.post(f"{API}/runs", json={"instruction": "Look up GitHub repo info for octocat/Hello-World"})
    assert r.status_code == 201, r.text
    run = r.json()
    assert run["state"] == "COMPLETED"
    assert run["plan"]["planner"] in ("sandbox", "gemini", "sandbox-fallback")
    assert any(s["tool"] == "github_repo_info" and s["status"] == "succeeded" for s in run["steps"])
    receipt = [x for x in run["receipts"] if x["tool"] == "github_repo_info"][0]
    assert receipt["provider"] == "github"
    assert receipt["verification_status"] == "verified"
    assert "github.com" in receipt["provider_reference"]
    # Evidence + events are durable
    rid = run["id"]
    assert client.get(f"{API}/runs/{rid}/evidence").status_code == 200
    events = client.get(f"{API}/runs/{rid}/events").json()["events"]
    assert any(e["type"] == "TOOL_RESULT" for e in events)
    assert any(e["type"] == "VERIFICATION_RESULT" for e in events)
    assert [e["sequence"] for e in events] == sorted(e["sequence"] for e in events)


def test_real_github_search(client):
    import httpx
    try:
        probe = httpx.get("https://api.github.com/search/repositories?q=langgraph&per_page=1", timeout=8,
                          headers={"User-Agent": "aiguard-test"})
        if probe.status_code != 200:
            pytest.skip("GitHub API not reachable")
    except Exception:
        pytest.skip("GitHub API not reachable")
    new_company(client, "ghs")
    r = client.post(f"{API}/runs", json={"instruction": "Search GitHub repositories for langgraph"})
    run = r.json()
    assert run["state"] == "COMPLETED"
    assert any(s["tool"] == "github_search_repos" and s["status"] == "succeeded" for s in run["steps"])


# ---------------------------------------------------------------- approvals
def test_approval_pause_reject_and_single_use(client):
    new_company(client, "apr")
    r = client.post(f"{API}/runs", json={"instruction": "Send an email to partner@external.example about Q3"})
    run = r.json()
    assert run["state"] == WAITING_FOR_APPROVAL
    rid = run["id"]
    pending = client.get(f"{API}/approvals", params={"status": "pending"}).json()
    assert len(pending) >= 1
    aid = pending[0]["id"]
    # Reject -> no execution, run still terminal but step rejected
    rr = client.post(f"{API}/approvals/{aid}/reject", json={"reason": "Not authorized"})
    assert rr.status_code == 200
    after = client.get(f"{API}/runs/{rid}").json()
    assert after["state"] == COMPLETED
    assert after["steps"][0]["status"] == "rejected"
    # Replay rejected
    assert client.post(f"{API}/approvals/{aid}/approve", json={"reason": "Replay"}).status_code == 409


def test_approval_approve_executes_once(client):
    new_company(client, "app")
    r = client.post(f"{API}/runs", json={"instruction": "Send an email to finance@external.example about Q4"})
    run = r.json()
    rid = run["id"]
    pending = client.get(f"{API}/approvals", params={"status": "pending"}).json()
    aid = pending[0]["id"]
    rr = client.post(f"{API}/approvals/{aid}/approve", json={"reason": "Finance lead approved"})
    assert rr.status_code == 200
    after = client.get(f"{API}/runs/{rid}").json()
    assert after["state"] == COMPLETED
    assert after["steps"][0]["status"] == "succeeded"


# ------------------------------------------------------------ tenant isolation
def test_cross_tenant_run_and_approval_isolation(client):
    new_company(client, "isoa")
    run = client.post(f"{API}/runs", json={"instruction": "Send an email to x@external.example about test"}).json()
    rid = run["id"]
    approvals_a = client.get(f"{API}/approvals").json()
    client.post(f"{API}/auth/logout")
    new_company(client, "isob")
    assert client.get(f"{API}/runs/{rid}").status_code == 404
    assert client.get(f"{API}/runs/{rid}/evidence").status_code == 404
    assert len(client.get(f"{API}/approvals").json()) == 0
    assert approvals_a  # A really had an approval; B cannot see it


def test_legacy_workspace_threads_are_tenant_scoped(client):
    """Preserved workspace routes must not write or read across tenants."""
    assert client.post(f"{API}/auth/demo-login", json={"role": "admin"}).status_code == 200
    created = client.post(f"{API}/workspace/threads", json={"title": "Tenant A", "agent": "WorkspaceBot"})
    assert created.status_code == 201, created.text
    thread_id = created.json()["id"]
    caller_org = client.get(f"{API}/auth/me").json()["user"]["organization_id"]

    from app.database import SessionLocal
    from app.models import AgentThread
    with SessionLocal() as db:
        stored = db.get(AgentThread, thread_id)
    assert stored is not None and stored.organization_id == caller_org

    client.post(f"{API}/auth/logout")
    new_company(client, "wsiso")
    assert client.get(f"{API}/workspace/threads/{thread_id}").status_code == 404
    assert thread_id not in str(client.get(f"{API}/workspace/threads").json())


# ------------------------------------------------------------- evaluator
def test_evaluator_login_scenarios_and_reset(client):
    r = client.post(f"{API}/auth/evaluator-login")
    assert r.status_code == 200, r.text
    assert r.json().get("evaluator") is True
    scenarios = client.get(f"{API}/evaluations/scenarios").json()["items"]
    assert len(scenarios) >= 4
    assert any(s["key"] == "github-repo-lookup" for s in scenarios)
    custom = client.post(f"{API}/evaluations/custom", json={"instruction": "Read ticket T-1001"})
    assert custom.status_code == 201
    assert custom.json()["state"] in (COMPLETED, WAITING_FOR_APPROVAL)
    hist = client.get(f"{API}/evaluations/runs").json()["items"]
    assert len(hist) >= 1
    reset = client.post(f"{API}/evaluations/reset")
    assert reset.status_code == 200
    assert len(client.get(f"{API}/evaluations/runs").json()["items"]) == 0


def test_evaluator_cannot_read_company_runs(client):
    new_company(client, "cmp")
    run = client.post(f"{API}/runs", json={"instruction": "Read ticket T-1001"}).json()
    rid = run["id"]
    client.post(f"{API}/auth/logout")
    client.post(f"{API}/auth/evaluator-login")
    assert client.get(f"{API}/runs/{rid}").status_code == 404


# ------------------------------------------------------------ failure paths
def test_invalid_task_instruction_rejected(client):
    new_company(client, "bad")
    assert client.post(f"{API}/runs", json={"instruction": ""}).status_code == 400
    assert client.post(f"{API}/runs", json={"instruction": "x" * 5000}).status_code == 422


def test_unauthorized_access(client):
    c = TestClient(app)
    assert c.get(f"{API}/runs").status_code == 401
    assert c.post(f"{API}/evaluations/custom", json={"instruction": "x"}).status_code == 401


def test_connectors_honest_status_and_registry(client):
    new_company(client, "conn")
    items = client.get(f"{API}/connectors").json()["items"]
    github = next(i for i in items if i["provider"] == "github")
    assert github["live_ready"] is True
    assert github["status"] != "connected"  # no test on record yet
    google = next(i for i in items if i["provider"] == "google_workspace")
    assert google["status"] == "disconnected"
    tools = client.get(f"{API}/connectors/registry/tools").json()["tools"]
    assert any(t["name"] == "github_repo_info" and not t["synthetic"] for t in tools)
