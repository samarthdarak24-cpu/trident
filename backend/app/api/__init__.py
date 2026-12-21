"""API v1 router aggregation."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.ai_agents import router as ai_agents_router
from app.api.approvals import router as approvals_router
from app.api.audit import audit_router, reports_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.events import router as events_router
from app.api.gateway import gateway as gateway_router
from app.api.gateway import requests_router
from app.api.health import router as health_router
from app.api.nl import router as nl_router
from app.api.integrations import router as integrations_router
from app.api.policies import router as policies_router
from app.api.registry import router as registry_router
from app.api.runs import router as runs_router
from app.api.connectors import router as connectors_router
from app.api.evaluations import router as evaluations_router
from app.api.accounts import router as accounts_router
from app.api.platform_admin import router as platform_admin_router
from app.api.providers import router as providers_router
from app.api.testing_lab import router as testing_router
from app.api.users import notifications_router, users_router
from app.api.workspace import router as workspace_router

api_router = APIRouter()
for router in (
    auth_router, health_router, dashboard_router, registry_router, policies_router,
    gateway_router, requests_router, approvals_router, audit_router, reports_router,
    testing_router, users_router, notifications_router, ai_agents_router, workspace_router,
    events_router, integrations_router, runs_router, connectors_router, evaluations_router,
    accounts_router, platform_admin_router, providers_router, nl_router,
):
    api_router.include_router(router)
