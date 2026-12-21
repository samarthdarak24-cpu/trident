"""Natural-language interpretation endpoints and interpreters.

The interpretation layer must be deterministic, side-effect free and produce
payloads that the existing gateway/policy/registry APIs accept unchanged.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

os.environ["AIGUARD_ENV"] = "test"
os.environ["ALLOW_DEMO_LOGIN"] = "true"
_DB = Path(tempfile.gettempdir()) / f"aiguard-pytest-nl-{os.getpid()}.db"
for _suffix in ("", "-wal", "-shm"):
    Path(str(_DB) + _suffix).unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{_DB.as_posix()}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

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
def anon():
    client = _client()
    yield client
    client.__exit__(None, None, None)


def _interpret(client: TestClient, kind: str, text: str, **extra):
    return client.post(f"{API}/nl/interpret/{kind}", json={"text": text, **extra})


# ---------------------------------------------------------------- auth / safety
def test_nl_endpoints_require_authentication(anon):
    for kind in ("gateway", "policy", "policy-conditions", "tool", "agent"):
        response = anon.post(f"{API}/nl/interpret/{kind}", json={"text": "hello"})
        assert response.status_code == 401


def test_interpretation_is_read_only(admin):
    before = admin.get(f"{API}/tools").json()
    result = _interpret(admin, "tool", "Register a tool called nl_readonly_tool that takes item_id. Low sensitivity.")
    assert result.status_code == 200 and result.json()["understood"] is True
    after = admin.get(f"{API}/tools").json()
    assert [t["name"] for t in after] == [t["name"] for t in before]
    assert "nl_readonly_tool" not in [t["name"] for t in after]


# ---------------------------------------------------------------- gateway
@pytest.mark.parametrize(
    "text,agent,tool,args",
    [
        ("SupportBot reads ticket T-1001", "SupportBot", "get_ticket", {"ticket_id": "T-1001"}),
        ("Can support bot pull up ticket number T-2042 please?", "SupportBot", "get_ticket", {"ticket_id": "T-2042"}),
        ("OpsBot bulk exports all 500 customer records externally", "OpsBot", "export_customer_records", {"scope": "all", "destination": "external", "count": 500}),
        ("FinanceBot changes the credit limit for customer C-101 to 5000", "FinanceBot", "update_credit_limit", {"customer_id": "C-101", "new_limit": 5000}),
        ("Change the credit limit for customer 101 to $5,000 using FinanceBot", "FinanceBot", "update_credit_limit", {"customer_id": "C-101", "new_limit": 5000}),
        ("finance bot should set credit limit of customer acme to 7.5k", "FinanceBot", "update_credit_limit", {"customer_id": "C-101", "new_limit": 7500}),
        ("Search for customer Acme using SupportBot", "SupportBot", "search_customer", {"query": "Acme"}),
        ("have opsbot delete user 22", "OpsBot", "delete_user", {"user_id": "U-22"}),
        ("remove the user account U-5", "OpsBot", "delete_user", {"user_id": "U-5"}),
        ("read document DOC-9 with SupportBot", "SupportBot", "read_external_document", {"doc_id": "DOC-9"}),
        ("look up customer details for C-202", "SupportBot", "get_customer_details", {"customer_id": "C-202"}),
        ("export customers as json internally", "OpsBot", "export_customers", {"format": "json", "scope": "selected", "destination": "internal", "count": 10}),
        ("export 25 customer records externally", "OpsBot", "export_customer_records", {"scope": "selected", "destination": "external", "count": 25}),
        ("OpsBot invokes export_customer_records", "OpsBot", "export_customer_records", {"scope": "selected", "destination": "internal"}),
    ],
)
def test_gateway_varied_phrasings(admin, text, agent, tool, args):
    response = _interpret(admin, "gateway", text)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["understood"] is True, body
    assert body["error"] is None
    assert body["payload"]["agent"] == agent
    assert body["payload"]["tool"] == tool
    assert body["payload"]["args"] == args
    assert body["summary"]
    assert any(d["label"] == "Protected tool" for d in body["details"])


def test_gateway_send_email_extracts_and_defaults(admin):
    body = _interpret(admin, "gateway", "Send an email to alice@example.com about the invoice").json()
    payload = body["payload"]
    assert payload["tool"] == "send_email" and payload["agent"] == "SupportBot"
    assert payload["args"]["to"] == "alice@example.com"
    assert payload["args"]["subject"] == "invoice"
    assert payload["args"]["body"] == "invoice"
    assert any("subject as the email message" in a for a in body["assumptions"])

    explicit = _interpret(
        admin, "gateway",
        "email bob@example.com saying please send the report subject Q3 Review body Attached is the review",
    ).json()
    assert explicit["payload"]["args"]["subject"] == "Q3 Review"
    assert explicit["payload"]["args"]["body"] == "Attached is the review"


def test_gateway_defaults_and_unknowns_are_explained(admin):
    records = _interpret(admin, "gateway", "export all customer records").json()
    assert records["payload"]["agent"] == "OpsBot"
    assert records["payload"]["args"] == {"scope": "all", "destination": "internal", "count": 500}
    assert len(records["assumptions"]) == 2

    ghost = _interpret(admin, "gateway", "GhostBot reads ticket T-1001").json()
    assert ghost["payload"]["agent"] == "GhostBot"
    assert any("not a registered agent" in a for a in ghost["assumptions"])

    unknown_tool = _interpret(admin, "gateway", "SupportBot uses some_nonexistent_tool").json()
    assert unknown_tool["payload"]["tool"] == "some_nonexistent_tool"
    assert any("not in the registered tool list" in a for a in unknown_tool["assumptions"])

    bullet = _interpret(admin, "gateway", "run the unknown_tool for SupportBot").json()
    assert bullet["payload"]["tool"] == "unknown_tool"


@pytest.mark.parametrize("text", ["", "hello there, nice weather", "send reminder to user"])
def test_gateway_unrecognised_requests_fail_clearly(admin, text):
    body = _interpret(admin, "gateway", text).json()
    assert body["understood"] is False
    assert body["payload"] is None
    assert body["error"]
    assert body["examples"]


def test_gateway_missing_arguments_trigger_follow_up_and_answers(admin):
    body = _interpret(admin, "gateway", "update the credit limit for C-101").json()
    assert body["payload"]["tool"] == "update_credit_limit"
    assert body["payload"]["args"] == {"customer_id": "C-101"}
    assert [m["field"] for m in body["missing"]] == ["args.new_limit"]
    question = body["missing"][0]
    assert "C-101" in question["question"] and question["example"] == "5000"

    resolved = _interpret(admin, "gateway", "update the credit limit for C-101", answers={"args.new_limit": "5,000"}).json()
    assert resolved["missing"] == []
    assert resolved["payload"]["args"] == {"customer_id": "C-101", "new_limit": 5000}

    # Invalid follow-up answers are rejected and the question stays open.
    still_open = _interpret(admin, "gateway", "update the credit limit for C-101", answers={"args.new_limit": "-5"}).json()
    assert [m["field"] for m in still_open["missing"]] == ["args.new_limit"]
    assert "new_limit" not in still_open["payload"]["args"]

    email = _interpret(admin, "gateway", "send email").json()
    assert [m["field"] for m in email["missing"]] == ["args.to", "args.subject", "args.body"]
    email_done = _interpret(
        admin, "gateway", "send email",
        answers={"args.to": "a@b.com", "args.subject": "Hi", "args.body": "Hello"},
    ).json()
    assert email_done["missing"] == []
    assert email_done["payload"]["args"] == {"to": "a@b.com", "subject": "Hi", "body": "Hello"}


def test_gateway_interpreted_payload_is_accepted_by_existing_api(admin, analyst):
    interpreted = _interpret(analyst, "gateway", "SupportBot reads ticket T-1001").json()
    evaluated = analyst.post(f"{API}/gateway/evaluate", json=interpreted["payload"])
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["decision"]["decision"] in {"ALLOW", "DENY", "REQUIRE_APPROVAL"}
    assert evaluated.json()["tool_invoked"] is False


# ---------------------------------------------------------------- policies
def test_policy_interpretation_variants(admin):
    cases = [
        ("Block exports of more than 100 customer records", "DENY", "export_*", "", {"count": {"gt": 100}}),
        ("Require approval when FinanceBot changes a credit limit above 5000", "REQUIRE_APPROVAL", "update_credit_limit", "FinanceBot", {"new_limit": {"gt": 5000}}),
        ("Allow SupportBot to read tickets", "ALLOW", "get_ticket", "SupportBot", {}),
        ("Deny user deletion", "DENY", "delete_user", "", {}),
        ("Require approval for any agent exporting customer records externally", "REQUIRE_APPROVAL", "export_*", "*", {"destination": "external"}),
        ("Allow agents to search customers when query contains acme", "ALLOW", "search_customer", "", {"query": {"contains": "acme"}}),
        ("Only allow exports of at most 25 records", "ALLOW", "export_*", "", {"count": {"lte": 25}}),
        ("Enable a rule that blocks format is csv or json", "DENY", "", "", {"format": {"in": ["csv", "json"]}}),
        ("Require approval for FinanceBot credit changes from 5000 to 10000?", "REQUIRE_APPROVAL", "update_credit_limit", "FinanceBot", {"new_limit": {"gte": 5000, "lte": 10000}}),
        ("block credit limit changes over 10k", "DENY", "update_credit_limit", "", {"new_limit": {"gt": 10000}}),
        ("Block any tool call with count above 50 and destination is external", "DENY", "*", "", {"count": {"gt": 50}, "destination": "external"}),
        ("Deny any export when destination is external or scope is all", "DENY", "export_*", "", {"destination": "external", "scope": "all"}),
        ("Block user deletion when customer is C-101 and region is EU", "DENY", "delete_user", "", {"region": "EU", "customer_id": "C-101"}),
    ]
    for text, effect, tool, agent, conditions in cases:
        body = _interpret(admin, "policy", text).json()
        assert body["understood"] is True, (text, body)
        assert body["missing"] == [], (text, body["missing"])
        payload = body["payload"]
        assert payload["effect"] == effect, (text, payload)
        assert payload["match_tool"] == tool, (text, payload)
        assert payload["match_agent"] == agent, (text, payload)
        assert payload["conditions"] == conditions, (text, payload)
        assert payload["reason_code"] and payload["reason_code"] == payload["reason_code"].upper()
        assert payload["rationale"] == text
        assert payload["name"]
        assert body["summary"] and body["details"]

    enabled = _interpret(admin, "policy", "Enable a rule that blocks format is csv or json").json()
    assert enabled["payload"]["is_enabled"] is True
    assert any(enabled["assumptions"])


def test_policy_missing_info_triggers_follow_ups(admin):
    no_effect = _interpret(admin, "policy", "count is more than 50").json()
    assert no_effect["payload"] is None
    assert [m["field"] for m in no_effect["missing"]] == ["effect"]
    assert no_effect["missing"][0]["options"]

    resolved = _interpret(admin, "policy", "count is more than 50", answers={"effect": "DENY", "target": "exports"}).json()
    assert resolved["missing"] == []
    assert resolved["payload"]["effect"] == "DENY"
    assert resolved["payload"]["match_tool"] == "export_*"
    assert resolved["payload"]["conditions"] == {"count": {"gt": 50}}

    bad = _interpret(admin, "policy", "Block exports when something good happens").json()
    fields = [m["field"] for m in bad["missing"]]
    assert "conditions" in fields
    assert bad["payload"] is None

    for text in ("", "Something completely unrelated"):
        body = _interpret(admin, "policy", text).json()
        assert body["understood"] is False
        assert body["payload"] is None and body["error"]


def test_policy_conditions_endpoint(admin):
    cases = [
        ("count is more than 50", {}, {"count": {"gt": 50}}),
        ("more than 50 records", {}, {"count": {"gt": 50}}),
        ("destination is external", {}, {"destination": "external"}),
        ("format is csv or json", {}, {"format": {"in": ["csv", "json"]}}),
        ("subject contains invoice", {}, {"subject": {"contains": "invoice"}}),
        ("customer_id is C-101", {}, {"customer_id": "C-101"}),
        ("scope is all", {}, {"scope": "all"}),
        ("new_limit above 5000", {}, {"new_limit": {"gt": 5000}}),
        ("export at most 25 records", {}, {"count": {"lte": 25}}),
        ("limit over 5000", {"tool_hint": "update_credit_limit"}, {"new_limit": {"gt": 5000}}),
    ]
    for text, extra, expected in cases:
        body = _interpret(admin, "policy-conditions", text, **extra).json()
        assert body["payload"] == {"conditions": expected}, (text, body)
        assert body["summary"]

    empty = _interpret(admin, "policy-conditions", "").json()
    assert empty["payload"] == {"conditions": {}}

    bad = _interpret(admin, "policy-conditions", "hello world").json()
    assert bad["understood"] is False and bad["payload"] is None and bad["error"]


def test_policy_payload_is_accepted_by_existing_api(admin):
    body = _interpret(admin, "policy", "Deny exports of more than 9000 records by OpsBot").json()
    assert body["missing"] == []
    created = admin.post(f"{API}/policies", json=body["payload"])
    assert created.status_code in (200, 201), created.text
    policy = created.json()
    assert policy["match_tool"] == "export_*"
    assert policy["match_agent"] == "OpsBot"
    assert policy["conditions"] == {"count": {"gt": 9000}}


# ---------------------------------------------------------------- tools
def test_tool_interpretation_extracts_fields(admin):
    body = _interpret(
        admin, "tool",
        "Register a tool called send_invoice that takes invoice_id and amount. High sensitivity. Sends invoices to customers.",
    ).json()
    assert body["understood"] is True and body["missing"] == []
    assert body["payload"] == {
        "name": "send_invoice", "description": "Sends invoices to customers.",
        "sensitivity": "high", "required_args": ["invoice_id", "amount"],
        "args_schema": None, "is_enabled": True,
    }

    typed = _interpret(
        admin, "tool",
        "Create a tool named lookup_order that requires order_id (string) and email (string). Medium sensitivity.",
    ).json()
    assert typed["payload"]["required_args"] == ["order_id", "email"]
    assert typed["payload"]["args_schema"] == {
        "type": "object",
        "properties": {"order_id": {"type": "string"}, "email": {"type": "string"}},
        "required": ["order_id", "email"],
    }

    defaults = _interpret(admin, "tool", "Add a low-sensitivity tool get_notes that needs note_id.").json()
    assert defaults["payload"]["sensitivity"] == "low"
    assert defaults["payload"]["required_args"] == ["note_id"]

    derived = _interpret(admin, "tool", "Make a tool to send reminders that takes reminder_id (string) and minutes (integer).").json()
    assert derived["payload"]["name"] == "send_reminders"
    assert derived["payload"]["sensitivity"] == "medium"
    assert derived["payload"]["args_schema"]["properties"] == {
        "reminder_id": {"type": "string"}, "minutes": {"type": "integer"},
    }
    assert len(derived["assumptions"]) >= 2

    critical = _interpret(
        admin, "tool",
        "Add a critical tool called delete_everything that requires confirmation and no other arguments",
    ).json()
    assert critical["payload"]["required_args"] == ["confirmation"]
    assert critical["payload"]["sensitivity"] == "critical"

    disabled = _interpret(admin, "tool", "Register a tool called paused_tool that takes item_id. Disabled.").json()
    assert disabled["payload"]["is_enabled"] is False


def test_tool_missing_name_follow_up_and_invalid_input(admin):
    missing = _interpret(admin, "tool", "I want a tool that does something").json()
    assert missing["payload"] is None
    assert [m["field"] for m in missing["missing"]] == ["name"]

    answered = _interpret(admin, "tool", "I want a tool that does something", answers={"name": "my_helper_tool"}).json()
    assert answered["missing"] == []
    assert answered["payload"]["name"] == "my_helper_tool"

    for text in ("hello", "Register tool with invalid name!!"):
        body = _interpret(admin, "tool", text).json()
        assert body["understood"] is False or body["payload"] is None
        if body["payload"] is None and text.startswith("Register"):
            assert [m["field"] for m in body["missing"]] == ["name"]


def test_tool_payload_is_accepted_by_existing_api(admin):
    body = _interpret(
        admin, "tool",
        "Register a tool called nl_run_report that takes report_id (string) and limit (integer). Medium sensitivity. Runs a saved report.",
    ).json()
    assert body["missing"] == []
    created = admin.post(f"{API}/tools", json=body["payload"])
    assert created.status_code == 201, created.text
    tool = created.json()
    assert tool["name"] == "nl_run_report"
    assert tool["sensitivity"] == "medium"
    assert tool["required_args"] == ["report_id", "limit"]
    assert tool["args_schema"]["properties"]["limit"] == {"type": "integer"}


# ---------------------------------------------------------------- agents
def test_agent_interpretation_variants(admin):
    body = _interpret(
        admin, "agent",
        "Create an agent called BillingBot that can read tickets, search customers and send emails. It handles billing questions.",
    ).json()
    assert body["missing"] == []
    assert body["payload"] == {
        "name": "BillingBot",
        "description": "It handles billing questions.",
        "tools": ["get_ticket", "search_customer", "send_email"],
    }

    helper = _interpret(
        admin, "agent",
        "Add an agent named SupportHelper that can read tickets and read external documents.",
    ).json()
    assert helper["payload"]["tools"] == ["get_ticket", "read_external_document"]
    assert helper["payload"]["name"] == "SupportHelper"

    empty = _interpret(admin, "agent", "Create an agent called SandboxBot with no tools yet.").json()
    assert empty["payload"]["tools"] == []
    assert any("No tools were granted" in a for a in empty["assumptions"])

    every = _interpret(admin, "agent", "Create an agent called AllToolsBot that can use all tools.").json()
    assert len(every["payload"]["tools"]) >= 10

    disabled = _interpret(admin, "agent", "Create a disabled agent called SleepyBot that can search customers").json()
    assert disabled["payload"]["status"] == "disabled"
    assert disabled["payload"]["tools"] == ["search_customer"]


def test_agent_missing_name_follow_up_and_invalid_input(admin):
    body = _interpret(admin, "agent", "Create an agent that can read tickets").json()
    assert body["payload"] is None
    assert [m["field"] for m in body["missing"]] == ["name"]

    answered = _interpret(admin, "agent", "Create an agent that can read tickets", answers={"name": "TicketHelperBot"}).json()
    assert answered["missing"] == []
    assert answered["payload"]["name"] == "TicketHelperBot"
    assert answered["payload"]["tools"] == ["get_ticket"]

    for text in ("I like turtles", ""):
        bad = _interpret(admin, "agent", text).json()
        assert bad["understood"] is False
        assert bad["payload"] is None and bad["error"]


def test_agent_payload_is_accepted_by_existing_api(admin):
    body = _interpret(
        admin, "agent",
        "Create an agent called NLHelperBot that can read tickets and search customers. Handles NL regression checks.",
    ).json()
    assert body["missing"] == []
    created = admin.post(f"{API}/agents", json=body["payload"])
    assert created.status_code == 201, created.text
    agent = created.json()
    assert agent["name"] == "NLHelperBot"
    assert agent["tools"] == ["get_ticket", "search_customer"]


def test_interpreters_are_scoped_to_callers_workspace(admin):
    created = admin.post(f"{API}/tools", json={
        "name": "nl_private_tool", "description": "tenant-private tool",
        "sensitivity": "low", "required_args": ["item_id"], "is_enabled": True,
    })
    assert created.status_code == 201, created.text
    tool = created.json()

    admin_body = _interpret(admin, "agent", "Create an agent called ScopedBot that can nl_private_tool").json()
    assert "nl_private_tool" in admin_body["payload"]["tools"]

    evaluator = _client()
    login = evaluator.post(f"{API}/auth/evaluator-login")
    assert login.status_code == 200, login.text
    # The evaluator tenant cannot see org-1's registered tools.
    eval_body = _interpret(evaluator, "agent", "Create an agent called ScopedBot that can nl_private_tool").json()
    assert "nl_private_tool" not in eval_body["payload"]["tools"]

    # Org-1's agent names are not treated as registered in the evaluator tenant.
    gw = _interpret(evaluator, "gateway", "SupportBot reads ticket T-1001").json()
    assert gw["payload"]["agent"] == "SupportBot"
    assert any("not a registered agent" in a for a in gw["assumptions"])
    evaluator.__exit__(None, None, None)


# ------------------------------------------------- varied phrasing regressions
def test_policy_gerund_and_tool_name_phrasings(admin):
    """Common English forms must not be mistaken for missing targets/conditions."""
    # "deleting" is a gerund of the delete_user tool, not a missing target.
    deleted = _interpret(admin, "policy", "Deny deleting users").json()
    assert deleted["missing"] == [], deleted
    assert deleted["payload"]["match_tool"] == "delete_user"
    assert deleted["payload"]["effect"] == "DENY"

    # "external document" names the read_external_document tool; the word
    # "external" must not trigger an untranslatable-condition follow-up.
    for text in ("allow reading external documents", "Require approval for external document access"):
        body = _interpret(admin, "policy", text).json()
        assert body["missing"] == [], (text, body["missing"])
        assert body["payload"]["match_tool"] == "read_external_document"

    # A genuinely untranslatable condition must still be questioned, so the
    # guard above is not weakened into silently widening rules.
    guarded = _interpret(admin, "policy", "Block exports when something good happens").json()
    assert "conditions" in [m["field"] for m in guarded["missing"]]
    assert guarded["payload"] is None


def test_tool_gerund_argument_cue(admin):
    body = _interpret(admin, "tool", "add a low sensitivity tool get_notes needing note_id").json()
    assert body["understood"] is True and body["missing"] == []
    assert body["payload"]["required_args"] == ["note_id"]
    assert body["payload"]["sensitivity"] == "low"


def test_gateway_bulk_export_captures_explicit_format(admin):
    body = _interpret(admin, "gateway", "export all customers as csv").json()
    assert body["payload"]["tool"] == "export_customer_records"
    assert body["payload"]["args"]["format"] == "csv"
    assert body["payload"]["args"]["scope"] == "all"

    # No explicit format means no invented format (existing default preserved).
    plain = _interpret(admin, "gateway", "export all customer records").json()
    assert "format" not in plain["payload"]["args"]
