"""Dashboard aggregates consumed by the Overview page."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.core.security import get_current_user
from app.database import get_db
from app.models import ActionRequest
from app.serializers import request_dict
from app.services import dashboard_summary, dashboard_trends

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(_user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    return dashboard_summary(db)


@router.get("/trends")
def trends(_user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    return dashboard_trends(db)


@router.get("/activity")
def activity(_user=Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = db.query(ActionRequest).order_by(desc(ActionRequest.created_at)).limit(8).all()
    return [request_dict(r) for r in rows]
