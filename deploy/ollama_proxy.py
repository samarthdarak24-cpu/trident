"""Authenticated loopback-only proxy for local Ollama (127.0.0.1:11434).

Binds strictly to 127.0.0.1, requires a high-entropy Bearer token (OLLAMA_AUTH_TOKEN),
allows only GET /health, GET /api/tags, and POST /api/chat, enforces request size and
concurrency limits, and never logs request bodies or authorization headers.
"""
from __future__ import annotations

import asyncio
import hmac
import logging
import os
import time
from typing import Callable

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
import uvicorn

OLLAMA_UPSTREAM = "http://127.0.0.1:11434"
ALLOWED_ROUTES = {("GET", "/api/tags"), ("POST", "/api/chat")}
MAX_REQUEST_BYTES = int(os.getenv("OLLAMA_PROXY_MAX_BYTES", str(256 * 1024)))
UPSTREAM_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_PROXY_TIMEOUT_SECONDS", "120"))
MAX_CONCURRENCY = int(os.getenv("OLLAMA_PROXY_MAX_CONCURRENCY", "4"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("aiguard.ollama_proxy")


def _authorized(auth_header: str | None, expected_token: str) -> bool:
    if not expected_token or not auth_header:
        return False
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False
    return hmac.compare_digest(parts[1].strip(), expected_token)


def create_proxy_app(
    *,
    token: str | None = None,
    upstream_url: str = OLLAMA_UPSTREAM,
    transport: httpx.AsyncBaseTransport | None = None,
    max_bytes: int = MAX_REQUEST_BYTES,
    timeout_seconds: float = UPSTREAM_TIMEOUT_SECONDS,
    max_concurrency: int = MAX_CONCURRENCY,
) -> FastAPI:
    expected = (token if token is not None else os.getenv("OLLAMA_AUTH_TOKEN", "")).strip()
    if not expected:
        raise RuntimeError("OLLAMA_AUTH_TOKEN must be set before starting the Ollama proxy.")

    app = FastAPI(title="AIGuard Ollama Proxy", docs_url=None, redoc_url=None, openapi_url=None)
    semaphore = asyncio.Semaphore(max(1, max_concurrency))

    @app.get("/health")
    async def health():
        return {"ok": True, "service": "aiguard-ollama-proxy"}

    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
    async def proxy(request: Request, full_path: str):
        started = time.perf_counter()
        path = "/" + full_path.lstrip("/")
        method = request.method.upper()

        if not _authorized(request.headers.get("authorization"), expected):
            logger.info("%s %s -> 401 (unauthorized)", method, path)
            return JSONResponse(
                status_code=401,
                content={"error": "Unauthorized"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        if (method, path) not in ALLOWED_ROUTES:
            logger.info("%s %s -> 403 (disallowed route)", method, path)
            return JSONResponse(status_code=403, content={"error": "Route or method not allowed"})

        body = await request.body()
        if len(body) > max_bytes:
            logger.info("%s %s -> 413 (payload too large)", method, path)
            return JSONResponse(status_code=413, content={"error": "Request payload too large"})

        async with semaphore:
            try:
                async with httpx.AsyncClient(
                    base_url=upstream_url,
                    timeout=timeout_seconds,
                    transport=transport,
                ) as client:
                    headers = {}
                    content_type = request.headers.get("content-type")
                    if content_type:
                        headers["content-type"] = content_type
                    upstream_resp = await client.request(method, path, content=body if body else None, headers=headers)
            except httpx.TimeoutException:
                ms = int((time.perf_counter() - started) * 1000)
                logger.warning("%s %s -> 504 (%dms)", method, path, ms)
                return JSONResponse(status_code=504, content={"error": "Local Ollama request timed out"})
            except httpx.HTTPError:
                ms = int((time.perf_counter() - started) * 1000)
                logger.warning("%s %s -> 502 (%dms)", method, path, ms)
                return JSONResponse(status_code=502, content={"error": "Local Ollama service unavailable"})

        ms = int((time.perf_counter() - started) * 1000)
        logger.info("%s %s -> %d (%dms)", method, path, upstream_resp.status_code, ms)
        media_type = upstream_resp.headers.get("content-type", "application/json")
        return Response(content=upstream_resp.content, status_code=upstream_resp.status_code, media_type=media_type)

    return app


def main() -> None:
    port = int(os.getenv("OLLAMA_PROXY_PORT", "11435"))
    app = create_proxy_app()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
