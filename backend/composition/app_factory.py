"""App factory (SPE): the ONLY place FastAPI() is constructed.

Wires middleware (request-id, CORS-locked-to-settings), the uniform error
envelope, the health router, and Prometheus instrumentation (/metrics).
Architecture test fails CI if FastAPI() appears anywhere else.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from backend.composition.lifespan import lifespan
from backend.core.config import Settings, load_settings
from backend.core.logging import configure_logging
from backend.interfaces.api.v1.routes_assistant import router as assistant_router
from backend.interfaces.api.v1.routes_drift import router as drift_router
from backend.interfaces.api.v1.routes_health import router as health_router
from backend.interfaces.api.v1.routes_inventory import router as inventory_router
from backend.interfaces.api.v1.routes_requests import router as requests_router
from backend.interfaces.api.v1.routes_stream import router as stream_router
from backend.interfaces.api.v1.routes_wifi import router as wifi_router
from backend.interfaces.errors import register_exception_handlers
from backend.interfaces.middleware.request_id import RequestIdMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or load_settings()
    configure_logging(resolved.log_level)

    app = FastAPI(
        title="IT Infrastructure Management Platform",
        version="0.1.0",
        lifespan=lifespan,
        openapi_tags=[
            {"name": "health", "description": "Liveness/readiness probes and metrics."},
            {
                "name": "inventory",
                "description": "Managed-node inventory, node detail, and relationships.",
            },
            {
                "name": "requests",
                "description": "Provisioning requests: submit, approve, reject, poll.",
            },
            {
                "name": "drift",
                "description": "Drift findings and resolution (accept actual / enforce desired).",
            },
            {
                "name": "stream",
                "description": "Server-Sent Events: live metrics and domain events.",
            },
            {
                "name": "assistant",
                "description": "Advisory LLM proposals — never execute directly.",
            },
            {
                "name": "wifi",
                "description": "Wi-Fi client discovery and live join/leave stream.",
            },
        ],
    )
    app.state.settings = resolved

    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(assistant_router)
    app.include_router(drift_router)
    app.include_router(inventory_router)
    app.include_router(requests_router)
    app.include_router(stream_router)
    app.include_router(wifi_router)

    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
    return app
