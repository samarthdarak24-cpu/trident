"""API v1 router aggregation."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.ai_agents import router as ai_agents_router
from app.api.approvals import router as approvals_router
from app.api.audit import audit_router, reports_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.gateway import gateway as gateway_router
from app.api.gateway import requests_router
from app.api.health import router as health_router
from app.api.policies import router as policies_router
from app.api.registry import router as registry_router
from app.api.testing_lab import router as testing_router
from app.api.users import notifications_router, users_router

api_router = APIRouter()
for router in (
    auth_router, health_router, dashboard_router, registry_router, policies_router,
    gateway_router, requests_router, approvals_router, audit_router, reports_router,
    testing_router, users_router, notifications_router, ai_agents_router,
):
    api_router.include_router(router)
