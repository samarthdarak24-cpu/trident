"""CRUD and seed-idempotency verification tests across core AIGuard resources."""
from __future__ import annotations

import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.gettempdir()}/aiguard_crud_{uuid.uuid4().hex[:8]}.db")
os.environ["AIGUARD_ENV"] = "test"
os.environ["ALLOW_DEMO_LOGIN"] = "true"

from app.main import app  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login_demo_admin(client):
    r = client.post(f"{API}/auth/demo-login", json={"role": "admin"})
    assert r.status_code == 200
    return r.json()["user"]


def test_seeded_decisions_have_coherent_policy_reason_and_hash(client):
    """Seeded demo rows must not show a DENY attributed to the ALLOW policy."""
    from app.audit import args_hash
    from app.database import SessionLocal
    from app.models import ActionRequest

    expected = {
        "WITHIN_ASSIGNED_SCOPE": ("pol-readonly", 5),
        "BULK_EXPORT_PROHIBITED": ("pol-bulk-export", 2),
        "FINANCE_APPROVAL_REQUIRED": ("pol-finance-approval", 4),
        "TOOL_NOT_ASSIGNED": ("pol-unassigned", 3),
    }
    with SessionLocal() as db:
        rows = db.query(ActionRequest).filter(
            ActionRequest.id.like("req-%-%-ALLOW") |
            ActionRequest.id.like("req-%-%-DENY") |
            ActionRequest.id.like("req-%-%-REQUIRE_APPROVAL") |
            ActionRequest.id.like("INV_%")
        ).all()
        assert len(rows) > 100
        for row in rows:
            policy_id, version = expected[row.reason_code]
            assert row.policy_id == policy_id, (row.id, row.reason_code, row.policy_id)
            assert row.policy_version == version
            assert len(row.reason or "") > 10, (row.id, "empty reason")
            assert row.arguments_hash == args_hash(row.arguments or {}), row.id


def test_repair_legacy_seed_metadata_is_idempotent(client):
    """An older demo row is repaired in place, and a second pass is a no-op."""
    from app.audit import args_hash
    from app.database import SessionLocal
    from app.models import ActionRequest, Approval
    from app.services import repair_legacy_seed_metadata

    with SessionLocal() as db:
        target = db.query(ActionRequest).filter(ActionRequest.id.like("INV_%")).first()
        assert target is not None
        target.policy_id, target.policy_version, target.reason = "pol-readonly", 5, ""
        target.arguments_hash = "0" * 64
        approval = db.query(Approval).filter(Approval.action_request_id == target.id).first()
        if approval:
            approval.expires_at = "2026-12-31T00:00:00.000Z"
        db.commit()

        assert repair_legacy_seed_metadata(db) >= 1
        db.refresh(target)
        assert target.policy_id != "pol-readonly" or target.reason_code == "WITHIN_ASSIGNED_SCOPE"
        assert target.arguments_hash == args_hash(target.arguments or {})
        assert len(target.reason) > 10
        assert repair_legacy_seed_metadata(db) == 0  # idempotent


def test_seed_operations_are_idempotent(client):
    from app.database import SessionLocal
    from app.models import Agent, Policy, ToolDefinition, User
    from app.services import ensure_agent_workspace, ensure_evaluator_workspace, ensure_org_agent, seed_database

    with SessionLocal() as db:
        before_users = db.query(User).count()
        before_agents = db.query(Agent).count()
        before_tools = db.query(ToolDefinition).count()
        before_policies = db.query(Policy).count()

        assert seed_database(db) is False
        ensure_agent_workspace(db)
        ensure_org_agent(db, "org-1")
        ensure_evaluator_workspace(db)
        db.commit()

        assert db.query(User).count() == before_users
        assert db.query(Agent).count() == before_agents
        assert db.query(ToolDefinition).count() == before_tools
        assert db.query(Policy).count() == before_policies


def test_policies_agents_tools_workspace_crud(client):
    _login_demo_admin(client)

    # 1. Policies: Create -> Read -> Update + validation
    p_bad = client.post(f"{API}/policies", json={"name": "", "effect": "ALLOW"})
    assert p_bad.status_code in (400, 422)

    p_create = client.post(
        f"{API}/policies",
        json={
            "name": "QA Test Policy",
            "description": "Deny synthetic export in QA",
            "effect": "DENY",
            "reason_code": "QA_POLICY_BLOCK",
            "match_tool": "export_customers",
            "priority": 50,
            "is_enabled": True,
        },
    )
    assert p_create.status_code in (200, 201), p_create.text
    pid = p_create.json()["id"]

    p_list = client.get(f"{API}/policies").json()
    assert any(p["id"] == pid for p in p_list)

    p_patch = client.patch(f"{API}/policies/{pid}", json={"is_enabled": False, "update_note": "Disabled in QA"})
    assert p_patch.status_code == 200
    assert p_patch.json()["is_enabled"] is False

    # 2. Agents: Create -> Read -> Update
    a_create = client.post(
        f"{API}/agents",
        json={"name": "QABot", "description": "Synthetic QA agent", "owner": "QA", "environment": "demo", "tools": ["get_ticket"]},
    )
    assert a_create.status_code in (200, 201), a_create.text
    aid = a_create.json()["id"]

    a_list = client.get(f"{API}/agents").json()
    assert any(a["id"] == aid for a in a_list)

    a_patch = client.patch(f"{API}/agents/{aid}", json={"status": "disabled"})
    assert a_patch.status_code == 200
    assert a_patch.json()["status"] == "disabled"

    # 3. Tools: Create -> Read -> Update
    t_create = client.post(
        f"{API}/tools",
        json={"name": "qa_probe_tool", "description": "Synthetic QA tool", "sensitivity": "low", "is_enabled": True},
    )
    assert t_create.status_code in (200, 201), t_create.text
    tid = t_create.json()["id"]

    t_list = client.get(f"{API}/tools").json()
    assert any(t["id"] == tid for t in t_list)

    t_patch = client.patch(f"{API}/tools/{tid}", json={"is_enabled": False})
    assert t_patch.status_code == 200
    assert t_patch.json()["is_enabled"] is False

    # 4. Workspace Threads: Create -> Read -> Update -> Delete
    w_create = client.post(f"{API}/workspace/threads", json={"title": "QA Thread", "agent": "WorkspaceBot"})
    assert w_create.status_code == 201
    wid = w_create.json()["id"]

    w_get = client.get(f"{API}/workspace/threads/{wid}")
    assert w_get.status_code == 200
    assert w_get.json()["title"] == "QA Thread"

    w_patch = client.patch(f"{API}/workspace/threads/{wid}", json={"title": "QA Thread Updated"})
    assert w_patch.status_code == 200
    assert w_patch.json()["title"] == "QA Thread Updated"

    w_del = client.delete(f"{API}/workspace/threads/{wid}")
    assert w_del.status_code == 200
    assert client.get(f"{API}/workspace/threads/{wid}").status_code == 404
