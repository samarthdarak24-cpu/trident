"""Durable run events with AG-UI-shaped envelopes (AIGuard custom SSE protocol).

This is NOT full AG-UI 1.0 compliance: see docs/EVENT_PROTOCOL.md for the exact
envelope, event names and differences. Every event is persisted in run_events
before it is streamed, so reconnect via Last-Event-ID replays only stored rows.
"""
from __future__ import annotations

import json
import uuid

from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.audit import lock_sequence
from app.core.utils import now
from app.models_platform import AgentRun, RunEvent, uid

# Event types emitted by the runtime.
RUN_CREATED = "RUN_CREATED"
VALIDATION_OK = "VALIDATION_OK"
PLAN_CREATED = "PLAN_CREATED"
STEP_STARTED = "STEP_STARTED"
TOOL_SELECTED = "TOOL_SELECTED"
TOOL_CALL = "TOOL_CALL"
TOOL_RESULT = "TOOL_RESULT"
APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
APPROVAL_DECIDED = "APPROVAL_DECIDED"
VERIFICATION_STARTED = "VERIFICATION_STARTED"
VERIFICATION_RESULT = "VERIFICATION_RESULT"
RUN_COMPLETED = "RUN_COMPLETED"
RUN_FAILED = "RUN_FAILED"
RUN_CANCELLED = "RUN_CANCELLED"
NOTE = "NOTE"


def next_sequence(db: DbSession, run_id: str) -> int:
    row = (
        db.query(RunEvent)
        .filter(RunEvent.run_id == run_id)
        .order_by(desc(RunEvent.sequence))
        .first()
    )
    return (row.sequence + 1) if row else 1


def emit_event(db: DbSession, *, run: AgentRun, event_type: str, data: dict | None = None) -> RunEvent:
    """Append one durable run event, safe against concurrent writers to the same run.

    ``next_sequence`` is a read-compute-write on (run_id, sequence). Two processes
    recovering or streaming the same run can otherwise collide on
    ``uq_run_event_sequence``; a sequence lock plus a SAVEPOINT-scoped retry keeps
    the caller's earlier pending writes intact while re-reading the head.
    """
    lock_sequence(db, f"run-event:{run.id}")
    for attempt in range(8):
        event = RunEvent(
            id=uid("rev-"),
            organization_id=run.organization_id,
            run_id=run.id,
            sequence=next_sequence(db, run.id),
            event_id=f"event-{uuid.uuid4().hex[:12]}",
            type=event_type,
            data={} if data is None else data,
            timestamp=now(),
        )
        try:
            with db.begin_nested():
                db.add(event)
                db.flush()
            return event
        except IntegrityError as exc:
            reason = str(exc).lower()
            collision = "uq_run_event_sequence" in reason or (
                "unique constraint failed" in reason and "run_events.run_id" in reason
            )
            if not collision or attempt == 7:
                raise
    raise AssertionError("unreachable")


def event_envelope(event: RunEvent) -> dict:
    """AIGuard custom envelope (AG-UI-shaped, not AG-UI 1.0 compliant)."""
    return {
        "eventId": event.event_id,
        "runId": event.run_id,
        "sequence": event.sequence,
        "type": event.type,
        "timestamp": event.timestamp,
        "data": event.data or {},
    }


def sse_frame(event: RunEvent) -> str:
    return (
        f"id: {event.sequence}\n"
        f"event: run\n"
        f"data: {json.dumps(event_envelope(event), separators=(',', ':'), default=str)}\n\n"
    )


def metadata_frame(name: str, payload: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(payload, separators=(',', ':'), default=str)}\n\n"


def list_events(db: DbSession, run_id: str) -> list[dict]:
    rows = (
        db.query(RunEvent)
        .filter(RunEvent.run_id == run_id)
        .order_by(RunEvent.sequence)
        .all()
    )
    return [event_envelope(row) for row in rows]
