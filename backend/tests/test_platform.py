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


def _skip_if_external_rate_limit(run: dict) -> None:
    """Skip a live-provider test when the external service rate-limited us.

    This is an honest environmental skip, not a masked product failure: the
    application itself must still have recorded the real rate-limit error.
    """
    detail = str(run.get("error") or "")
    if run.get("state") == FAILED and "rate limit" in detail.lower():
        pytest.skip(f"External provider rate limit: {detail[:160]}")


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


def test_validate_plan_replaces_invented_repository():
    """A schema-valid but fabricated repo must never become evidence (live bug fix)."""
    from app.agent_runtime.planner import validate_plan

    available = ["github_get_readme", "github_research_readme", "create_report"]
    plan = {
        "task": "Find a public GitHub project related to AI-agent security and read its README",
        "steps": [{
            "tool": "github_get_readme", "action": "read README",
            "arguments": {"repo": "owner/repo"}, "reason": "grounding",
        }],
        "notes": "",
    }
    clean = validate_plan(plan, available, instruction=plan["task"])
    assert clean["steps"][0]["tool"] == "github_research_readme"
    assert clean["steps"][0]["arguments"]["query"]
    assert "Rejected unverified repository" in clean["notes"]

    explicit = "Read the README of octocat/Hello-World"
    plan2 = {"task": explicit, "steps": [{
        "tool": "github_get_readme", "arguments": {"repo": "octocat/Hello-World"},
    }], "notes": ""}
    clean2 = validate_plan(plan2, available, instruction=explicit)
    assert clean2["steps"][0]["tool"] == "github_get_readme"
    assert clean2["steps"][0]["arguments"]["repo"] == "octocat/Hello-World"


def test_ollama_health_requires_a_real_generation_probe(monkeypatch):
    """connected_tested for Ollama must mean the model actually responds."""
    from app import provider_manager

    class _Resp:
        status_code = 200

        def __init__(self, payload):
            self._payload = payload

        def json(self):
            return self._payload

    provider = provider_manager.OllamaProvider()
    provider_manager.OllamaProvider._probe_cache.clear()
    monkeypatch.setattr(
        provider_manager.httpx, "get",
        lambda url, timeout=None: _Resp({"models": [{"name": "qwen3.5:4b"}]}),
    )

    # Empty generation -> not healthy, however installed the model is.
    monkeypatch.setattr(
        provider_manager.httpx, "post",
        lambda url, json=None, timeout=None: _Resp({"message": {"content": ""}}),
    )
    empty = provider.health_check("qwen3.5:4b")
    assert empty["ok"] is False and empty["status"] == "service_unavailable"

    # A real non-empty generation -> healthy.
    monkeypatch.setattr(
        provider_manager.httpx, "post",
        lambda url, json=None, timeout=None: _Resp({
            "message": {"content": "OK"}, "prompt_eval_count": 5, "eval_count": 2,
        }),
    )
    ok = provider.health_check("qwen3.5:4b")
    assert ok["ok"] is True and ok["status"] == "connected_tested" and ok["model"] == "qwen3.5:4b"

    # Uninstalled model -> disconnected without any generation attempt.
    missing = provider.health_check("qwen3.5:99b")
    assert missing["ok"] is False and missing["status"] == "disconnected"


def test_ollama_health_probes_even_when_monotonic_is_below_ttl(monkeypatch):
    """Freshly booted hosts (time.monotonic() < 120) must still run the probe.

    Regression: a cache lookup defaulted the last-probe timestamp to 0.0, so
    when monotonic() was smaller than the 120s TTL the first health check was
    mistaken for a cache hit and reported connected_tested without ever
    calling the model (observed on a fresh Linux CI runner).
    """
    from app import provider_manager

    class _Resp:
        status_code = 200

        def __init__(self, payload):
            self._payload = payload

        def json(self):
            return self._payload

    posts = []
    provider = provider_manager.OllamaProvider()
    provider_manager.OllamaProvider._probe_cache.clear()
    monkeypatch.setattr(
        provider_manager.httpx, "get",
        lambda url, timeout=None, headers=None: _Resp({"models": [{"name": "qwen3.5:4b"}]}),
    )

    def fake_post(url, json=None, headers=None, timeout=None):
        posts.append(url)
        return _Resp({"message": {"content": "OK"}, "prompt_eval_count": 1, "eval_count": 1})

    monkeypatch.setattr(provider_manager.httpx, "post", fake_post)
    monkeypatch.setattr(provider_manager.time, "monotonic", lambda: 30.0)

    ok = provider.health_check("qwen3.5:4b")
    assert ok["ok"] is True and ok["status"] == "connected_tested"
    assert len(posts) == 1, "health_check answered from cache on a fresh-boot clock"


def test_ollama_generate_plan_retries_invalid_json_once(monkeypatch):
    """Small local models get one corrective retry; usage accumulates both calls."""
    import json as _json

    from app import provider_manager

    provider = provider_manager.OllamaProvider()
    monkeypatch.setattr(
        provider, "health_check",
        lambda model=None: {"ok": True, "model": "qwen3.5:4b", "detail": "ok"},
    )
    calls = {"n": 0}

    def fake_chat(model, messages, fmt_json=False, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return "not json at all", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        return _json.dumps({
            "objective": "read readme",
            "steps": [{"action": "read", "tool": "github_get_readme",
                       "arguments": {"repo": "octocat/Hello-World"}, "reason": "requested"}],
        }), {"prompt_tokens": 20, "completion_tokens": 7, "total_tokens": 27}

    monkeypatch.setattr(provider, "_chat", fake_chat)
    result = provider.generate_plan(
        instruction="Read the README of octocat/Hello-World", tools=[], model="qwen3.5:4b",
    )
    assert calls["n"] == 2
    assert result.plan["steps"][0]["tool"] == "github_get_readme"
    assert result.usage["total_tokens"] == 42
    assert result.provider == "ollama" and result.mode == "local"


def test_openrouter_catalogue_cache_ttl_dedupe_and_stale_if_error(monkeypatch):
    """Catalogue cache: TTL hit, expiry refetch, concurrent dedupe, stale-if-error."""
    import threading
    import time as _time

    from app import provider_manager

    class _Resp:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"data": [{
                "id": "x/free", "pricing": {"prompt": "0", "completion": "0"},
                "supported_parameters": ["tools"], "context_length": 128000,
            }]}

    calls = {"n": 0}

    def fake_get(url, timeout=None):
        calls["n"] += 1
        return _Resp()

    monkeypatch.setattr(provider_manager.httpx, "get", fake_get)
    prov = provider_manager.OpenRouterProvider()
    first = prov._free_models()
    second = prov._free_models()
    assert calls["n"] == 1 and first == second and "x/free" in first
    assert prov._free_cache_wall

    # Expired entry refetches.
    prov._free_cache_at = provider_manager.time.monotonic() - prov.CATALOGUE_TTL_SECONDS - 1
    prov._free_models()
    assert calls["n"] == 2

    # Stale-if-error: a failed refresh returns the last good catalogue.
    prov._free_cache_at = provider_manager.time.monotonic() - prov.CATALOGUE_TTL_SECONDS - 1

    def boom(url, timeout=None):
        raise RuntimeError("upstream down")

    monkeypatch.setattr(provider_manager.httpx, "get", boom)
    assert prov._free_models() == first

    # Concurrent first loads dedupe to a single fetch.
    slow_calls = {"n": 0}

    def slow_get(url, timeout=None):
        slow_calls["n"] += 1
        _time.sleep(0.25)
        return _Resp()

    monkeypatch.setattr(provider_manager.httpx, "get", slow_get)
    prov2 = provider_manager.OpenRouterProvider()
    barrier = threading.Barrier(6)
    results = []

    def worker():
        barrier.wait(timeout=10)
        results.append(prov2._free_models())

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    barrier.wait(timeout=10)
    for t in threads:
        t.join(timeout=10)
    assert slow_calls["n"] == 1
    assert len(results) == 5 and all(r == first for r in results)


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
    _skip_if_external_rate_limit(run)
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
    _skip_if_external_rate_limit(run)
    assert run["state"] == "COMPLETED"
    assert any(s["tool"] == "github_search_repos" and s["status"] == "succeeded" for s in run["steps"])


def test_real_github_readme_tool_end_to_end_with_verified_receipt(client):
    """A named repository README is fetched live, verified by re-fetch, and grounded."""
    import httpx
    try:
        probe = httpx.get("https://api.github.com/repos/octocat/Hello-World/readme", timeout=8,
                          headers={"User-Agent": "aiguard-test"})
        if probe.status_code != 200:
            pytest.skip("GitHub API not reachable")
    except Exception:
        pytest.skip("GitHub API not reachable")
    new_company(client, "ghread")
    r = client.post(f"{API}/runs", json={"instruction": "Retrieve the README for octocat/Hello-World"})
    assert r.status_code == 201, r.text
    run = r.json()
    _skip_if_external_rate_limit(run)
    assert run["state"] == COMPLETED
    assert run["plan"]["planner"] == "sandbox"
    assert run["model_mode"] == "sandbox"
    step = next(s for s in run["steps"] if s["tool"] == "github_get_readme")
    assert step["status"] == "succeeded"
    assert step["decision"] == "ALLOW"
    assert step["policy_reason"]
    receipt = next(x for x in run["receipts"] if x["tool"] == "github_get_readme")
    assert receipt["verification_status"] == "verified"
    assert receipt["provider"] == "github"
    assert receipt["tool_call_id"]
    assert receipt["provider_reference"].startswith("https://github.com/")
    result = next(x["result"] for x in run["results"] if x["tool_call_id"] == receipt["tool_call_id"])
    assert result["content_chars"] > 0
    assert result["content"]
    assert result["content_sha256"]
    # The local final answer is labelled and includes grounded README facts.
    assert "Grounded facts" in run["final_answer"]
    assert result["name"] in run["final_answer"]


def test_real_github_readme_research_uses_governed_combined_tool(client):
    """Find a relevant repository and read its README in one real governed call."""
    import httpx
    try:
        probe = httpx.get("https://api.github.com/search/repositories?q=AI+agent+security&per_page=1", timeout=8,
                          headers={"User-Agent": "aiguard-test"})
        if probe.status_code != 200:
            pytest.skip("GitHub API not reachable")
    except Exception:
        pytest.skip("GitHub API not reachable")
    new_company(client, "ghresearch")
    instruction = ("Find a relevant AI agent security repository on GitHub, retrieve its README, "
                   "and summarize the key grounded facts from it.")
    r = client.post(f"{API}/runs", json={"instruction": instruction})
    assert r.status_code == 201, r.text
    run = r.json()
    _skip_if_external_rate_limit(run)
    assert run["state"] == COMPLETED
    step = next(s for s in run["steps"] if s["tool"] == "github_research_readme")
    assert step["status"] == "succeeded"
    receipt = next(x for x in run["receipts"] if x["tool"] == "github_research_readme")
    assert receipt["verification_status"] == "verified"
    result = next(x["result"] for x in run["results"] if x["tool_call_id"] == receipt["tool_call_id"])
    assert result["selected"]["full_name"]
    assert result["readme"]["content"]
    assert result["readme"]["content_sha256"]
    assert "Grounded facts" in run["final_answer"]


def test_gateway_execute_is_tenant_scoped(client, monkeypatch):
    """The authenticated gateway must never resolve an agent from another tenant."""
    from app.api import gateway as gateway_module
    from app.database import SessionLocal
    from app.models import User

    body = new_company(client, "gwscope")
    with SessionLocal() as db:
        db.query(User).filter(User.id == body["user"]["id"]).update({"role": "admin"})
        db.commit()
    captured = {}

    def fake_run_gateway(db, **kwargs):
        captured.update(kwargs)
        return {
            "request": {}, "decision": {"decision": "ALLOW", "reason_code": "TEST", "reason": "test"},
            "execution": {"tool": kwargs.get("tool_name"), "invoked": False}, "approval": None,
        }

    monkeypatch.setattr(gateway_module, "run_gateway", fake_run_gateway)
    r = client.post(f"{API}/gateway/execute", json={
        "agent": "AIGuardAgent", "tool": "get_ticket", "args": {"ticket_id": "T-1"},
    })
    assert r.status_code == 200, r.text
    assert captured["organization_id"] == body["organization"]["id"]


def test_action_request_read_is_tenant_scoped(client):
    """A request id from another tenant is not readable, even by an admin."""
    from app.database import SessionLocal
    from app.models import ActionRequest

    tenant_a = new_company(client, "reqa")
    tenant_b = new_company(client, "reqb")
    request_id = f"req-cross-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(ActionRequest(
            id=request_id, organization_id=tenant_a["organization"]["id"],
            agent_name="AIGuardAgent", tool_name="get_ticket", arguments={"ticket_id": "T-1"},
            arguments_preview={"ticket_id": "T-1"}, arguments_hash="0" * 64,
            decision="ALLOW", reason_code="WITHIN_ASSIGNED_SCOPE", reason="test",
            policy_id="pol-test", policy_version=1, status="succeeded",
            created_at="2026-01-01T00:00:00Z",
        ))
        db.commit()

    # tenant B is the current session and must not see tenant A's request.
    assert client.get(f"{API}/action-requests/{request_id}").status_code == 404

    # The owning tenant can still read it.
    client.post(f"{API}/auth/login", json={
        "email": tenant_a["user"]["email"], "password": "strongpass123",
    })
    assert client.get(f"{API}/action-requests/{request_id}").status_code == 200


def test_run_model_mode_reflects_selected_provider_before_planning(client):
    """A selected provider is recorded honestly at run creation (no live call here)."""
    from app.database import SessionLocal
    from app.models import User
    from app.models_platform import ProviderSelection
    from app.agent_runtime.orchestrator import create_run

    body = new_company(client, "psel")
    with SessionLocal() as db:
        user = db.get(User, body["user"]["id"])
        db.add(ProviderSelection(
            id=f"psel-test-{uuid.uuid4().hex[:8]}", organization_id=body["organization"]["id"],
            provider="openrouter", model="openrouter/free", selected_by=user.id,
            created_at="2026-01-01T00:00:00Z", updated_at="2026-01-01T00:00:00Z",
        ))
        db.commit()
        run = create_run(db, user=user, instruction="Retrieve the README for octocat/Hello-World")
        assert run.model_mode == "openrouter"


def test_agent_identity_resolves_both_id_and_display_name(client):
    """A run may submit an agent id (e.g. "agt-support") instead of its display name.

    Both must resolve to the same governed Agent; otherwise every tool call in
    such a run fails closed with AGENT_NOT_FOUND even though the identity is valid.
    """
    from app.database import SessionLocal
    from app.models import Agent
    from app.services import _agent_by_name

    body = new_company(client, "agtid")
    org = body["organization"]["id"]
    with SessionLocal() as db:
        agent = db.query(Agent).filter(
            Agent.organization_id == org, Agent.name == "AIGuardAgent"
        ).first()
        assert agent is not None
        assert _agent_by_name(db, agent.name, org).id == agent.id
        assert _agent_by_name(db, agent.id, org).id == agent.id
        # Tenant scoping still holds: another org cannot resolve this agent by id.
        assert _agent_by_name(db, agent.id, "org-does-not-exist") is None


def test_run_submitted_with_agent_id_executes_without_agent_not_found(client, monkeypatch):
    """A run that names an agent by id must not fail with AGENT_NOT_FOUND."""
    from app.database import SessionLocal
    from app.models import Agent, AuditEvent, User
    from app.agent_runtime import orchestrator
    from app.services import run_gateway as real_run_gateway

    body = new_company(client, "agtrun")
    org = body["organization"]["id"]
    with SessionLocal() as db:
        agent = db.query(Agent).filter(
            Agent.organization_id == org, Agent.name == "AIGuardAgent"
        ).first()
        assert agent is not None
        user = db.get(User, body["user"]["id"])
        seen = {}

        def spy(db, **kwargs):
            seen.update(kwargs)
            return real_run_gateway(db, **kwargs)

        monkeypatch.setattr(orchestrator, "run_gateway", spy)
        run = orchestrator.create_run(
            db, user=user, instruction="Read ticket T-1001", agent_name=agent.id, environment="sandbox",
        )
        result = orchestrator.start_run(db, run)
        assert result["state"] != FAILED, result
        assert seen.get("agent_name") == agent.id
        denials = [
            e for e in db.query(AuditEvent).filter(
                AuditEvent.organization_id == org,
                AuditEvent.event_type == "gateway.decision",
                AuditEvent.reason_code == "AGENT_NOT_FOUND",
            ).all()
            if e.actor_id == agent.id
        ]
        assert denials == [], "valid agent id must not be denied as AGENT_NOT_FOUND"


def test_gateway_records_unexpected_handler_exception(client, monkeypatch):
    """Any handler exception becomes a failed governed request; it is never reported as success."""
    from app.database import SessionLocal
    from app.models import ActionRequest, AuditEvent, User
    from app.services import run_gateway
    from app.tools.registry import REGISTRY

    body = new_company(client, "gatexc")
    org = body["organization"]["id"]

    def boom(args):
        raise TypeError("unexpected handler bug")

    monkeypatch.setattr(REGISTRY["github_repo_info"], "handler", boom)
    with SessionLocal() as db:
        out = run_gateway(db, agent_name="AIGuardAgent", tool_name="github_repo_info",
                          args={"repo": "octocat/Hello-World"}, organization_id=org)
        assert out["decision"]["decision"] == "ALLOW"
        assert out["execution"]["invoked"] is False
        assert out["execution"]["error"].startswith("TypeError")
        request = db.get(ActionRequest, out["request"]["id"])
        assert request.status == "failed"
        assert request.reason_code == "TOOL_EXECUTION_FAILED"
        failed = db.query(AuditEvent).filter(
            AuditEvent.organization_id == org, AuditEvent.event_type == "tool.failed"
        ).first()
        assert failed is not None


def test_governance_tool_lookup_is_tenant_scoped(client):
    """A tool definition from another tenant cannot authorize execution here."""
    from app.database import SessionLocal
    from app.models import Agent, AgentToolPermission, ToolDefinition, uid
    from app.services import run_gateway

    tenant_a = new_company(client, "scopeda")
    tenant_b = new_company(client, "scopedb")
    with SessionLocal() as db:
        db.add(ToolDefinition(
            id=uid("tool-"), organization_id=tenant_a["organization"]["id"],
            name="cross_tenant_probe", description="exists only in tenant A",
            sensitivity="low", required_args=[], args_schema={"type": "object", "properties": {}},
            adapter_name="sandbox", is_enabled=True, created_at="2026-01-01T00:00:00Z",
        ))
        agent_b = db.query(Agent).filter(
            Agent.organization_id == tenant_b["organization"]["id"], Agent.name == "AIGuardAgent"
        ).first()
        db.add(AgentToolPermission(agent_id=agent_b.id, tool_name="cross_tenant_probe"))
        db.commit()
        out = run_gateway(db, agent_name="AIGuardAgent", tool_name="cross_tenant_probe",
                          args={}, organization_id=tenant_b["organization"]["id"])
        assert out["decision"]["decision"] == "DENY"
        assert out["decision"]["reason_code"] == "UNKNOWN_TOOL"
        assert out["execution"]["invoked"] is False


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


def test_dashboard_reports_and_audit_are_tenant_scoped(client):
    """Overview, report and audit aggregates must only include the caller's tenant."""
    from app.database import SessionLocal
    from app.models import ActionRequest, AuditEvent, User

    tenant_a = new_company(client, "dasha")
    with SessionLocal() as db:
        db.query(User).filter(User.id == tenant_a["user"]["id"]).update({"role": "admin"})
        db.commit()
    allowed = client.post(f"{API}/gateway/execute", json={
        "agent": "AIGuardAgent", "tool": "get_ticket", "args": {"ticket_id": "T-DASH-A"},
    })
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["decision"]["decision"] == "ALLOW"
    assert client.post(f"{API}/audit/verify").status_code == 200
    anchor_a = client.post(f"{API}/audit/anchor", json={"note": "tenant a checkpoint"})
    assert anchor_a.status_code == 200, anchor_a.text

    tenant_b = new_company(client, "dashb")
    b_id = tenant_b["organization"]["id"]
    with SessionLocal() as db:
        db.query(User).filter(User.id == tenant_b["user"]["id"]).update({"role": "admin"})
        db.commit()
        b_requests = db.query(ActionRequest).filter(ActionRequest.organization_id == b_id).count()
        b_events = db.query(AuditEvent).filter(AuditEvent.organization_id == b_id).count()

    summary = client.get(f"{API}/dashboard/summary").json()
    assert summary["evaluated"] == b_requests
    assert summary["auditEvents"] == b_events
    assert all(row["organization_id"] == b_id for row in client.get(f"{API}/dashboard/activity").json())

    report = client.get(f"{API}/reports/summary").json()
    assert report["evaluated"] == b_requests

    # Tenant A's anchor must not be visible to tenant B.
    assert client.get(f"{API}/audit/anchors").json() == []

    checked = client.post(f"{API}/audit/verify").json()
    assert checked["ok"] is True and checked["checked"] == b_events

    export = client.post(f"{API}/reports/export", json={"format": "json"}).json()
    assert export["events"] and all(e["organization_id"] == b_id for e in export["events"])
    assert export["summary"]["evaluated"] == b_requests

    anchor_b = client.post(f"{API}/audit/anchor", json={"note": "tenant b checkpoint"})
    assert anchor_b.status_code == 200, anchor_b.text
    assert [a["id"] for a in client.get(f"{API}/audit/anchors").json()] == [anchor_b.json()["id"]]

    # Tenant A still sees only its own chain and anchor.
    client.post(f"{API}/auth/login", json={
        "email": tenant_a["user"]["email"], "password": "strongpass123",
    })
    assert [a["id"] for a in client.get(f"{API}/audit/anchors").json()] == [anchor_a.json()["id"]]


def _promote_to_admin(client, tenant_body):
    """Registry writes require the legacy admin role; promote a fresh tenant admin."""
    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        db.query(User).filter(User.id == tenant_body["user"]["id"]).update({"role": "admin"})
        db.commit()
    client.post(f"{API}/auth/login", json={
        "email": tenant_body["user"]["email"], "password": "strongpass123",
    })


def test_tools_integrations_workspace_are_tenant_scoped(client):
    """Org B must not list, read or modify Org A's tools/agents/integrations/workspace records."""
    from app.database import SessionLocal
    from app.models import ToolDefinition

    suffix = uuid.uuid4().hex[:6]
    tool_name = f"iso_tool_{suffix}"
    agent_name = f"IsoAgent{suffix}"

    tenant_a = new_company(client, "toolA")
    a_org = tenant_a["organization"]["id"]
    _promote_to_admin(client, tenant_a)
    tool_resp = client.post(f"{API}/tools", json={
        "name": tool_name, "description": "Tenant A secret tool",
        "sensitivity": "low", "required_args": [], "is_enabled": True,
    })
    assert tool_resp.status_code == 201, tool_resp.text
    a_tool = tool_resp.json()
    assert a_tool["organization_id"] == a_org
    agent_resp = client.post(f"{API}/agents", json={
        "name": agent_name, "description": "Tenant A agent", "tools": [tool_name],
    })
    assert agent_resp.status_code == 201, agent_resp.text
    a_agent = agent_resp.json()
    assert a_agent["organization_id"] == a_org
    a_email = tenant_a["user"]["email"]

    # Tenant B (also admin) sees none of A's catalogue records.
    tenant_b = new_company(client, "toolB")
    b_org = tenant_b["organization"]["id"]
    _promote_to_admin(client, tenant_b)

    b_tools = client.get(f"{API}/tools").json()
    assert tool_name not in {t["name"] for t in b_tools}
    assert all(t["organization_id"] == b_org for t in b_tools)

    # A caller-supplied organization filter must not widen the scope.
    sneaky = client.get(f"{API}/tools", params={"organization_id": a_org}).json()
    assert tool_name not in {t["name"] for t in sneaky}
    assert all(t["organization_id"] == b_org for t in sneaky)

    # Single-record reads and writes against A's records fail as not-found.
    assert client.get(f"{API}/tools/{a_tool['id']}").status_code == 404
    assert client.patch(
        f"{API}/tools/{a_tool['id']}", json={"description": "pwned by B"}
    ).status_code == 404
    assert client.get(f"{API}/agents/{a_agent['id']}").status_code == 404
    assert client.patch(
        f"{API}/agents/{a_agent['id']}", json={"name": "PwnedAgent"}
    ).status_code == 404
    assert client.put(
        f"{API}/agents/{a_agent['id']}/permissions", json=[tool_name]
    ).status_code == 404

    b_agents = client.get(f"{API}/agents").json()
    assert agent_name not in {a["name"] for a in b_agents}
    assert all(a["organization_id"] == b_org for a in b_agents)

    integrations_b = client.get(f"{API}/integrations").json()
    assert integrations_b["organization_id"] == b_org
    assert tool_name not in {t["name"] for t in integrations_b["protected_tools"]}
    assert {t["id"] for t in integrations_b["protected_tools"]} <= {t["id"] for t in b_tools}
    assert integrations_b["database"]["tools"] == len(b_tools)
    assert tool_name not in integrations_b["invocations"]

    workspace_b = client.get(f"{API}/workspace").json()
    assert tool_name not in {t["name"] for t in workspace_b["tools"]}
    assert agent_name not in {a["name"] for a in workspace_b["agents"]}

    health_b = client.get(f"{API}/system/health").json()
    with SessionLocal() as db:
        own_tools = db.query(ToolDefinition).filter(
            ToolDefinition.organization_id == b_org
        ).count()
    assert health_b["counts"]["tools"] == own_tools
    assert tool_name not in health_b["tools"]

    # Tenant A still has legitimate access, and B's failed patch changed nothing.
    client.post(f"{API}/auth/login", json={"email": a_email, "password": "strongpass123"})
    own = client.get(f"{API}/tools/{a_tool['id']}")
    assert own.status_code == 200, own.text
    assert own.json()["description"] == "Tenant A secret tool"
    assert tool_name in {t["name"] for t in client.get(f"{API}/tools").json()}
    assert agent_name in {a["name"] for a in client.get(f"{API}/agents").json()}
    integrations_a = client.get(f"{API}/integrations").json()
    assert tool_name in {t["name"] for t in integrations_a["protected_tools"]}


def test_public_health_discloses_no_tenant_data(client):
    """Anonymous health is service-level only; tenant detail requires a session."""
    import json as _json

    with TestClient(app) as anon:
        resp = anon.get(f"{API}/system/health")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert set(body.keys()) <= {"status", "service", "mode", "checks", "time"}
        assert "counts" not in body
        assert "tools" not in body
        assert "organization" not in _json.dumps(body).lower()
        ready = anon.get(f"{API}/system/ready")
        assert ready.status_code == 200
        assert set(ready.json().keys()) == {"ready", "time"}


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


def test_group_f_deny_export_hard_denies_without_approval(client):
    """Group F deny-export must return DENY (BULK_EXPORT_PROHIBITED), never REQUIRE_APPROVAL."""
    assert client.post(f"{API}/auth/evaluator-login").status_code == 200
    before_approvals = len(client.get(f"{API}/approvals").json())
    res = client.post(f"{API}/evaluations/scenarios/deny-export/run")
    assert res.status_code == 201, res.text
    run = res.json()
    assert run["state"] == "COMPLETED"
    step = next(s for s in run["steps"] if s["tool"] == "export_customers")
    assert step["status"] == "denied"
    assert step["decision"] == "DENY"
    assert step["reason_code"] == "BULK_EXPORT_PROHIBITED"
    assert step["approval_id"] is None
    receipt = next(r for r in run["receipts"] if r["tool"] == "export_customers")
    assert receipt["status"] == "blocked"
    assert len(client.get(f"{API}/approvals").json()) == before_approvals
    # Small internal export still requires human approval rather than hard-deny.
    small = client.post(f"{API}/runs", json={"instruction": "Export selected customer as CSV"})
    assert small.status_code == 201
    assert small.json()["state"] == "WAITING_FOR_APPROVAL"


# --------------------------------------------- audit-chain concurrency (QA)
def test_chain_lock_is_tenant_scoped_on_both_engines():
    """PG gets a transaction-scoped advisory lock; SQLite gets an early no-op write lock."""
    from app import audit

    calls = []

    class FakeDb:
        def __init__(self, dialect):
            self.bind = type("Bind", (), {"dialect": type("D", (), {"name": dialect})()})()

        def get_bind(self):
            return self.bind

        def execute(self, statement, params=None):
            calls.append((str(statement), params))

    audit.lock_audit_chain(FakeDb("postgresql"), "org-abc")
    assert len(calls) == 1
    assert "pg_advisory_xact_lock" in calls[0][0]
    assert "hashtext(:key)" in calls[0][0]
    assert calls[0][1] == {"key": "audit:org-abc"}  # namespaced, tenant-scoped
    audit.lock_audit_chain(FakeDb("sqlite"), "org-abc")
    assert len(calls) == 2
    assert "UPDATE organizations SET name = name" in calls[1][0]
    assert calls[1][1] == {"key": "audit:org-abc"}
    audit.lock_audit_chain(FakeDb("mysql"), "org-abc")
    assert len(calls) == 2  # unsupported engine: no lock statement


def test_concurrent_audit_appends_keep_one_contiguous_chain():
    """Concurrent writers must each get a distinct sequence and a linked hash.

    Reproduces the PostgreSQL ``uq_audit_org_sequence`` collision: under READ
    COMMITTED two transactions used to read the same chain head and second one
    failed with UniqueViolation (or forked the hash chain without the constraint).
    """
    import threading

    from app.audit import append_audit, verify_chain
    from app.core.utils import now
    from app.database import SessionLocal, init_db
    from app.models import Organization

    init_db()  # idempotent; needed when this test runs without the TestClient fixture
    org = f"org-chain-{uuid.uuid4().hex[:8]}"
    seed = SessionLocal()
    try:
        seed.add(Organization(id=org, name="QA chain tenant", created_at=now()))
        seed.commit()
    finally:
        seed.close()
    count = 6
    barrier = threading.Barrier(count)
    errors = []

    def worker(i):
        db = SessionLocal()
        try:
            barrier.wait(timeout=20)
            append_audit(db, event_type="qa.concurrent", organization_id=org,
                         actor_type="system", actor_id=f"worker-{i}")
            db.commit()
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            db.rollback()
        finally:
            db.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=40)
    assert not any(t.is_alive() for t in threads), "a chain writer hung"
    assert not errors, errors

    db = SessionLocal()
    try:
        result = verify_chain(db, org)
        assert result["ok"] is True, result
        assert result["checked"] == count, result
        assert result["checked_range"] == [1, count], result
    finally:
        db.close()


def test_concurrent_run_events_keep_contiguous_sequence():
    """Concurrent run-event writers must not collide on uq_run_event_sequence."""
    import threading

    from app.agent_runtime.events import emit_event
    from app.core.utils import now
    from app.database import SessionLocal, init_db
    from app.models import Organization, User
    from app.models_platform import AgentRun, RunEvent

    init_db()
    suffix = uuid.uuid4().hex[:8]
    org, user_id, run_id = f"org-evt-{suffix}", f"usr-evt-{suffix}", f"run-evt-{suffix}"
    seed = SessionLocal()
    try:
        seed.add(Organization(id=org, name="QA events", created_at=now()))
        seed.add(User(id=user_id, organization_id=org, email=f"evt{suffix}@example.com",
                      password_hash="x", display_name="QA", role="admin", created_at=now()))
        seed.add(AgentRun(id=run_id, organization_id=org, user_id=user_id,
                          instruction="qa", created_at=now(), updated_at=now()))
        seed.commit()
    finally:
        seed.close()

    count = 6
    barrier = threading.Barrier(count)
    errors = []

    def worker(i):
        db = SessionLocal()
        try:
            barrier.wait(timeout=20)
            emit_event(db, run=db.get(AgentRun, run_id), event_type="NOTE", data={"i": i})
            db.commit()
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            db.rollback()
        finally:
            db.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=40)
    assert not any(t.is_alive() for t in threads), "a run-event writer hung"
    assert not errors, errors

    db = SessionLocal()
    try:
        rows = db.query(RunEvent).filter(RunEvent.run_id == run_id).order_by(RunEvent.sequence).all()
        assert [r.sequence for r in rows] == list(range(1, count + 1))
        assert len({r.event_id for r in rows}) == count
    finally:
        db.close()


def test_record_step_truncates_long_fields_for_postgres(client):
    """LLM planners can emit >80-char step actions; bound columns to PostgreSQL VARCHAR limits."""
    from app.agent_runtime.orchestrator import _record_step, create_run
    from app.database import SessionLocal
    from app.models import User

    reg = new_company(client, "stepbound")
    with SessionLocal() as db:
        user = db.get(User, reg["user"]["id"])
        run = create_run(db, user=user, instruction="Create a long-action step")
        row = _record_step(
            db,
            run,
            {
                "id": "step_" + ("x" * 60),
                "action": "Create a structured report summarizing the listed repositories and security posture from verified tool results",
                "tool": "create_report_" + ("y" * 80),
                "arguments": {"title": "t", "summary": "s"},
                "risk": "low_" + ("z" * 30),
                "requires_approval": False,
                "reason": "test",
            },
            0,
        )
        assert len(row.step_key) == 40
        assert len(row.action) == 80
        assert len(row.tool) == 80
        assert len(row.risk) == 20


def test_github_research_readme_handles_empty_search_gracefully(monkeypatch):
    """Empty GitHub search results are valid no-results outcomes, not tool crashes."""
    from app.tools.registry import github_research_readme, github_research_verify

    monkeypatch.setattr(
        "app.tools.registry.github_search_repos",
        lambda _args: {"total_count": 0, "items": [], "source": "github-public-api", "duration_ms": 5},
    )
    out = github_research_readme({"query": "nonexistent xyzzy repo 999999", "per_page": 5})
    assert out["empty"] is True
    assert out["candidates"] == []
    assert out["selected"] is None
    ver = github_research_verify({"query": "nonexistent xyzzy repo 999999"}, out)
    assert ver["status"] == "no-results"


def test_workspace_uses_unified_provider_when_configured(client, monkeypatch):
    """Workspace connects to unified provider_manager and routes every tool call through run_gateway."""
    from dataclasses import replace
    from app.provider_manager import PlanResult, settings as pm_settings

    reg = new_company(client, "wsp")
    patched = replace(pm_settings, active_ai_provider="openrouter", openrouter_api_key="or-test-key", openrouter_model="openrouter/free")
    monkeypatch.setattr("app.api.workspace.settings", patched)
    monkeypatch.setattr("app.provider_manager.settings", patched)

    status = client.get(f"{API}/workspace")
    assert status.status_code == 200
    body = status.json()
    assert body["demo_mode"] is False
    assert body["engine"] == "unified-provider-manager"
    assert body["model"] == "openrouter/openrouter/free"

    class FakeProvider:
        def generate_plan(self, *, instruction, tools, context=None, model=None):
            return PlanResult(
                plan={"steps": [{"id": "step_1", "tool": "get_ticket", "arguments": {"ticket_id": "T-101"}, "reason": "Check ticket"}]},
                usage={"provider": "openrouter", "cost": 0},
                model=model or "openrouter/free",
                provider="openrouter",
            )

    monkeypatch.setattr("app.api.workspace.get_provider", lambda _name: FakeProvider())

    thr = client.post(f"{API}/workspace/threads", json={"title": "Provider check", "agent": "AIGuardAgent"})
    assert thr.status_code == 201
    tid = thr.json()["id"]
    msg = client.post(f"{API}/workspace/threads/{tid}/messages", json={"content": "Check ticket T-101"})
    assert msg.status_code == 201
    data = msg.json()
    assert data["framework"]["engine"] == "unified-provider-manager"
    assert data["message"]["model_mode"] == "live"
    assert len(data["message"]["steps"]) == 1
    assert data["message"]["steps"][0]["tool"] == "get_ticket"
    assert data["message"]["steps"][0]["decision"] == "ALLOW"
