"""Server-Sent Events for live gateway activity.

The stream is a database tail, not an in-process pub/sub bus. Every new
``audit_events`` row (the same tamper-evident record that powers the Audit
Center) is pushed to connected clients. This survives worker restarts, works
across multiple Uvicorn workers, and never invents activity: if nothing is in
the database, nothing is streamed.

Reconnect semantics
-------------------
``EventSource`` reconnects automatically and sends ``Last-Event-ID``. We also
accept ``?last=<sequence>`` for manual reconnects. A ``ready`` event reports the
current chain head so the UI can show "live" honestly. A comment heartbeat keeps
proxies from closing an idle connection.
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import desc

from app.agent_runtime.events import metadata_frame as run_metadata_frame
from app.agent_runtime.events import sse_frame as run_sse_frame
from app.core.exceptions import ApiError
from app.core.security import get_current_user
from app.database import SessionLocal
from app.models import AuditEvent, User
from app.models_platform import AgentRun, RunEvent
from app.serializers import audit_dict

router = APIRouter(prefix="/events", tags=["events"])

POLL_SECONDS = 1.2
HEARTBEAT_SECONDS = 15.0
MAX_BATCH = 100
KEEPALIVE_LIMIT_SECONDS = 60 * 30  # ask the browser to reconnect after 30 minutes
_TERMINAL_EVENTS = ("audit.verified", "security.run", "approval.decided", "report.exported")


def _head_sequence(db, organization_id: str) -> int:
    row = (
        db.query(AuditEvent)
        .filter(AuditEvent.organization_id == organization_id)
        .order_by(desc(AuditEvent.sequence_number))
        .first()
    )
    return row.sequence_number if row else 0


def _event_frame(event) -> str:
    payload = audit_dict(event)
    return (
        f"id: {event.sequence_number}\n"
        f"event: audit\n"
        f"data: {json.dumps(payload, separators=(',', ':'), default=str)}\n\n"
    )


def _metadata_frame(event_name: str, payload: dict) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload, separators=(',', ':'), default=str)}\n\n"


@router.get("/stream")
async def stream(
    request: Request,
    last: int | None = Query(default=None, ge=0, description="Last audit sequence already seen"),
    user: User = Depends(get_current_user),
):
    """Stream every new audit event for the caller's organization."""
    organization_id = user.organization_id
    header_last = request.headers.get("last-event-id")
    try:
        start = int(header_last) if header_last not in (None, "") else last
    except (TypeError, ValueError):
        start = None

    async def generator():
        loop = asyncio.get_running_loop()
        last_sent = 0
        with SessionLocal() as db:
            head = _head_sequence(db, organization_id)
        if start is None:
            last_sent = head
        else:
            last_sent = max(0, min(start, head))

        yield _metadata_frame(
            "ready",
            {
                "connected": True,
                "organization_id": organization_id,
                "mode": "db-tail",
                "head": head,
                "replayed_from": last_sent,
                "poll_seconds": POLL_SECONDS,
                "note": "Live events come from persisted audit records, not simulated traffic.",
            },
        )
        started = loop.time()
        last_heartbeat = started

        while True:
            if await request.is_disconnected():
                break
            frames: list[str] = []
            try:
                with SessionLocal() as db:
                    rows = (
                        db.query(AuditEvent)
                        .filter(
                            AuditEvent.organization_id == organization_id,
                            AuditEvent.sequence_number > last_sent,
                        )
                        .order_by(AuditEvent.sequence_number)
                        .limit(MAX_BATCH)
                        .all()
                    )
                    if rows:
                        frames = [_event_frame(row) for row in rows]
                        last_sent = rows[-1].sequence_number
            except Exception as exc:  # a transient DB error must not kill the stream
                frames = [_metadata_frame("stream_error", {"error": type(exc).__name__, "retrying": True})]

            for frame in frames:
                yield frame

            now_loop = loop.time()
            if now_loop - last_heartbeat >= HEARTBEAT_SECONDS:
                yield f": heartbeat {int(now_loop - started)}s\n\n"
                last_heartbeat = now_loop
            if now_loop - started >= KEEPALIVE_LIMIT_SECONDS:
                # Browser EventSource reconnects immediately using Last-Event-ID.
                yield _metadata_frame("reconnect", {"after_seconds": KEEPALIVE_LIMIT_SECONDS})
                break
            await asyncio.sleep(POLL_SECONDS)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/runs/{run_id}")
async def run_stream(
    run_id: str,
    request: Request,
    last: int | None = Query(default=None, ge=0, description="Last run event sequence already seen"),
    user: User = Depends(get_current_user),
):
    """Stream AIGuard custom SSE lifecycle events for one run (persisted DB tail).

    The envelope is AG-UI-shaped but not AG-UI 1.0 compliant; see docs/EVENT_PROTOCOL.md.

    Tenant-scoped: a caller can only stream runs in their own organization.
    Reconnect with Last-Event-ID or ?last=. No event is emitted without a stored row.
    """
    with SessionLocal() as db:
        run = db.get(AgentRun, run_id)
        if not run or run.organization_id != user.organization_id:
            raise ApiError(404, "Run not found")
        if run.user_id != user.id and user.role not in ("admin", "platform_admin", "company_admin", "evaluator"):
            raise ApiError(404, "Run not found")
        head_row = (
            db.query(RunEvent)
            .filter(RunEvent.run_id == run_id)
            .order_by(desc(RunEvent.sequence))
            .first()
        )
        head = head_row.sequence if head_row else 0
        state = run.state

    header_last = request.headers.get("last-event-id")
    try:
        start = int(header_last) if header_last not in (None, "") else last
    except (TypeError, ValueError):
        start = None

    async def generator():
        loop = asyncio.get_running_loop()
        last_sent = head if start is None else max(0, min(start, head))
        yield run_metadata_frame("ready", {
            "connected": True, "runId": run_id, "state": state,
            "mode": "db-tail", "protocol": "aiguard-custom-sse", "ag_ui_compliant": False,
            "head": head, "replayed_from": last_sent,
            "note": "Lifecycle events are persisted before being streamed. Custom envelope, not AG-UI 1.0.",
        })
        started = loop.time()
        last_heartbeat = started
        while True:
            if await request.is_disconnected():
                break
            try:
                with SessionLocal() as db:
                    rows = (
                        db.query(RunEvent)
                        .filter(RunEvent.run_id == run_id, RunEvent.sequence > last_sent)
                        .order_by(RunEvent.sequence)
                        .limit(MAX_BATCH)
                        .all()
                    )
                    for row in rows:
                        yield run_sse_frame(row)
                    if rows:
                        last_sent = rows[-1].sequence
            except Exception as exc:
                yield run_metadata_frame("stream_error", {"error": type(exc).__name__, "retrying": True})
            now_loop = loop.time()
            if now_loop - last_heartbeat >= HEARTBEAT_SECONDS:
                yield f": heartbeat {int(now_loop - started)}s\n\n"
                last_heartbeat = now_loop
            if now_loop - started >= KEEPALIVE_LIMIT_SECONDS:
                yield run_metadata_frame("reconnect", {"after_seconds": KEEPALIVE_LIMIT_SECONDS})
                break
            await asyncio.sleep(POLL_SECONDS)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
