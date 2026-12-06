"""Uniform error envelope: {"error": {"code", "message", "request_id"}}.

DomainError subclasses map via their class attrs. RequestValidationError maps
to 422. StarletteHTTPException keeps its status. Anything else is a generic
500 — stack traces and vendor payloads NEVER reach the client.
Registered only from composition/app_factory.py (SPE).
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from backend.domain.exceptions import DomainError


def _envelope(request: Request, code: str, message: str, status_code: int) -> JSONResponse:
    request_id: Any = getattr(request.state, "request_id", None)
    body = {"error": {"code": code, "message": message, "request_id": request_id}}
    return JSONResponse(status_code=status_code, content=body)


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    return _envelope(request, exc.code, exc.message, exc.status_code)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return _envelope(request, "validation_error", "Request validation failed", 422)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return _envelope(request, "http_error", str(exc.detail), exc.status_code)


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return _envelope(request, "internal_error", "Internal server error", 500)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, domain_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
