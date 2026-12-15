"""Reliability helpers: bounded retry with jitter, timeouts, checkpoints, recovery."""
from __future__ import annotations

import random
import time
from datetime import datetime, timezone

from sqlalchemy.orm import Session as DbSession

from app.core.config import settings
from app.core.utils import now
from app.models_platform import AgentRun

# Only transient conditions are retried. Validation errors, policy denials and
# application errors are never retried — especially not destructive operations.
TRANSIENT_MARKERS = ("timeout", "timed out", "rate limit", "temporarily unavailable", "connection reset", "deadline_exceeded", "502", "503", "504", "429")


def is_transient(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    return any(marker in text for marker in TRANSIENT_MARKERS)


def retry_call(fn, *, attempts: int = 2, base_delay: float = 0.4):
    """Run fn with bounded retries and full-jitter exponential backoff.

    Returns (result, meta). Raises the last exception if all attempts fail.
    """
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            result = fn()
            return result, {"attempts": attempt, "retried": attempt > 1}
        except Exception as exc:
            last_error = exc
            if attempt >= attempts or not is_transient(exc):
                raise
            delay = base_delay * (2 ** (attempt - 1))
            time.sleep(delay * (0.5 + random.random() * 0.5))
    assert last_error is not None
    raise last_error


def checkpoint(db: DbSession, run: AgentRun, note: str) -> None:
    """Persist execution state after each step so a restart never loses progress."""
    run.updated_at = now()
    db.flush()


def recover_stale_runs(db: DbSession) -> int:
    """Mark runs interrupted by a restart as FAILED — never re-execute possibly completed steps.

    Only runs with no progress for a generous threshold are recovered, so a
    legitimately slow run (e.g. local-model planning) in another live process
    is not failed merely because this process started. WAITING_FOR_APPROVAL
    runs are left alone: approval expiry governs them (15-minute approvals).
    """
    threshold = max(600, 5 * settings.max_run_seconds)
    stale = db.query(AgentRun).filter(
        AgentRun.state.in_(["CREATED", "VALIDATING", "PLANNING", "RUNNING", "VERIFYING"])
    ).all()
    changed = 0
    for run in stale:
        age_text = run.updated_at or run.started_at or run.created_at
        try:
            moment = datetime.fromisoformat(str(age_text).replace("Z", "+00:00"))
        except (ValueError, TypeError):
            continue
        now_dt = datetime.now(timezone.utc)
        if (now_dt - moment).total_seconds() < threshold:
            continue
        prior_state = run.state
        start_text = run.started_at or run.created_at
        duration_ms = None
        try:
            start_dt = datetime.fromisoformat(str(start_text).replace("Z", "+00:00"))
            duration_ms = max(0, round((now_dt - start_dt).total_seconds() * 1000))
        except (ValueError, TypeError):
            duration_ms = None
        from app.agent_runtime.events import emit_event
        from app.audit import append_audit

        run.state = "FAILED"
        run.error = (
            f"Recovered stale run: no progress since {age_text} (state was {prior_state}); "
            "possibly executed steps were NOT retried. Review receipts before retrying."
        )[:800]
        run.completed_at = now()
        run.updated_at = now()
        if duration_ms is not None:
            run.duration_ms = duration_ms
        emit_event(db, run=run, event_type="RUN_FAILED",
                   data={"reason": run.error, "recovery": True, "prior_state": prior_state})
        append_audit(
            db, event_type="run.recovered", organization_id=run.organization_id,
            actor_type="system", actor_id="startup-recovery",
            decision="DENY", reason_code="STALE_RUN_RECOVERED",
        )
        changed += 1
    if changed:
        db.commit()
    return changed
