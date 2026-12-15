"""Persisted task lifecycle: explicit states and a strict transition table."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session as DbSession

from app.core.exceptions import ApiError
from app.core.utils import now
from app.models_platform import AgentRun, RunEvent, uid

CREATED = "CREATED"
VALIDATING = "VALIDATING"
PLANNING = "PLANNING"
WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
RUNNING = "RUNNING"
VERIFYING = "VERIFYING"
COMPLETED = "COMPLETED"
FAILED = "FAILED"
CANCELLED = "CANCELLED"

ALL_STATES = (
    CREATED, VALIDATING, PLANNING, WAITING_FOR_APPROVAL, RUNNING,
    VERIFYING, COMPLETED, FAILED, CANCELLED,
)
TERMINAL = frozenset({COMPLETED, FAILED, CANCELLED})

TRANSITIONS: dict[str, frozenset[str]] = {
    CREATED: frozenset({VALIDATING, FAILED, CANCELLED}),
    VALIDATING: frozenset({PLANNING, FAILED, CANCELLED}),
    PLANNING: frozenset({RUNNING, WAITING_FOR_APPROVAL, FAILED, CANCELLED}),
    WAITING_FOR_APPROVAL: frozenset({RUNNING, FAILED, CANCELLED}),
    RUNNING: frozenset({VERIFYING, WAITING_FOR_APPROVAL, COMPLETED, FAILED, CANCELLED}),
    VERIFYING: frozenset({COMPLETED, FAILED, CANCELLED}),
    COMPLETED: frozenset(),
    FAILED: frozenset(),
    CANCELLED: frozenset(),
}


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, frozenset())


def transition(db: DbSession, run: AgentRun, target: str, *, event_type: str | None = None,
               data: dict | None = None, emit: bool = True) -> AgentRun:
    """Apply a validated state change and emit a durable event.

    Importing `emit_event` here avoids a circular import with the event module.
    """
    from app.agent_runtime.events import emit_event

    if not can_transition(run.state, target):
        raise ApiError(409, f"Invalid task state transition: {run.state} -> {target}")
    previous = run.state
    run.state = target
    run.updated_at = now()
    if target == RUNNING and not run.started_at:
        run.started_at = now()
    if target in TERMINAL:
        run.completed_at = now()
        # Persist the real elapsed time so the workspace never shows an invented
        # latency. Approval waits and planning-stage failures are included.
        start_ref = run.started_at or run.created_at
        if start_ref:
            try:
                started = datetime.fromisoformat(start_ref.replace("Z", "+00:00"))
                ended = datetime.fromisoformat(run.completed_at.replace("Z", "+00:00"))
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                if ended.tzinfo is None:
                    ended = ended.replace(tzinfo=timezone.utc)
                run.duration_ms = max(0, round((ended - started).total_seconds() * 1000))
            except (ValueError, TypeError):
                pass
    db.flush()
    if emit:
        emit_event(db, run=run, event_type=event_type or f"RUN_{target}", data={"from": previous, **(data or {})})
    return run


def is_terminal(state: str) -> bool:
    return state in TERMINAL


def stale_seconds(timestamp: str | None) -> float:
    if not timestamp:
        return 0.0
    try:
        moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - moment).total_seconds())
    except (ValueError, TypeError):
        return 0.0
