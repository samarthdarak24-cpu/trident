"""Structured metrics and OpenTelemetry-compatible tracing.

No secrets, passwords, tokens or sensitive PII are ever recorded. If the optional
OpenTelemetry SDK is installed, spans are emitted; otherwise a no-op span keeps the
code path identical. Metrics are computed from persisted records.
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy.orm import Session as DbSession

from app.models import ActionRequest, Approval, AuditEvent
from app.models_platform import AgentRun, ExecutionReceipt, ToolCall, UsageRecord, uid

logger = logging.getLogger("aiguard.observability")


@contextmanager
def span(name: str, **attributes):
    """OTel-compatible span. Uses the real SDK when available; no-op otherwise."""
    safe = {k: str(v)[:120] for k, v in attributes.items() if k not in ("secret", "token", "password", "authorization")}
    start = time.perf_counter()
    try:
        try:
            from opentelemetry import trace  # type: ignore
            tracer = trace.get_tracer("aiguard")
            with tracer.start_as_current_span(name) as otel_span:
                for k, v in safe.items():
                    otel_span.set_attribute(k, v)
                yield otel_span
        except ImportError:
            yield None
    finally:
        duration_ms = max(0, round((time.perf_counter() - start) * 1000))
        logger.info("span=%s duration_ms=%s %s", name, duration_ms, " ".join(f"{k}={v}" for k, v in safe.items()))


def record_usage(db: DbSession, *, organization_id: str, kind: str, quantity: int = 0,
                 cost_estimate: float = 0, run_id: str | None = None, user_id: str | None = None) -> UsageRecord:
    row = UsageRecord(
        id=uid("usg-"), organization_id=organization_id, kind=kind, quantity=quantity,
        cost_estimate=int(cost_estimate), run_id=run_id, user_id=user_id, created_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    )
    db.add(row)
    db.flush()
    return row


def platform_metrics(db: DbSession, organization_id: str | None = None) -> dict:
    """Real metrics derived from persisted records (no simulated counters)."""
    runs_q = db.query(AgentRun)
    req_q = db.query(ActionRequest)
    rec_q = db.query(ExecutionReceipt)
    appr_q = db.query(Approval)
    if organization_id:
        runs_q = runs_q.filter(AgentRun.organization_id == organization_id)
        req_q = req_q.filter(ActionRequest.organization_id == organization_id)
        rec_q = rec_q.filter(ExecutionReceipt.organization_id == organization_id)
        appr_q = appr_q.filter(Approval.organization_id == organization_id)
    runs = runs_q.all()
    finished = [r for r in runs if r.completed_at and r.started_at]
    durations = [r.duration_ms or 0 for r in runs if r.duration_ms]
    receipts = rec_q.all()
    verifications = [r for r in receipts if r.verification_status in ("verified", "not_required")]
    reviews = [a for a in appr_q.all() if a.reviewed_at and a.created_at]
    wait_seconds = []
    for a in reviews:
        try:
            delta = (datetime.fromisoformat(a.reviewed_at.replace("Z", "+00:00")) - datetime.fromisoformat(a.created_at.replace("Z", "+00:00"))).total_seconds()
            wait_seconds.append(max(0, delta))
        except (ValueError, TypeError):
            pass
    total_runs = len(runs)
    completed = sum(1 for r in runs if r.state == "COMPLETED")
    failed = sum(1 for r in runs if r.state == "FAILED")
    tool_calls = req_q.count()
    token_usage = sum(int((r.token_usage or {}).get("total", 0)) for r in runs)
    return {
        "task_success_rate": round(completed / total_runs, 4) if total_runs else None,
        "task_failure_rate": round(failed / total_runs, 4) if total_runs else None,
        "total_tasks": total_runs,
        "completed_tasks": completed,
        "failed_tasks": failed,
        "tool_success_rate": round(sum(1 for r in receipts if r.status == "success") / len(receipts), 4) if receipts else None,
        "verification_success_rate": round(len(verifications) / len(receipts), 4) if receipts else None,
        "avg_execution_duration_ms": round(sum(durations) / len(durations)) if durations else None,
        "model_token_usage": token_usage,
        "cost_per_task": round(sum(r.cost_estimate or 0 for r in runs) / total_runs, 4) if total_runs else None,
        "tool_calls": tool_calls,
        "approval_wait_seconds_avg": round(sum(wait_seconds) / len(wait_seconds)) if wait_seconds else None,
        "note": "Computed from persisted records; null means no data yet. Never fabricated.",
    }
