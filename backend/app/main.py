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
from app.core.config import settings
from app.core.exceptions import ApiError, api_error_handler
from app.core.security import ROLES  # noqa: F401  (documents the role set at import time)
from app.database import SessionLocal, init_db
from app.services import expire_stale_approvals, seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("aiguard")
_hits: dict[str, list[float]] = defaultdict(list)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seeded = seed_database(db)
        expire_stale_approvals(db)
        if seeded:
            logger.info("Seeded the demo organization, users, agents, tools and audit history.")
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.client_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_guard(request: Request, call_next):
    correlation_id = request.headers.get("x-correlation-id") or "cor-" + uuid.uuid4().hex[:8]
    request.state.correlation_id = correlation_id
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin not in settings.client_origins:
            return JSONResponse(status_code=403, content={"error": "Origin is not allowed.", "correlation_id": correlation_id})
        if request.headers.get("content-length") and int(request.headers["content-length"]) > 256 * 1024:
            return JSONResponse(status_code=413, content={"error": "Request body too large.", "correlation_id": correlation_id})
    if settings.environment != "test" and not request.url.path.startswith(("/api/docs", "/api/openapi.json", "/api/v1/system/health")):
        key = f"{request.client.host if request.client else 'unknown'}:{request.url.path}"
        cutoff = time.time() - 60
        bucket = [t for t in _hits[key] if t > cutoff]
        bucket.append(time.time())
        _hits[key] = bucket
        if len(bucket) > settings.rate_limit_per_minute:
            return JSONResponse(status_code=429, content={"error": "Too many requests — wait a moment and try again.", "correlation_id": correlation_id})
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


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
    return JSONResponse(status_code=500, content={"error": "Internal server error", "correlation_id": getattr(request.state, "correlation_id", None)})


app.include_router(api_router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def root():
    return {"service": "aiguard-api", "version": "2.0.0", "docs": "/api/docs", "health": "/api/v1/system/health"}
