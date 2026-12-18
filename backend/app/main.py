"""AIGuard FastAPI application entrypoint."""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from collections import defaultdict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import api_router
from app.ai_agents.langgraph_adapter import ensure_langgraph_agent
from app.core.config import settings
from app.core.exceptions import ApiError, api_error_handler
from app.core.security import ROLES, cleanup_expired_sessions  # noqa: F401  (documents the role set at import time)
from app.database import SessionLocal, init_db
from app.services import (
    ensure_agent_workspace, ensure_org_agent, expire_stale_approvals,
    repair_legacy_seed_metadata, seed_database,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("aiguard")
_hits: dict[str, list[float]] = defaultdict(list)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    issues = settings.production_issues
    if issues:
        # Fail closed before serving traffic with weak production configuration.
        raise RuntimeError("Production configuration is invalid: " + "; ".join(issues))
    init_db()
    db = SessionLocal()
    try:
        seeded = seed_database(db)
        # Existing databases were seeded by older versions with inconsistent
        # policy attribution, reasons and hashes. Repair those demo rows in
        # place; live records and the audit hash chain are untouched.
        repair_legacy_seed_metadata(db)
        ensure_langgraph_agent(db)
        ensure_agent_workspace(db)
        # Idempotently guarantee every organization has the governed agent needed
        # by the run gateway. Pre-seeded/demo tenants previously missed this and
        # every tool call failed closed with AGENT_NOT_FOUND.
        try:
            from app.models import Organization
            for org_row in db.query(Organization).all():
                ensure_org_agent(db, org_row.id)
        except Exception as exc:
            logger.warning("Per-organization governed agent bootstrap skipped: %s", exc)
        expire_stale_approvals(db)
        try:
            cleanup_expired_sessions(db)
        except Exception as exc:
            logger.warning("Expired session cleanup skipped: %s", exc)
        if seeded:
            logger.info("Seeded the demo organization, users, agents, tools and audit history.")
        # Autonomous platform bootstrap: evaluator tenant + per-org governed agent.
        try:
            from app.services import ensure_evaluator_workspace
            ensure_evaluator_workspace(db)
        except Exception as exc:  # bootstrap must not prevent a healthy startup
            logger.warning("Evaluator workspace bootstrap skipped: %s", exc)
        try:
            from app.tool_bootstrap import load_all
            loaded = load_all(db)
            if any(v for v in loaded.values()):
                logger.info("Restored dynamic tenant tools: %s", {k: sum(v.values()) for k, v in loaded.items()})
        except Exception as exc:
            logger.warning("Dynamic tool restoration skipped: %s", exc)
        try:
            from app.agent_runtime.reliability import recover_stale_runs
            recovered = recover_stale_runs(db)
            if recovered:
                logger.warning("Recovered %s interrupted agent run(s).", recovered)
        except Exception as exc:
            logger.warning("Run recovery skipped: %s", exc)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AIGuard API",
    description="AI Agent Security & Governance Gateway. Deterministic policy before tool execution, human approval for sensitive actions, tamper-evident audit.",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

def _cors_headers(request: Request) -> dict[str, str]:
    origin = request.headers.get("origin")
    if origin and origin in settings.client_origins:
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        }
    return {}


_AUTH_RATE_PATHS = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
)


@app.middleware("http")
async def request_guard(request: Request, call_next):
    correlation_id = request.headers.get("x-correlation-id") or "cor-" + uuid.uuid4().hex[:8]
    request.state.correlation_id = correlation_id
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin not in settings.client_origins:
            return JSONResponse(status_code=403, content={"error": "Origin is not allowed.", "correlation_id": correlation_id}, headers=_cors_headers(request))
        if request.headers.get("content-length") and int(request.headers["content-length"]) > 256 * 1024:
            return JSONResponse(status_code=413, content={"error": "Request body too large.", "correlation_id": correlation_id}, headers=_cors_headers(request))
    if settings.environment != "test" and not request.url.path.startswith(("/api/docs", "/api/openapi.json", "/api/v1/system/health")):
        key = f"{request.client.host if request.client else 'unknown'}:{request.url.path}"
        cutoff = time.time() - 60
        bucket = [t for t in _hits[key] if t > cutoff]
        bucket.append(time.time())
        _hits[key] = bucket
        limit = 15 if request.url.path in _AUTH_RATE_PATHS else settings.rate_limit_per_minute
        if len(bucket) > limit:
            return JSONResponse(status_code=429, content={"error": "Too many requests — wait a moment and try again.", "correlation_id": correlation_id}, headers=_cors_headers(request))
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.client_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_exception_handler(ApiError, api_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(x) for x in first.get("loc", []) if x != "body")
    return JSONResponse(
        status_code=422,
        content={"error": f"Invalid request: {location} {first.get('msg', 'validation failed')}".strip(), "correlation_id": getattr(request.state, "correlation_id", None)},
    )


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error [%s]", getattr(request.state, "correlation_id", "-"))
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "correlation_id": getattr(request.state, "correlation_id", None)},
        headers=_cors_headers(request),
    )


app.include_router(api_router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def root():
    return {"service": "aiguard-api", "version": "2.0.0", "docs": "/api/docs", "health": "/api/v1/system/health"}
