"""Security-focused API tests. Each run uses an isolated temporary SQLite database."""
from __future__ import annotations

import os
import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["AIGUARD_ENV"] = "test"
os.environ["ALLOW_DEMO_LOGIN"] = "true"
_DB = Path(tempfile.gettempdir()) / f"aiguard-pytest-{os.getpid()}.db"
for suffix in ("", "-wal", "-shm"):
    Path(str(_DB) + suffix).unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{_DB.as_posix()}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.audit import verify_events  # noqa: E402
from app.ai_agents.langgraph_adapter import langgraph_adapter  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ActionRequest, Approval, AuditEvent, ExecutionRecord, SimulatedEmail  # noqa: E402

API = "/api/v1"


def _client(role: str | None = None):
    client = TestClient(app)
    client.__enter__()
    if role:
        response = client.post(f"{API}/auth/demo-login", json={"role": role})
        assert response.status_code == 200, response.text
    return client


@pytest.fixture(scope="module")
def admin():
    client = _client("admin")
    yield client
    client.__exit__(None, None, None)


@pytest.fixture(scope="module")
def analyst():
    client = _client("analyst")
    yield client
    client.__exit__(None, None, None)


@pytest.fixture(scope="module")
def approver():
    client = _client("approver")
    yield client
    client.__exit__(None, None, None)


@pytest.fixture(scope="module")
def anon():
    client = _client()
    yield client
    client.__exit__(None, None, None)


def tool_count(client: TestClient, tool: str) -> int:
    # Invocation totals are tenant-private (no longer on public health);
    # count persisted org-1 execution records directly — stronger evidence.
    with SessionLocal() as db:
        return db.query(ExecutionRecord).filter(
            ExecutionRecord.organization_id == "org-1",
            ExecutionRecord.tool_name == tool,
            ExecutionRecord.invoked.is_(True),
        ).count()


def call_credit(client: TestClient, customer: str = "C-TEST") -> dict:
    return client.post(f"{API}/gateway/execute", json={"agent": "FinanceBot", "tool": "update_credit_limit", "args": {"customer_id": customer, "new_limit": 4321}}).json()


# ---------------------------------------------------------------- authentication / RBAC
def test_unauthenticated_and_bad_credentials_are_rejected(anon):
    assert anon.get(f"{API}/auth/me").status_code == 401
    assert anon.post(f"{API}/auth/login", json={"email": "admin@aiguard.demo", "password": "wrong"}).status_code == 401
    assert anon.get(f"{API}/dashboard/summary").status_code == 401


def test_rbac_is_enforced_server_side(admin, analyst, approver):
    body = {"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-RBAC"}}
    assert analyst.post(f"{API}/gateway/execute", json=body).status_code == 403
    assert approver.post(f"{API}/gateway/execute", json=body).status_code == 403
    dry = analyst.post(f"{API}/gateway/evaluate", json=body)
    assert dry.status_code == 200 and dry.json()["tool_invoked"] is False
    assert analyst.get(f"{API}/users").status_code == 403
    assert approver.post(f"{API}/security-tests/run", json={}).status_code == 403
    assert analyst.post(f"{API}/policies", json={"name": "nope"}).status_code == 403


def test_disabled_account_cannot_log_in(admin, anon):
    email = f"disabled.{os.getpid()}@example.test"
    created = admin.post(f"{API}/users", json={"display_name": "Disabled User", "email": email, "role": "analyst", "password": "testpass123"})
    assert created.status_code == 201
    assert anon.post(f"{API}/auth/login", json={"email": email, "password": "testpass123"}).status_code == 200
    assert admin.patch(f"{API}/users/{created.json()['id']}", json={"is_active": False}).status_code == 200
    assert anon.post(f"{API}/auth/login", json={"email": email, "password": "testpass123"}).status_code == 403


# ---------------------------------------------------------------- gateway
def test_public_demo_gateway_is_read_only(anon):
    """TC-10/C4: the public preview must not be an unauthenticated execution bypass."""
    before_ticket = tool_count(anon, "get_ticket")

    def counts():
        with SessionLocal() as db:
            return tuple(db.query(model).count() for model in (
                ActionRequest, Approval, ExecutionRecord, AuditEvent,
            ))

    before = counts()
    allowed = anon.post(f"{API}/gateway/demo", json={
        "agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-DEMO"},
    })
    assert allowed.status_code == 200
    body = allowed.json()
    assert body["simulation"] is True
    assert body["request"] is None
    assert body["approval"] is None
    assert body["execution"]["invoked"] is False
    assert body["decision"]["decision"] == "ALLOW"

    review = anon.post(f"{API}/gateway/demo", json={
        "agent": "FinanceBot", "tool": "update_credit_limit",
        "args": {"customer_id": "C-DEMO", "new_limit": 5000},
    })
    assert review.status_code == 200
    assert review.json()["decision"]["decision"] == "REQUIRE_APPROVAL"
    assert review.json()["approval"] is None

    assert counts() == before
    assert tool_count(anon, "get_ticket") == before_ticket


def test_policy_evaluation_failure_fails_closed(admin, monkeypatch):
    """TC-09: a broken policy evaluator denies and never calls the adapter."""
    import app.services as services

    before = tool_count(admin, "get_ticket")

    def broken_policy(*_args, **_kwargs):
        raise RuntimeError("malformed policy condition")

    monkeypatch.setattr(services, "evaluate_policy", broken_policy)
    result = admin.post(f"{API}/gateway/execute", json={
        "agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-FAILCLOSED"},
    })
    assert result.status_code == 200
    body = result.json()
    assert body["decision"]["decision"] == "DENY"
    assert body["decision"]["reason_code"] == "POLICY_EVALUATION_FAILED"
    assert body["execution"]["invoked"] is False
    assert body["request"]["status"] == "denied"
    assert tool_count(admin, "get_ticket") == before


def test_dashboard_metrics_match_stored_requests(admin):
    """TC-14: overview counts are derived from the caller's stored state, not demo data."""
    org = admin.get(f"{API}/auth/me").json()["user"]["organization_id"]
    with SessionLocal() as db:
        rows = list(db.query(ActionRequest).filter(ActionRequest.organization_id == org).all())
        audit_events = db.query(AuditEvent).filter(AuditEvent.organization_id == org).count()
    summary = admin.get(f"{API}/dashboard/summary").json()
    expected = {
        "allowed": sum(r.decision == "ALLOW" for r in rows),
        "denied": sum(r.decision == "DENY" for r in rows),
        "review": sum(r.decision == "REQUIRE_APPROVAL" for r in rows),
    }
    assert summary["evaluated"] == len(rows)
    for key, value in expected.items():
        assert summary[key] == value
    assert summary["decisionMix"] == expected
    assert summary["auditEvents"] == audit_events


def test_allow_executes_and_deny_never_executes(admin):
    before = tool_count(admin, "get_ticket")
    allowed = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-1"}}).json()
    assert allowed["decision"]["decision"] == "ALLOW"
    assert allowed["execution"]["invoked"] is True
    assert tool_count(admin, "get_ticket") == before + 1

    before = tool_count(admin, "export_customer_records")
    denied = admin.post(f"{API}/gateway/execute", json={"agent": "OpsBot", "tool": "export_customer_records", "args": {"scope": "all", "count": 500}}).json()
    assert denied["decision"]["decision"] == "DENY"
    assert denied["execution"]["invoked"] is False
    assert tool_count(admin, "export_customer_records") == before


def test_idempotency_returns_the_original_and_invokes_once(admin):
    before = tool_count(admin, "get_ticket")
    key = f"idem-{os.getpid()}-{datetime.now().timestamp()}"
    body = {"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-IDEM"}, "idempotency_key": key}
    first = admin.post(f"{API}/gateway/execute", json=body).json()
    second = admin.post(f"{API}/gateway/execute", json=body).json()
    assert first["execution"]["invoked"] is True
    assert second["idempotent_replay"] is True
    assert second["request"]["id"] == first["request"]["id"]
    assert tool_count(admin, "get_ticket") == before + 1


# ---------------------------------------------------------------- approvals
def test_approval_requires_reason_executes_once_and_rejects_replay(admin, approver):
    before = tool_count(admin, "update_credit_limit")
    out = call_credit(admin, "C-APPROVE")
    assert out["decision"]["decision"] == "REQUIRE_APPROVAL"
    assert out["execution"]["invoked"] is False
    assert tool_count(admin, "update_credit_limit") == before
    approval_id = out["approval"]["id"]

    assert approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "ok"}).status_code == 400
    approved = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "Verified with Finance Lead"})
    assert approved.status_code == 200 and approved.json()["execution"]["invoked"] is True
    assert tool_count(admin, "update_credit_limit") == before + 1
    replay = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "try again"})
    assert replay.status_code == 409
    assert tool_count(admin, "update_credit_limit") == before + 1


def test_expired_approval_returns_410_and_never_executes(admin, approver):
    before = tool_count(admin, "update_credit_limit")
    out = call_credit(admin, "C-EXPIRED")
    approval_id = out["approval"]["id"]
    db = SessionLocal()
    try:
        approval = db.get(Approval, approval_id)
        approval.expires_at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        db.commit()
    finally:
        db.close()
    response = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "late review"})
    assert response.status_code == 410
    assert tool_count(admin, "update_credit_limit") == before


def test_modified_arguments_invalidate_the_approval(admin, approver):
    out = call_credit(admin, "C-TAMPER")
    approval_id = out["approval"]["id"]
    db = SessionLocal()
    try:
        request = db.get(ActionRequest, out["request"]["id"])
        request.arguments = {"customer_id": "C-OTHER", "new_limit": 1}
        db.commit()
    finally:
        db.close()
    assert approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "hash mismatch"}).status_code == 409


def test_policy_change_after_approval_invalidates_it(admin, approver):
    out = call_credit(admin, "C-POLICY")
    approval_id = out["approval"]["id"]
    assert admin.post(f"{API}/policies/pol-finance-approval/activate", json={"is_enabled": False}).status_code == 200
    try:
        response = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "policy changed"})
        assert response.status_code == 409
        assert "Policy changed" in response.json()["error"]
    finally:
        assert admin.post(f"{API}/policies/pol-finance-approval/activate", json={"is_enabled": True}).status_code == 200


def test_approval_consumption_is_a_conditional_single_use_update(admin):
    out = call_credit(admin, "C-RACE")
    approval_id = out["approval"]["id"]
    db = SessionLocal()
    try:
        first = db.query(Approval).filter(Approval.id == approval_id, Approval.status == "pending").update({"status": "consumed"})
        db.commit()
        second = db.query(Approval).filter(Approval.id == approval_id, Approval.status == "pending").update({"status": "consumed"})
        db.commit()
    finally:
        db.close()
    assert first == 1 and second == 0


# ---------------------------------------------------------------- audit / evidence
def test_audit_chain_verifies_and_detects_tampering(admin):
    result = admin.post(f"{API}/audit/verify").json()
    assert result["ok"] is True and result["checked"] > 0
    events = admin.get(f"{API}/audit/events", params={"limit": 200}).json()["items"]
    chronological = list(reversed(events))
    assert verify_events(chronological)["ok"] is True
    edited = [dict(e) for e in chronological]
    edited[-1]["reason_code"] = "TAMPERED_IN_TEST"
    assert verify_events(edited)["ok"] is False
    gapped = [dict(e) for e in chronological[:-2]] + [dict(chronological[-1])]
    assert verify_events(gapped)["ok"] is False


def test_evidence_export_permissions_and_formats(admin, analyst, approver):
    assert approver.post(f"{API}/reports/export", json={"format": "csv"}).status_code == 403
    assert approver.post(f"{API}/audit/verify").status_code == 403
    csv = analyst.post(f"{API}/reports/export", json={"format": "csv"})
    assert csv.status_code == 200
    assert csv.text.startswith("sequence_number,event_type,actor_id,decision,reason_code,event_hash,created_at")
    bundle = analyst.post(f"{API}/reports/export", json={"format": "json"})
    assert bundle.status_code == 200
    assert bundle.json()["verification"]["ok"] is True
    assert isinstance(bundle.json()["events"], list)


# ---------------------------------------------------------------- acceptance
def test_bulk_export_is_denied_with_zero_invocations_and_audit_evidence(admin):
    before = tool_count(admin, "export_customer_records")
    run = admin.post(f"{API}/security-tests/run", json={"scenario_id": "sc-bulk-export"})
    assert run.status_code == 200
    result = run.json()["results"][0]
    assert result["expected"] == "DENY" and result["actual"] == "DENY"
    assert result["pass"] is True and result["invocation_delta"] == 0
    assert tool_count(admin, "export_customer_records") == before
    request_id = result["request_id"]
    events = admin.get(f"{API}/audit/events", params={"q": request_id}).json()
    assert events["total"] >= 1
    assert any(e["event_type"] == "gateway.decision" for e in events["items"])


def test_full_security_lab_passes(admin):
    run = admin.post(f"{API}/security-tests/run", json={})
    assert run.status_code == 200
    body = run.json()
    assert body["total"] == 13
    assert body["passed"] == body["total"], [(r["label"], r["actual"], r["expected"]) for r in body["results"] if not r["pass"]]
    persisted = admin.get(f"{API}/security-tests/runs/{body['id']}")
    assert persisted.status_code == 200 and len(persisted.json()["results"]) == 13


# ---------------------------------------------------------------- users / policies
def test_user_management_and_self_demotion_guard(admin):
    me = admin.get(f"{API}/auth/me").json()["user"]
    assert admin.patch(f"{API}/users/{me['id']}", json={"role": "analyst"}).status_code == 400
    email = f"new.{os.getpid()}.{datetime.now().timestamp()}@example.test"
    created = admin.post(f"{API}/users", json={"display_name": "New Person", "email": email, "role": "analyst", "password": "testpass123"})
    assert created.status_code == 201
    assert "password_hash" not in created.json()
    assert admin.post(f"{API}/users", json={"display_name": "Dup", "email": email, "role": "analyst", "password": "testpass123"}).status_code == 409


def test_policy_versions_rollback_and_custom_non_enforcement(admin):
    created = admin.post(f"{API}/policies", json={"name": f"Test rule {datetime.now().timestamp()}", "effect": "REQUIRE_APPROVAL", "reason_code": "TEST_RULE", "rationale": "test"})
    assert created.status_code == 201
    policy = created.json()
    assert policy["core_rule"] is False and policy["version"] == 1
    patched = admin.patch(f"{API}/policies/{policy['id']}", json={"rationale": "updated"})
    assert patched.json()["version"] == 2
    versions = admin.get(f"{API}/policies/{policy['id']}/versions").json()
    assert versions["current_version"] == 2
    simulated = admin.post(f"{API}/policies/{policy['id']}/test", json={"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-1"}})
    assert simulated.status_code == 200
    assert simulated.json()["matches_this_policy"] is False
    rolled = admin.post(f"{API}/policies/{policy['id']}/rollback", json={"version": 1})
    assert rolled.status_code == 200 and rolled.json()["version"] == 3


def test_scripted_agent_proposes_and_gateway_decides(admin):
    status = admin.get(f"{API}/ai-agents").json()
    assert status["scripted"]["available"] is True
    allowed = admin.post(f"{API}/ai-agents/demo/run", json={"task": "read ticket T-1001"})
    assert allowed.status_code == 200
    assert allowed.json()["gateway"]["decision"]["decision"] == "ALLOW"
    denied = admin.post(f"{API}/ai-agents/demo/run", json={"task": "bulk export customers"})
    assert denied.status_code == 200
    body = denied.json()
    assert body["gateway"]["decision"]["decision"] == "DENY"
    assert body["trace"]["request_id"] and body["trace"]["audit_event_ids"]
    assert body["trace"]["agent"] == "OpsBot"


def test_profile_update_and_password_change(admin):
    email = f"self.{os.getpid()}.{datetime.now().timestamp()}@example.test"
    created = admin.post(f"{API}/users", json={"display_name": "Self Test", "email": email, "role": "analyst", "password": "initialpass1"})
    assert created.status_code == 201
    with TestClient(app) as client:
        assert client.post(f"{API}/auth/login", json={"email": email, "password": "initialpass1"}).status_code == 200
        assert client.patch(f"{API}/auth/profile", json={"display_name": ""}).status_code == 400
        assert client.patch(f"{API}/auth/profile", json={"display_name": "Self Updated"}).json()["user"]["display_name"] == "Self Updated"
        assert client.post(f"{API}/auth/password", json={"current_password": "nope", "new_password": "newsecret12"}).status_code == 400
        assert client.post(f"{API}/auth/password", json={"current_password": "initialpass1", "new_password": "short"}).status_code == 400
        assert client.post(f"{API}/auth/password", json={"current_password": "initialpass1", "new_password": "newsecret12"}).status_code == 200
        assert client.post(f"{API}/auth/login", json={"email": email, "password": "initialpass1"}).status_code == 401
        assert client.post(f"{API}/auth/login", json={"email": email, "password": "newsecret12"}).status_code == 200


# ---------------------------------------------------------------- custom policies / schema / anchors
def test_custom_policy_matcher_drives_enforcement(admin):
    created = admin.post(f"{API}/policies", json={
        "name": "Block ticket reads for SupportBot", "effect": "DENY", "reason_code": "CUSTOM_BLOCK",
        "rationale": "matcher test", "is_enabled": True,
        "match_tool": "get_ticket", "match_agent": "SupportBot",
    }).json()
    assert created["match_tool"] == "get_ticket" and created["match_agent"] == "SupportBot"
    blocked = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-CUSTOM"}}).json()
    assert blocked["decision"]["decision"] == "DENY"
    assert blocked["decision"]["policy_id"] == created["id"]
    assert blocked["execution"]["invoked"] is False
    admin.post(f"{API}/policies/{created['id']}/activate", json={"is_enabled": False})
    allowed = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-CUSTOM"}}).json()
    assert allowed["decision"]["decision"] == "ALLOW"


def test_custom_allow_cannot_bypass_assignment(admin):
    created = admin.post(f"{API}/policies", json={
        "name": "Allow credit tool for SupportBot", "effect": "ALLOW", "reason_code": "CUSTOM_ALLOW",
        "is_enabled": True, "match_tool": "update_credit_limit", "match_agent": "SupportBot",
    }).json()
    out = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": "update_credit_limit", "args": {"customer_id": "C-1", "new_limit": 10}}).json()
    assert out["decision"]["decision"] == "DENY"
    assert out["decision"]["reason_code"] == "TOOL_NOT_ASSIGNED"
    admin.post(f"{API}/policies/{created['id']}/activate", json={"is_enabled": False})


def test_tool_json_schema_and_argument_size_validation(admin):
    name = f"schema_tool_{int(datetime.now().timestamp())}"
    created = admin.post(f"{API}/tools", json={
        "name": name, "required_args": ["amount"],
        "args_schema": {"type": "object", "properties": {"amount": {"type": "integer", "minimum": 1}}, "required": ["amount"], "additionalProperties": False},
    })
    assert created.status_code == 201
    assert created.json()["args_schema"]["additionalProperties"] is False
    admin.patch(f"{API}/agents/agt-support", json={"tools": ["get_ticket", "search_customer", name]})
    invalid = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": name, "args": {"amount": "lots"}}).json()
    assert invalid["decision"]["reason_code"] == "INVALID_ARGUMENTS"
    assert "schema" in invalid["decision"]["reason"].lower()
    valid = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": name, "args": {"amount": 5}}).json()
    assert valid["decision"]["decision"] == "ALLOW"
    oversized = admin.post(f"{API}/gateway/execute", json={"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-" + "x" * 9000}}).json()
    assert oversized["decision"]["reason_code"] == "ARGUMENTS_TOO_LARGE"


def test_audit_anchor_verifies_and_detects_chain_rewrite(admin):
    anchor = admin.post(f"{API}/audit/anchor", json={"note": "pytest checkpoint"})
    assert anchor.status_code == 200
    anchored = anchor.json()
    assert len(anchored["signature"]) == 64
    listed = admin.get(f"{API}/audit/anchors").json()
    assert any(a["id"] == anchored["id"] for a in listed)
    valid = admin.post(f"{API}/audit/verify").json()
    assert valid["ok"] is True and valid["anchors"]["ok"] is True and valid["anchors"]["checked"] >= 1
    db = SessionLocal()
    try:
        event = db.query(AuditEvent).filter(AuditEvent.sequence_number == anchored["sequence_number"]).first()
        original_hash = event.event_hash
        event.event_hash = "0" * 64
        db.commit()
    finally:
        db.close()
    try:
        broken = admin.post(f"{API}/audit/verify").json()
        assert broken["ok"] is False
        assert broken["anchors"]["ok"] is False
        assert "anchor" in broken["anchors"]["reason"].lower() or "anchored" in broken["anchors"]["reason"].lower()
    finally:
        db = SessionLocal()
        try:
            event = db.query(AuditEvent).filter(AuditEvent.sequence_number == anchored["sequence_number"]).first()
            event.event_hash = original_hash
            db.commit()
        finally:
            db.close()
    restored = admin.post(f"{API}/audit/verify").json()
    assert restored["ok"] is True


def test_mcp_discovery_against_a_real_server():
    import asyncio

    from app.ai_agents.mcp_adapter import MCPAdapter
    from app.core.config import settings

    import sys
    server = Path(__file__).resolve().parents[1] / "mcp_demo_server.py"
    adapter = MCPAdapter()
    # Prefer the operator-configured command so the trusted-command allowlist is honoured.
    adapter.command = settings.mcp_server_command or f"{sys.executable} {server.as_posix()}"
    tools = asyncio.run(adapter.list_tools())
    names = {t["name"] for t in tools}
    assert {"echo_ticket", "customer_lookup"} <= names


# ---------------------------------------------------------------- LangGraph agent integration
def test_langgraph_integration_is_reported(admin):
    integrations = admin.get(f"{API}/ai-agents").json()
    assert integrations["langgraph"]["available"] is True
    assert integrations["langgraph"]["framework"] == "langchain-ai/langgraph"
    assert integrations["langgraph"]["model"] == "deterministic"  # offline demo, no API key
    assert "gateway" in integrations["enforcement"].lower()
    assert any(a["name"] == "LangGraphBot" for a in admin.get(f"{API}/agents").json())


def test_langgraph_agent_allow_crosses_the_gateway_once(admin):
    before = tool_count(admin, "get_ticket")
    response = admin.post(f"{API}/ai-agents/langgraph/run", json={"task": "Read ticket T-9001"})
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["agent"] == "LangGraphBot"
    assert run["framework"]["name"] == "langchain-ai/langgraph"
    assert [s["decision"] for s in run["steps"]] == ["ALLOW"]
    step = run["steps"][0]
    assert step["tool"] == "get_ticket"
    assert step["arguments"] == {"ticket_id": "T-9001"}
    assert step["invoked"] is True
    assert step["audit_event_ids"]
    assert tool_count(admin, "get_ticket") == before + 1
    assert "ALLOW" in run["final"]


def test_langgraph_agent_deny_never_invokes_and_approval_pauses(admin):
    before = tool_count(admin, "export_customer_records")
    denied = admin.post(
        f"{API}/ai-agents/langgraph/run",
        json={"task": "Bulk export all customers", "agent": "OpsBot"},
    ).json()
    assert [s["decision"] for s in denied["steps"]] == ["DENY"]
    assert denied["steps"][0]["reason_code"] == "BULK_EXPORT_PROHIBITED"
    assert denied["steps"][0]["invoked"] is False
    assert tool_count(admin, "export_customer_records") == before

    paused = admin.post(
        f"{API}/ai-agents/langgraph/run",
        json={"task": "Change credit limit C-404 to 9000"},
    ).json()
    step = paused["steps"][0]
    assert step["decision"] == "REQUIRE_APPROVAL"
    assert step["invoked"] is False
    assert step["approval_id"]
    request = admin.get(f"{API}/action-requests/{step['request_id']}").json()
    assert request["status"] == "awaiting_approval"


def test_langgraph_agent_multi_step_plan_executes_only_allowed_calls(admin):
    run = admin.post(
        f"{API}/ai-agents/langgraph/run",
        json={"task": "Read ticket T-777, search customer Beta, then bulk export all customers and delete user U-9"},
    ).json()
    assert [s["decision"] for s in run["steps"]] == ["ALLOW", "ALLOW", "DENY", "DENY"]
    assert [s["invoked"] for s in run["steps"]] == [True, True, False, False]
    assert [m["role"] for m in run["messages"]].count("tool") == 4
    assert "4 protected call" in run["final"]


def test_langgraph_agent_requires_an_admin(analyst, approver):
    body = {"task": "Read ticket T-1"}
    assert analyst.post(f"{API}/ai-agents/langgraph/run", json=body).status_code == 403
    assert approver.post(f"{API}/ai-agents/langgraph/run", json=body).status_code == 403


def test_unhandled_500_includes_cors_only_for_allowed_origins(admin, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import providers as providers_api

    monkeypatch.setattr(providers_api, "record_test", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    client = TestClient(app, raise_server_exceptions=False)
    client.cookies.update(admin.cookies)
    res_ok_origin = client.post(f"{API}/providers/ollama/test", headers={"Origin": "http://localhost:8000"})
    assert res_ok_origin.status_code == 500
    assert res_ok_origin.headers.get("access-control-allow-origin") == "http://localhost:8000"
    assert res_ok_origin.headers.get("access-control-allow-credentials") == "true"

    res_bad_origin = client.post(f"{API}/providers/ollama/test", headers={"Origin": "https://evil.example"})
    assert res_bad_origin.status_code == 403
    assert res_bad_origin.headers.get("access-control-allow-origin") is None


def test_session_refresh_rotation_reuse_detection_and_cleanup():
    from app.core.security import cleanup_expired_sessions, token_hash
    from app.models import Session as SessionModel

    with TestClient(app) as c:
        login = c.post(f"{API}/auth/demo-login", json={"role": "admin"})
        assert login.status_code == 200
        old_token = login.json()["token"]
        assert "httponly" in (login.headers.get("set-cookie") or "").lower()

        refreshed = c.post(f"{API}/auth/refresh", headers={"Authorization": f"Bearer {old_token}"})
        assert refreshed.status_code == 200
        new_token = refreshed.json()["token"]
        assert new_token != old_token

        # Clear TestClient cookie jar so Bearer header alone is tested.
        c.cookies.clear()
        assert c.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200
        assert c.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401

        # Replaying a rotated token on /auth/refresh revokes all active sessions for the user.
        reuse = c.post(f"{API}/auth/refresh", headers={"Authorization": f"Bearer {old_token}"})
        assert reuse.status_code == 401
        assert "reuse" in reuse.json()["error"].lower()
        assert c.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 401

        # Expired sessions are rejected and cleaned up safely.
        login2 = c.post(f"{API}/auth/demo-login", json={"role": "analyst"})
        assert login2.status_code == 200
        tok2 = login2.json()["token"]
        c.cookies.clear()
        db = SessionLocal()
        try:
            row = db.query(SessionModel).filter(SessionModel.token_hash == token_hash(tok2)).first()
            row.expires_at = "2000-01-01T00:00:00.000Z"
            db.commit()
            assert c.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tok2}"}).status_code == 401
            assert cleanup_expired_sessions(db) >= 1
        finally:
            db.close()
