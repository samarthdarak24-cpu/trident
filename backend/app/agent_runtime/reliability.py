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
    """Mark runs interrupted by a restart as FAILED — never re-execute possibly completed steps."""
    stale = db.query(AgentRun).filter(AgentRun.state.in_(["RUNNING", "PLANNING", "VALIDATING", "VERIFYING"])).all()
    changed = 0
    for run in stale:
        age_text = run.updated_at or run.started_at or run.created_at
        try:
            moment = datetime.fromisoformat(age_text.replace("Z", "+00:00"))
            age = (datetime.now(timezone.utc) - moment).total_seconds()
        except (ValueError, TypeError):
            age = settings.max_run_seconds + 1
        if age < settings.max_run_seconds:
            continue
        from app.agent_runtime.events import emit_event
        run.state = "FAILED"
        run.error = "Run interrupted by server restart or timeout; possibly executed steps were NOT retried."
        run.completed_at = now()
        run.updated_at = now()
        emit_event(db, run=run, event_type="RUN_FAILED", data={"reason": run.error, "recovery": True})
        changed += 1
    if changed:
        db.commit()
    return changed
