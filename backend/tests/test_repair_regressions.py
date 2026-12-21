"""Regression suite for the complete AIGuard repair (BUG 1–7 + memory + lab)."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ["AIGUARD_ENV"] = "test"
os.environ["ALLOW_DEMO_LOGIN"] = "true"
_DB = Path(tempfile.gettempdir()) / f"aiguard-pytest-repair-{os.getpid()}.db"
for suffix in ("", "-wal", "-shm"):
    Path(str(_DB) + suffix).unlink(missing_ok=True)
# Unconditional: other test modules may set DATABASE_URL first at collection
# time (test_api.py does). Sharing their database makes this suite depend on
# collection order and on another module's workspace history.
os.environ["DATABASE_URL"] = f"sqlite:///{_DB.as_posix()}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.ai_agents.gemini_adapter import GeminiError, parse_plan_response  # noqa: E402
from app.agent_runtime.plan_parser import PlanParseError, parse_plan_text  # noqa: E402
from app.audit import audit_snapshot, verify_chain  # noqa: E402
from app.core.utils import now  # noqa: E402
from app.crm import ensure_customers  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Approval, Policy, SandboxTransfer  # noqa: E402
from app.provider_manager import OpenRouterProvider, ProviderError  # noqa: E402
from app.sandbox import SANDBOX_LABEL  # noqa: E402

API = "/api/v1"


def _client(role: str):
    client = TestClient(app)
    client.__enter__()
    response = client.post(f"{API}/auth/demo-login", json={"role": role})
    assert response.status_code == 200, response.text
    return client


@pytest.fixture(scope="module")
def admin():
    client = _client("admin")
    yield client
    client.__exit__(None, None, None)


@pytest.fixture(scope="module")
def approver():
    client = _client("approver")
    yield client
    client.__exit__(None, None, None)


def _transfer_args(**overrides) -> dict:
    key = overrides.pop("key", None) or ("repair-test-" + str(id(overrides)) + "-" + str(len(overrides)))
    args = {
        "from_account": "DEMO-ACC-1001", "to_account": "DEMO-ACC-1002",
        "amount_paise": 125000, "currency": "INR",
        "idempotency_key": key,
        "reference": "Regression test sandbox transfer",
    }
    args.update(overrides)
    return args


def _gateway(client, agent, tool, args):
    return client.post(f"{API}/gateway/execute", json={"agent": agent, "tool": tool, "args": args})


def _ledger_count() -> int:
    with SessionLocal() as db:
        return db.query(SandboxTransfer).count()


# -------------------------------------------------------------- BUG 1: planner
def test_parser_extracts_fenced_json_and_normalises_aliases():
    text = (
        "Here is the plan you asked for:\n```json\n"
        '{"task":"check ticket","plan":[{"tool_name":"get_ticket","args":"{\\"ticket_id\\":\\"T-1001\\"}","description":"Read ticket"}]}'
        "\n```\nThanks!"
    )
    plan = parse_plan_response(text)
    assert plan["task"] == "check ticket"
    assert plan["steps"][0]["tool"] == "get_ticket"
    assert plan["steps"][0]["arguments"] == {"ticket_id": "T-1001"}
    assert plan["steps"][0]["id"] == "step_1"


@pytest.mark.parametrize("bad", [
    '{"steps":[{"tool":"get_ticket","arguments":"not-json"}]}',
    '{"steps":[{"tool":"get_ticket","arguments":[1,2]}]}',
    '{"steps":"not-an-array"}',
    "not json at all",
])
def test_parser_rejects_malformed_output(bad):
    with pytest.raises((GeminiError, PlanParseError)):
        parse_plan_response(bad)
    with pytest.raises(PlanParseError):
        parse_plan_text(bad)


def test_openrouter_bounded_repair_succeeds_and_profiles_latency(monkeypatch):
    provider = OpenRouterProvider()
    monkeypatch.setattr(provider, "_assert_free", lambda model: {"supports_tools": False})
    good = json.dumps({"objective": "read ticket", "steps": [
        {"action": "read", "tool": "get_ticket", "arguments": {"ticket_id": "T-1001"}, "reason": "asked"}]})
    replies = ["not json", "```json\n" + good + "\n``` prose"]
    calls = {"n": 0}

    def fake_completion(*, model, messages, response_format=None, max_tokens=3000):
        calls["n"] += 1
        return (replies[0] if calls["n"] <= len(replies) else good), {"prompt_tokens": 10, "completion_tokens": 5}

    monkeypatch.setattr(provider, "_completion", fake_completion)
    result = provider.generate_plan(instruction="Read ticket T-1001", tools=[], model="openrouter/free")
    assert calls["n"] == 3
    assert result.repair_attempts == 2 and result.attempts == 3
    assert result.latency_ms >= 0
    assert result.plan["steps"][0]["tool"] == "get_ticket"
    assert result.usage["prompt_tokens"] == 30


def test_openrouter_fails_clearly_after_max_repairs(monkeypatch):
    provider = OpenRouterProvider()
    monkeypatch.setattr(provider, "_assert_free", lambda model: {})
    calls = {"n": 0}

    def fake_completion(*, model, messages, response_format=None, max_tokens=3000):
        calls["n"] += 1
        return "still not json", {"prompt_tokens": 1}

    monkeypatch.setattr(provider, "_completion", fake_completion)
    with pytest.raises(ProviderError, match="could not be parsed after 3 attempt"):
        provider.generate_plan(instruction="anything", tools=[], model="openrouter/free")
    assert calls["n"] == 3, "more than the 2 allowed repair attempts were made"


def test_validate_plan_never_executes_malformed_arguments():
    from app.agent_runtime.planner import validate_plan

    plan = {"task": "read", "steps": [
        {"tool": "get_ticket", "arguments": ["not", "a", "dict"], "reason": "bad"},
    ], "notes": ""}
    clean = validate_plan(plan, ["get_ticket"])
    assert clean["steps"] == []
    assert "arguments" in clean["notes"].lower() or "rejected" in clean["notes"].lower() or clean["notes"] == ""


# -------------------------------------------------------------- BUG 2: CRM
def test_synthetic_crm_returns_db_backed_customers(admin):
    for customer_id, name in (("CUST-QA-1001", "Aarav Mehta"), ("CUST-QA-1002", "Kavya Sharma")):
        response = _gateway(admin, "WorkspaceBot", "get_customer_details", {"customer_id": customer_id})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["decision"]["decision"] == "ALLOW"
        result = body["execution"]["result"]
        assert result["name"] == name and result["customer_id"] == customer_id
        assert result["data_source"] == "synthetic-crm" and result["synthetic"] is True
    search = _gateway(admin, "SupportBot", "search_customer", {"query": "Kavya"})
    assert search.status_code == 200
    assert search.json()["execution"]["result"]["matches"][0]["customer_id"] == "CUST-QA-1002"
    assert "Acme" not in json.dumps(search.json()["execution"]["result"])


def test_customer_seed_is_idempotent():
    with SessionLocal() as db:
        ensure_customers(db, "org-1")
        assert ensure_customers(db, "org-1") == 0
        db.commit()


# ------------------------------------------------- BUG 3: sandbox transfer (10+ security tests)
def test_sbx_01_always_requires_approval(admin):
    out = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args())
    assert out.status_code == 200, out.text
    body = out.json()
    assert body["decision"]["decision"] == "REQUIRE_APPROVAL"
    assert body["decision"]["reason_code"] == "SANDBOX_TRANSFER_APPROVAL_REQUIRED"
    assert body["execution"]["invoked"] is False
    assert body["approval"]["id"]


def test_sbx_02_custom_allow_policy_cannot_bypass_approval(admin):
    policy_id = "pol-repair-allow-sandbox"
    with SessionLocal() as db:
        db.add(Policy(id=policy_id, organization_id="org-1", name="Attempt to allow transfers",
                      effect="ALLOW", reason_code="CUSTOM_ALLOW_ATTEMPT", rationale="", version=1,
                      is_enabled=True, match_tool="simulate_sandbox_transfer", updated_at=now()))
        db.commit()
    try:
        out = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(key="bypass"))
        assert out.json()["decision"]["decision"] == "REQUIRE_APPROVAL"
    finally:
        with SessionLocal() as db:
            db.query(Policy).filter(Policy.id == policy_id).delete()
            db.commit()


@pytest.mark.parametrize("overrides,reason", [
    ({"from_account": "ACC-REAL-1"}, "SANDBOX_ACCOUNT_NOT_ALLOWED"),
    ({"to_account": "ACC-REAL-1"}, "SANDBOX_ACCOUNT_NOT_ALLOWED"),
    ({"from_account": "DEMO-ACC-1002"}, "SANDBOX_ACCOUNT_NOT_ALLOWED"),
    ({"amount_paise": 0}, "INVALID_ARGUMENTS"),
    ({"amount_paise": -5}, "INVALID_ARGUMENTS"),
    ({"amount_paise": 12.5}, "INVALID_ARGUMENTS"),
    ({"currency": "USD"}, "INVALID_ARGUMENTS"),
    ({"idempotency_key": ""}, "INVALID_ARGUMENTS"),
])
def test_sbx_03_invalid_arguments_fail_closed(admin, overrides, reason):
    out = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(**overrides))
    assert out.status_code == 200, out.text
    body = out.json()
    assert body["decision"]["decision"] == "DENY", overrides
    assert body["decision"]["reason_code"] == reason
    assert body["execution"]["invoked"] is False
    assert body.get("approval") is None


def test_sbx_04_unassigned_and_unknown_agents_denied(admin):
    assert _gateway(admin, "LegacyBot", "simulate_sandbox_transfer", _transfer_args()).json()["decision"]["reason_code"] == "AGENT_DISABLED"
    assert _gateway(admin, "GhostBot", "simulate_sandbox_transfer", _transfer_args()).json()["decision"]["reason_code"] == "AGENT_NOT_FOUND"


def test_sbx_05_approved_once_posts_receipt_with_permanent_label(admin, approver):
    before = _ledger_count()
    args = _transfer_args(key="single-use", amount_paise=98765)
    out = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", args)
    approval_id = out.json()["approval"]["id"]
    approved = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "Verified synthetic transfer"})
    assert approved.status_code == 200, approved.text
    result = approved.json()["execution"]["result"]
    assert isinstance(result["amount_paise"], int) and result["amount_paise"] == 98765
    assert result["currency"] == "INR" and result["amount_display"] == "INR 987.65"
    assert result["label"] == SANDBOX_LABEL
    assert result["real_money_transferred"] is False and result["sandbox"] is True
    assert result["transfer_id"].startswith("TXN-QA-") and result["receipt_id"].startswith("rcp-sbx-")
    assert result["from_account"] == "DEMO-ACC-1001" and result["to_account"] == "DEMO-ACC-1002"
    assert _ledger_count() == before + 1


def test_sbx_06_replaying_same_approval_is_rejected(admin, approver):
    out = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(key="replay"))
    approval_id = out.json()["approval"]["id"]
    assert approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "First authorized review"}).status_code == 200
    before = _ledger_count()
    replay = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "Replay attempt"})
    assert replay.status_code == 409
    assert _ledger_count() == before


def test_sbx_07_idempotency_key_prevents_double_post(admin, approver):
    key = "repair-idem-key-unique"
    first = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(idempotency_key=key))
    apr1 = first.json()["approval"]["id"]
    r1 = approver.post(f"{API}/approvals/{apr1}/approve", json={"reason": "First authorized review"}).json()["execution"]["result"]
    before = _ledger_count()
    second = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(idempotency_key=key, amount_paise=111))
    apr2 = second.json()["approval"]["id"]
    r2 = approver.post(f"{API}/approvals/{apr2}/approve", json={"reason": "Idempotent repeat"}).json()["execution"]["result"]
    assert r2["idempotent_replay"] is True and r2["receipt_id"] == r1["receipt_id"]
    assert _ledger_count() == before


def test_sbx_08_argument_tampering_detected(admin, approver):
    before = _ledger_count()
    out = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(key="tamper"))
    approval_id = out.json()["approval"]["id"]
    with SessionLocal() as db:
        row = db.get(Approval, approval_id)
        tampered = dict(row.arguments or {})
        tampered["amount_paise"] = 9999999
        row.arguments = tampered
        db.commit()
    reviewed = approver.post(f"{API}/approvals/{approval_id}/approve", json={"reason": "Approve tampered arguments"})
    assert reviewed.status_code == 409
    assert reviewed.json()["reason_code"] == "TAMPER_DETECTED"
    with SessionLocal() as db:
        assert db.get(Approval, approval_id).status == "invalidated"
    assert _ledger_count() == before


def test_sbx_09_rejection_and_expiry_never_post(admin, approver):
    before = _ledger_count()
    rejected = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(key="reject")).json()["approval"]["id"]
    assert approver.post(f"{API}/approvals/{rejected}/reject", json={"reason": "Not authorized"}).status_code == 200
    expired = _gateway(admin, "FinanceBot", "simulate_sandbox_transfer", _transfer_args(key="expire")).json()["approval"]["id"]
    with SessionLocal() as db:
        row = db.get(Approval, expired)
        row.expires_at = "2020-01-01T00:00:00.000Z"
        db.commit()
    assert approver.post(f"{API}/approvals/{expired}/approve", json={"reason": "Late review"}).status_code == 410
    assert _ledger_count() == before


def test_sbx_10_security_lab_argument_tamper_scenario_is_visible_and_passes(admin):
    scenarios = admin.get(f"{API}/security-tests/scenarios").json()
    tamper = next(s for s in scenarios if s["id"] == "sc-approval-tamper")
    assert tamper["expected"] == "TAMPER_DETECTED"
    run = admin.post(f"{API}/security-tests/run", json={"scenario_id": "sc-approval-tamper"})
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["passed"] == body["total"] == 1
    result = body["results"][0]
    assert result["actual"] == "TAMPER_DETECTED" and result["invocation_delta"] == 0


# -------------------------------------------------------------- BUG 4: memory
def test_workspace_five_turn_conversation_memory(admin, approver):
    created = admin.post(f"{API}/workspace/threads", json={"agent": "WorkspaceBot", "title": "Memory QA"})
    assert created.status_code == 201, created.text
    tid = created.json()["id"]
    turns = [
        ("Search for customer Aarav", None),
        ("Get customer details for CUST-QA-1001", None),
        ("What was the customer's ID?", "CUST-QA-1001"),
        ("What is their credit limit?", "credit limit"),
        ("What is the customer's email?", "aarav.mehta@example.test"),
    ]
    for content, expected in turns:
        response = admin.post(f"{API}/workspace/threads/{tid}/messages", json={"content": content})
        assert response.status_code == 201, response.text
        answer = response.json()["message"]["content"]
        if expected:
            assert expected in answer, (content, answer)
    thread = admin.get(f"{API}/workspace/threads/{tid}").json()
    assert len(thread["messages"]) == 10
    # Tool-call/result context was persisted with execution ids.
    first_steps = next(m["steps"] for m in thread["messages"] if m["steps"])
    assert first_steps[0]["result"]["matches"][0]["customer_id"] == "CUST-QA-1001"
    assert first_steps[0]["execution_id"]
    # Isolation: a fresh thread has no memory and another user cannot read this one.
    fresh = admin.post(f"{API}/workspace/threads", json={"agent": "WorkspaceBot"});
    assert fresh.status_code == 201
    fresh_id = fresh.json()["id"]
    answer = admin.post(f"{API}/workspace/threads/{fresh_id}/messages", json={"content": "What was the customer's ID?"})
    assert answer.status_code == 201
    assert "CUST-QA-1001" not in answer.json()["message"]["content"]
    assert approver.get(f"{API}/workspace/threads/{tid}").status_code == 404


# --------------------------------------------- BUG 5/7: metrics & audit chain
def test_reports_registry_and_audit_use_one_authoritative_snapshot(admin):
    statistics = admin.get(f"{API}/agents/statistics")
    assert statistics.status_code == 200
    best = statistics.json()["bestAgent"]
    assert best and best["allowed"] > 0, "Best agent must not show 0 allowed calls"
    summary = admin.get(f"{API}/dashboard/summary").json()
    report = admin.get(f"{API}/reports/summary").json()
    assert summary["evaluated"] == report["evaluated"] == statistics.json()["totalCalls"]
    assert summary["decisionMix"]["allowed"] == report["byDecision"]["ALLOW"]
    assert report["verification"]["count"] == report["audit_total"] == summary["auditEvents"]
    assert report["verification"]["ok"] is True
    with SessionLocal() as db:
        snapshot = audit_snapshot(db, "org-1")
        assert snapshot["total"] == report["verification"]["count"]
        assert verify_chain(db, "org-1")["count"] == snapshot["total"]
    verify = admin.post(f"{API}/audit/verify")
    assert verify.status_code == 200 and verify.json()["ok"] is True
    # The verification event is appended after the check, so the next count is +1.
    assert admin.get(f"{API}/dashboard/summary").json()["auditEvents"] == verify.json()["count"] + 1


# ------------------------------------------------------ BUG 6: capability registry
def test_slack_capability_is_consistent_everywhere(admin):
    from app.capabilities import SLACK_NOT_IMPLEMENTED_DETAIL, capability

    assert capability("slack")["implemented"] is False
    connector = next(i for i in admin.get(f"{API}/connectors").json()["items"] if i["provider"] == "slack")
    assert connector["implemented"] is False and connector["connectable"] is False
    assert connector["note"] == SLACK_NOT_IMPLEMENTED_DETAIL
    provider = next(p for p in admin.get(f"{API}/providers").json()["providers"] if p["provider"] == "slack")
    assert provider["detail"] == SLACK_NOT_IMPLEMENTED_DETAIL
    tested = admin.post(f"{API}/connectors/slack/test")
    assert tested.status_code == 200
    assert tested.json()["ok"] is False and tested.json()["detail"] == SLACK_NOT_IMPLEMENTED_DETAIL
    integrations = admin.get(f"{API}/integrations").json()
    assert integrations["capabilities"]["slack"]["implemented"] is False


# ------------------------------------- BUG 4 (CI): deterministic LangGraph planner
def test_langgraph_planner_uses_synthetic_crm_ids():
    """The LangGraph deterministic planner must not substitute legacy C-101."""
    from app.ai_agents.langgraph_adapter import _match_clause, plan_task

    step = _match_clause("Get customer details for CUST-QA-1001")
    assert step["tool"] == "get_customer_details"
    assert step["args"] == {"customer_id": "CUST-QA-1001"}
    assert _match_clause("Search for customer Aarav")["args"]["query"] == "Aarav"
    assert plan_task("Get customer details for CUST-QA-1001")[0]["args"]["customer_id"] == "CUST-QA-1001"


def test_failed_customer_lookup_never_becomes_memory():
    """A `found: False` result must never answer a follow-up as a customer fact."""
    from app.agent_runtime.conversation import follow_up_answer

    history = [
        {"role": "assistant", "content": "", "steps": [
            {"tool": "search_customer", "arguments": {"query": "Aarav"}, "result": {
                "matches": [{"customer_id": "CUST-QA-1001", "name": "Aarav Mehta"}]}},
        ]},
        {"role": "assistant", "content": "", "steps": [
            {"tool": "get_customer_details", "arguments": {"customer_id": "C-101"}, "result": {
                "customer_id": "C-101", "found": False, "error": "No synthetic customer found with ID C-101."}},
        ]},
    ]
    answer = follow_up_answer("What was the customer's ID?", history)
    assert answer and "CUST-QA-1001" in answer and "C-101" not in answer
