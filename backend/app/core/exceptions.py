"""Typed API errors and the FastAPI exception handler."""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status_code: int, message: str, **extra):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.extra = extra


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    body = {"error": exc.message, **exc.extra}
    if correlation_id:
        body["correlation_id"] = correlation_id
    return JSONResponse(status_code=exc.status_code, content=body)
