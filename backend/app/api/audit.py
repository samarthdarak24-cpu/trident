"""Audit event search, chain verification, evidence export and report summary."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit, sign_anchor, verify_anchors, verify_chain
from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.core.utils import now
from app.database import get_db
from app.models import AuditAnchor, AuditEvent, User
from app.schemas import AnchorIn
from app.serializers import audit_dict
from app.services import report_payload

audit_router = APIRouter(prefix="/audit", tags=["audit"])
reports_router = APIRouter(prefix="/reports", tags=["reports"])


@audit_router.get("/events")
def list_events(
    q: str | None = None, event_type: str | None = None, decision: str | None = None,
    actor_id: str | None = None, offset: int = 0, limit: int = Query(default=200, ge=1, le=200),
    user: User = Depends(get_current_user), db: DbSession = Depends(get_db),
):
    # Tenant isolation: an organization only ever sees its own audit chain.
    rows = db.query(AuditEvent).filter(AuditEvent.organization_id == user.organization_id).order_by(desc(AuditEvent.sequence_number)).all()
    items = [audit_dict(e) for e in rows]
    if event_type:
        items = [e for e in items if e["event_type"] == event_type]
    if decision:
        items = [e for e in items if e["decision"] == decision]
    if actor_id:
        items = [e for e in items if e["actor_id"] == actor_id]
    if q:
        needle = q.lower()
        items = [e for e in items if needle in str(e).lower()]
    total = len(items)
    offset = max(0, offset)
    return {"items": items[offset:offset + limit], "total": total, "offset": offset, "limit": limit}


@audit_router.get("/events/{event_id}")
def get_event(event_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    event = db.get(AuditEvent, event_id)
    if not event or event.organization_id != user.organization_id:
        raise ApiError(404, "Audit event not found")
    return audit_dict(event)


@audit_router.post("/verify")
def verify(user: User = Depends(require_roles("admin", "analyst")), db: DbSession = Depends(get_db)):
    result = verify_chain(db, "org-1")
    anchors = verify_anchors(db, "org-1")
    ok = result["ok"] and anchors["ok"]
    record = append_audit(
        db, event_type="audit.verified", organization_id="org-1", actor_type="user",
        actor_id=user.id, decision="ALLOW" if ok else "DENY",
        reason_code="CHAIN_VALID" if ok else "CHAIN_BROKEN",
    )
    db.commit()
    return {
        **result, "ok": ok, "anchors": anchors, "verification_event_id": record.id,
        "note": "The verification event itself is appended after this check; verify again to include it. Anchors are signed checkpoints, not an external timestamp.",
    }


def _anchor_dict(anchor: AuditAnchor) -> dict:
    return {
        "id": anchor.id, "sequence_number": anchor.sequence_number,
        "event_hash": anchor.event_hash, "created_at": anchor.created_at,
        "created_by": anchor.created_by, "note": anchor.note,
        "signature": anchor.signature,
        "signature_preview": anchor.signature[:16] + "…",
    }


@audit_router.post("/anchor")
def create_anchor(body: AnchorIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    head = db.query(AuditEvent).filter(AuditEvent.organization_id == "org-1").order_by(desc(AuditEvent.sequence_number)).first()
    if not head:
        raise ApiError(400, "There are no audit events to anchor yet.")
    existing = db.query(AuditAnchor).filter(AuditAnchor.organization_id == "org-1", AuditAnchor.sequence_number == head.sequence_number).first()
    if existing:
        return {**_anchor_dict(existing), "already_anchored": True}
    created_at = now()
    anchor = AuditAnchor(
        organization_id="org-1", sequence_number=head.sequence_number, event_hash=head.event_hash,
        created_at=created_at, created_by=user.display_name, note=(body.note or "")[:200],
    )
    anchor.signature = sign_anchor(
        organization_id=anchor.organization_id, sequence_number=anchor.sequence_number,
        event_hash=anchor.event_hash, created_at=anchor.created_at, note=anchor.note,
    )
    db.add(anchor)
    append_audit(
        db, event_type="audit.anchored", organization_id="org-1", actor_type="user",
        actor_id=user.id, decision="ALLOW", reason_code="CHAIN_ANCHORED",
    )
    db.commit()
    db.refresh(anchor)
    return {**_anchor_dict(anchor), "already_anchored": False}


@audit_router.get("/anchors")
def list_anchors(_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = db.query(AuditAnchor).filter(AuditAnchor.organization_id == "org-1").order_by(AuditAnchor.sequence_number).all()
    return [_anchor_dict(a) for a in rows]


@reports_router.get("/summary")
def summary(_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    return report_payload(db)


@reports_router.post("/export")
def export(body: dict = Body(default={}), user: User = Depends(require_roles("admin", "analyst")), db: DbSession = Depends(get_db)):
    fmt = "csv" if body.get("format") == "csv" else "json"
    rows = [audit_dict(e) for e in db.query(AuditEvent).order_by(AuditEvent.sequence_number).all()]
    append_audit(
        db, event_type="report.exported", organization_id="org-1", actor_type="user",
        actor_id=user.id, decision="ALLOW", reason_code="EXPORT_" + fmt.upper(),
    )
    db.commit()
    if fmt == "csv":
        def esc(value) -> str:
            return '"' + str(value if value is not None else "").replace('"', '""') + '"'

        head = "sequence_number,event_type,actor_id,decision,reason_code,event_hash,created_at"
        lines = [
            ",".join(esc(row.get(key)) for key in ("sequence_number", "event_type", "actor_id", "decision", "reason_code", "event_hash", "created_at"))
            for row in rows
        ]
        return PlainTextResponse(
            head + "\n" + "\n".join(lines),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="aiguard-audit.csv"'},
        )
    return {
        "exported_at": now(), "exported_by": user.email,
        "summary": report_payload(db), "verification": verify_chain(db, "org-1"), "events": rows,
    }
