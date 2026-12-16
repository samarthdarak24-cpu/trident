"""Policy CRUD, version snapshots, simulation, activation and rollback."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.core.utils import now
from app.database import get_db
from app.governance import CORE_POLICY_IDS, evaluate_policy
from app.models import Agent, Policy, PolicyVersion, User, uid
from app.platform_security import org_id
from app.schemas import ActivateIn, PolicyIn, PolicyPatch, PolicyTestIn, RollbackIn
from app.serializers import policy_dict, policy_version_dict

router = APIRouter(prefix="/policies", tags=["policies"])
EFFECTS = ("ALLOW", "DENY", "REQUIRE_APPROVAL")
POLICY_ADMIN_ROLES = ("admin", "company_admin", "platform_admin")


def _get_visible_policy(db: DbSession, policy_id: str, user: User, *, write: bool = False) -> Policy:
    policy = db.get(Policy, policy_id)
    if not policy:
        raise ApiError(404, "Policy not found")
    caller_org = org_id(user)
    is_core = policy.id in CORE_POLICY_IDS
    if is_core:
        if write and user.role not in ("admin", "platform_admin"):
            raise ApiError(403, "Only platform/security administrators can modify core policies.")
        return policy
    if policy.organization_id != caller_org:
        raise ApiError(404, "Policy not found")
    return policy


def _snapshot(db: DbSession, policy: Policy, by: str = "system") -> None:
    existing = (
        db.query(PolicyVersion)
        .filter(PolicyVersion.policy_id == policy.id, PolicyVersion.version == policy.version)
        .order_by(desc(PolicyVersion.at))
        .first()
    )
    fields = dict(
        name=policy.name, effect=policy.effect, reason_code=policy.reason_code,
        rationale=policy.rationale, is_enabled=policy.is_enabled,
        match_tool=policy.match_tool, match_agent=policy.match_agent, conditions=policy.conditions,
        at=policy.updated_at or now(), by=by,
    )
    if existing:
        for key, value in fields.items():
            setattr(existing, key, value)
    else:
        db.add(PolicyVersion(policy_id=policy.id, version=policy.version, **fields))


def _version_history(db: DbSession, policy: Policy) -> list[dict]:
    versions = db.query(PolicyVersion).filter(PolicyVersion.policy_id == policy.id).all()
    history = {v.version: policy_version_dict(v) for v in versions}
    if policy.version not in history:
        history[policy.version] = {
            "version": policy.version, "name": policy.name, "effect": policy.effect,
            "reason_code": policy.reason_code, "rationale": policy.rationale,
            "is_enabled": policy.is_enabled, "at": policy.updated_at, "by": "current",
            "match_tool": policy.match_tool, "match_agent": policy.match_agent, "conditions": policy.conditions,
        }
    return [history[k] for k in sorted(history, reverse=True)]


@router.get("")
def list_policies(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    caller_org = org_id(user)
    rows = (
        db.query(Policy)
        .filter(or_(Policy.id.in_(CORE_POLICY_IDS), Policy.organization_id == caller_org))
        .order_by(Policy.id)
        .all()
    )
    return [policy_dict(p) for p in rows]


@router.post("", status_code=201)
def create_policy(body: PolicyIn, user: User = Depends(require_roles(*POLICY_ADMIN_ROLES)), db: DbSession = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise ApiError(400, "Policy name is required.")
    caller_org = org_id(user)
    policy = Policy(
        id=uid("pol-"), organization_id=caller_org, name=name,
        effect=body.effect if body.effect in EFFECTS else "DENY",
        reason_code=re.sub(r"[^A-Z0-9_]", "_", (body.reason_code or "CUSTOM_DRAFT").upper())[:60],
        rationale=body.rationale[:500], version=1, is_enabled=body.is_enabled is True,
        match_tool=(body.match_tool or "").strip() or None,
        match_agent=(body.match_agent or "").strip() or None,
        conditions=body.conditions or None,
        updated_at=now(), update_note="Created as a custom draft",
    )
    db.add(policy)
    db.flush()
    _snapshot(db, policy, user.display_name)
    append_audit(db, event_type="policy.created", organization_id=caller_org, actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="POLICY_CREATED")
    db.commit()
    db.refresh(policy)
    return policy_dict(policy)


@router.get("/{policy_id}")
def get_policy(policy_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    return policy_dict(_get_visible_policy(db, policy_id, user))


@router.patch("/{policy_id}")
def patch_policy(policy_id: str, body: PolicyPatch, user: User = Depends(require_roles(*POLICY_ADMIN_ROLES)), db: DbSession = Depends(get_db)):
    policy = _get_visible_policy(db, policy_id, user, write=True)
    next_values = {
        "name": body.name.strip() if body.name is not None else policy.name,
        "effect": body.effect if body.effect in EFFECTS else policy.effect,
        "rationale": body.rationale[:500] if body.rationale is not None else policy.rationale,
        "is_enabled": bool(body.is_enabled) if body.is_enabled is not None else policy.is_enabled,
        "match_tool": ((body.match_tool or "").strip() or None) if body.match_tool is not None else policy.match_tool,
        "match_agent": ((body.match_agent or "").strip() or None) if body.match_agent is not None else policy.match_agent,
        "conditions": (body.conditions or None) if body.conditions is not None else policy.conditions,
    }
    changed = any(getattr(policy, key) != value for key, value in next_values.items())
    if changed:
        _snapshot(db, policy, user.display_name)
        for key, value in next_values.items():
            setattr(policy, key, value)
        policy.version += 1
        policy.updated_at = now()
        policy.update_note = "Edited in console"
        append_audit(db, event_type="policy.updated", organization_id=org_id(user), actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="POLICY_UPDATED")
        db.commit()
    db.refresh(policy)
    return policy_dict(policy)


@router.post("/{policy_id}/activate")
def activate_policy(policy_id: str, body: ActivateIn, user: User = Depends(require_roles(*POLICY_ADMIN_ROLES)), db: DbSession = Depends(get_db)):
    policy = _get_visible_policy(db, policy_id, user, write=True)
    enabled = body.is_enabled is not False
    if policy.is_enabled == enabled:
        return policy_dict(policy)
    _snapshot(db, policy, user.display_name)
    policy.is_enabled = enabled
    policy.version += 1
    policy.updated_at = now()
    policy.update_note = "Activated in console" if enabled else "Deactivated in console"
    append_audit(
        db, event_type="policy.activated" if enabled else "policy.deactivated",
        organization_id=org_id(user), actor_type="user", actor_id=user.id, decision="ALLOW",
        reason_code="POLICY_ACTIVATED" if enabled else "POLICY_DEACTIVATED",
    )
    db.commit()
    db.refresh(policy)
    return policy_dict(policy)


@router.get("/{policy_id}/versions")
def policy_versions(policy_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    policy = _get_visible_policy(db, policy_id, user)
    return {"policy_id": policy.id, "current_version": policy.version, "versions": _version_history(db, policy)}


@router.post("/{policy_id}/test")
def test_policy(policy_id: str, body: PolicyTestIn, user: User = Depends(require_roles(*POLICY_ADMIN_ROLES)), db: DbSession = Depends(get_db)):
    policy = _get_visible_policy(db, policy_id, user)
    caller_org = org_id(user)
    agent = (
        db.query(Agent).filter(Agent.organization_id == caller_org, Agent.name == body.agent).first()
        or db.query(Agent).filter(Agent.organization_id == caller_org, Agent.id == body.agent).first()
    )
    decision = evaluate_policy(db, agent=agent, tool_name=body.tool, args=body.args, organization_id=caller_org)
    append_audit(db, event_type="policy.tested", organization_id=caller_org, actor_type="user", actor_id=user.id, decision=decision.decision, reason_code=decision.reason_code, policy_id=policy.id, policy_version=policy.version)
    db.commit()
    core = policy.id in CORE_POLICY_IDS
    return {
        "decision": decision.to_dict(), "dry_run": True, "tool_invoked": False,
        "policy_id": policy.id, "matches_this_policy": decision.policy_id == policy.id,
        "note": "This is the deterministic evaluator response for the current live rule set. Toggle the rule to see the effect change."
        if core else "Custom drafts are stored and versioned, but only the built-in core rules currently drive enforcement.",
    }


@router.post("/{policy_id}/rollback")
def rollback_policy(policy_id: str, body: RollbackIn, user: User = Depends(require_roles(*POLICY_ADMIN_ROLES)), db: DbSession = Depends(get_db)):
    policy = _get_visible_policy(db, policy_id, user, write=True)
    target = db.query(PolicyVersion).filter(PolicyVersion.policy_id == policy.id, PolicyVersion.version == body.version).order_by(desc(PolicyVersion.at)).first()
    if not target:
        raise ApiError(404, "That policy version was not found.")
    _snapshot(db, policy, user.display_name)
    policy.name = target.name
    policy.effect = target.effect
    policy.reason_code = target.reason_code
    policy.rationale = target.rationale
    policy.is_enabled = target.is_enabled
    policy.match_tool = target.match_tool
    policy.match_agent = target.match_agent
    policy.conditions = target.conditions
    policy.version += 1
    policy.updated_at = now()
    policy.update_note = f"Rolled back to v{body.version}"
    append_audit(db, event_type="policy.rolled_back", organization_id=org_id(user), actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="POLICY_ROLLED_BACK")
    db.commit()
    db.refresh(policy)
    return policy_dict(policy)
