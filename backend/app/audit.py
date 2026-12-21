"""Tamper-evident audit chain: SHA-256(previous_hash || canonical_event_payload).

The chain is org-scoped. It is tamper-evident, not immutable: an attacker who
rewrites the whole database and rebuilds every hash is out of scope until the
chain head is anchored externally.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Iterable

from sqlalchemy import desc, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.utils import now
from app.models import AuditAnchor, AuditEvent, uid

GENESIS = "0" * 64
_MAX_SEQUENCE_RETRIES = 8


def _is_sequence_collision(exc: IntegrityError) -> bool:
    """True only for a duplicate (organization_id, sequence_number) audit/anchor row."""
    text_repr = str(exc).lower()
    return "uq_audit_org_sequence" in text_repr or (
        "unique constraint failed" in text_repr and "audit_events.organization_id" in text_repr
    )
AUDIT_PAYLOAD_FIELDS = (
    "sequence_number", "event_type", "organization_id", "actor_type", "actor_id",
    "action_request_id", "decision", "reason_code", "policy_id", "policy_version", "created_at",
)


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def args_hash(args) -> str:
    return sha256(canonical(args or {}))


def lock_sequence(db: DbSession, key: str) -> None:
    """Serialize a read-compute-write sequence for one key inside the transaction.

    PostgreSQL: a transaction-scoped advisory lock (released on commit/rollback)
    keyed by the caller's namespace key. SQLite: a no-op write that acquires the
    RESERVED write lock BEFORE the head read; deferred read-then-write otherwise
    fails with SQLITE_BUSY ("database is locked") when two requests upgrade their
    read snapshots concurrently, and the busy timeout cannot resolve that deadlock.
    """
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key)::bigint)"),
            {"key": key},
        )
    elif dialect == "sqlite":
        db.execute(
            text("UPDATE organizations SET name = name WHERE id = :key"),
            {"key": key},
        )


def lock_audit_chain(db: DbSession, organization_id: str) -> None:
    """Serialize audit-chain head allocation for one tenant inside the transaction.

    Without this, two concurrent requests can read the same chain head: one
    commits, the other hits ``uq_audit_org_sequence`` (or forks the hash chain
    when the constraint is absent).
    """
    lock_sequence(db, f"audit:{organization_id}")


def append_audit(
    db: DbSession,
    *,
    event_type: str,
    organization_id: str,
    actor_type: str = "system",
    actor_id: str | None = None,
    action_request_id: str | None = None,
    decision: str | None = None,
    reason_code: str | None = None,
    policy_id: str | None = None,
    policy_version: int | None = None,
    created_at: str | None = None,
) -> AuditEvent:
    lock_audit_chain(db, organization_id)
    # SAVEPOINT-scoped retry: on SQLite (no advisory lock) two sessions can still
    # read the same head. Rolling back to the savepoint discards only this append,
    # not the caller's earlier pending writes, then re-reads the committed head.
    for attempt in range(_MAX_SEQUENCE_RETRIES):
        try:
            with db.begin_nested():
                last = (
                    db.query(AuditEvent)
                    .filter(AuditEvent.organization_id == organization_id)
                    .order_by(desc(AuditEvent.sequence_number))
                    .first()
                )
                sequence = (last.sequence_number + 1) if last else 1
                previous = last.event_hash if last else GENESIS
                payload = {
                    "sequence_number": sequence,
                    "event_type": event_type,
                    "organization_id": organization_id,
                    "actor_type": actor_type,
                    "actor_id": actor_id,
                    "action_request_id": action_request_id,
                    "decision": decision,
                    "reason_code": reason_code,
                    "policy_id": policy_id,
                    "policy_version": policy_version,
                    "created_at": created_at or now(),
                }
                event = AuditEvent(
                    id=uid("evt-"),
                    **payload,
                    previous_hash=previous,
                    event_hash=sha256(previous + canonical(payload)),
                )
                db.add(event)
                db.flush()
            return event
        except IntegrityError as exc:
            if not _is_sequence_collision(exc) or attempt == _MAX_SEQUENCE_RETRIES - 1:
                raise
    raise AssertionError("unreachable")


def event_dict(event: AuditEvent) -> dict:
    return {field: getattr(event, field) for field in AUDIT_PAYLOAD_FIELDS} | {
        "id": event.id,
        "previous_hash": event.previous_hash,
        "event_hash": event.event_hash,
    }


def _as_payload(item) -> dict:
    if isinstance(item, dict):
        return item
    return event_dict(item)


def verify_events(events: Iterable) -> dict:
    previous = GENESIS
    items = list(events)
    for index, item in enumerate(items):
        event = _as_payload(item)
        sequence = event.get("sequence_number")
        if sequence != index + 1:
            return {
                "ok": False, "at": sequence, "index": index, "event_id": event.get("id"),
                "reason": "sequence_number gap (an event was removed or reordered)",
            }
        if event.get("previous_hash") != previous:
            return {
                "ok": False, "at": sequence, "index": index, "event_id": event.get("id"),
                "reason": "previous_hash mismatch (an earlier record was edited or removed)",
            }
        payload = {field: event.get(field) for field in AUDIT_PAYLOAD_FIELDS}
        if sha256(previous + canonical(payload)) != event.get("event_hash"):
            return {
                "ok": False, "at": sequence, "index": index, "event_id": event.get("id"),
                "reason": "event_hash mismatch (payload was edited)",
            }
        previous = event["event_hash"]
    return {"ok": True, "count": len(items), "head": previous}


def audit_snapshot(db: DbSession, organization_id: str) -> dict:
    """Single authoritative view of one tenant's audit chain.

    Every consumer (dashboard, reports, integrations, audit verify/export) reads
    counts and verification from THIS one snapshot query so the numbers can never
    disagree with each other.
    """
    events = (
        db.query(AuditEvent)
        .filter(AuditEvent.organization_id == organization_id)
        .order_by(AuditEvent.sequence_number)
        .all()
    )
    result = verify_events(events)
    total = len(events)
    return {
        **result,
        "total": total,
        "checked": total,
        "verified_count": total if result.get("ok") else (result.get("index") if isinstance(result.get("index"), int) else 0),
        "checked_range": [events[0].sequence_number, events[-1].sequence_number] if events else None,
        "first_event_at": events[0].created_at if events else None,
        "last_event_at": events[-1].created_at if events else None,
        "verified_at": now(),
    }


def verify_chain(db: DbSession, organization_id: str) -> dict:
    snapshot = audit_snapshot(db, organization_id)
    return {
        "ok": snapshot["ok"],
        **({"at": snapshot["at"], "index": snapshot["index"], "event_id": snapshot["event_id"], "reason": snapshot["reason"]} if not snapshot["ok"] else {}),
        "count": snapshot["total"],
        "head": snapshot.get("head"),
        "checked": snapshot["total"],
        "verified_count": snapshot["verified_count"],
        "checked_range": snapshot["checked_range"],
        "verified_at": snapshot["verified_at"],
    }


# ── Signed checkpoints ────────────────────────────────────────────────────────
# An anchor pins a sequence number to an event hash and signs it. Even if an
# attacker rewrites the whole chain and rebuilds every hash, they cannot forge
# the anchor signature without the anchor key. Shipping anchors to an external
# WORM store is the remaining production step; this stores them in the DB.

def anchor_payload(*, organization_id: str, sequence_number: int, event_hash: str, created_at: str, note: str) -> str:
    return canonical({
        "organization_id": organization_id, "sequence_number": sequence_number,
        "event_hash": event_hash, "created_at": created_at, "note": note,
    })


def sign_anchor(**fields) -> str:
    return hmac.new(settings.anchor_key.encode(), anchor_payload(**fields).encode(), hashlib.sha256).hexdigest()


def verify_anchors(db: DbSession, organization_id: str) -> dict:
    anchors = (
        db.query(AuditAnchor)
        .filter(AuditAnchor.organization_id == organization_id)
        .order_by(AuditAnchor.sequence_number)
        .all()
    )
    for anchor in anchors:
        event = (
            db.query(AuditEvent)
            .filter(AuditEvent.organization_id == organization_id, AuditEvent.sequence_number == anchor.sequence_number)
            .first()
        )
        if not event:
            return {"ok": False, "checked": len(anchors), "anchor_id": anchor.id, "reason": "anchored event is missing (chain truncated)"}
        if event.event_hash != anchor.event_hash:
            return {"ok": False, "checked": len(anchors), "anchor_id": anchor.id, "reason": "anchored event_hash mismatch (chain rewritten)"}
        expected = sign_anchor(organization_id=anchor.organization_id, sequence_number=anchor.sequence_number, event_hash=anchor.event_hash, created_at=anchor.created_at, note=anchor.note)
        if not hmac.compare_digest(expected, anchor.signature):
            return {"ok": False, "checked": len(anchors), "anchor_id": anchor.id, "reason": "anchor signature invalid"}
    return {"ok": True, "checked": len(anchors), "head_anchor": anchors[-1].sequence_number if anchors else None}
