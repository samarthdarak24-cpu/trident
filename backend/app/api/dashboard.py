"""Dashboard aggregates consumed by the Overview page."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.core.security import get_current_user
from app.database import get_db
from app.models import ActionRequest
from app.platform_security import org_id
from app.serializers import request_dict
from app.services import dashboard_summary, dashboard_trends

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    return dashboard_summary(db, org_id(user))


@router.get("/trends")
def trends(user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    return dashboard_trends(db, org_id(user))


@router.get("/activity")
def activity(user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = (
        db.query(ActionRequest)
        .filter(ActionRequest.organization_id == org_id(user))
        .order_by(desc(ActionRequest.created_at))
        .limit(8)
        .all()
    )
    return [request_dict(r) for r in rows]
