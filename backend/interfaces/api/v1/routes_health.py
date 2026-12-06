"""Operational probes (unversioned by design — orchestrators hit them raw):

GET /healthz  liveness. Always {"status": "ok"} while the process is up.
GET /readyz   readiness. 200 with per-component flags; status flips to
              "degraded" (still HTTP 200 in B1) when a dependency is down,
              so `docker compose ps` + this body tell the whole story
              without a 503 masking which component failed. Every check is
              TCP/timeout-bounded so /readyz can never hang the gate.
"""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from backend.core.config import Settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = "ok"


class ReadyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str
    components: dict[str, bool]


@router.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    return HealthResponse()


@router.get("/readyz", response_model=ReadyResponse)
async def readyz(request: Request) -> ReadyResponse:
    settings: Settings = request.app.state.settings
    redis_ok, kafka_ok, ollama_ok = await asyncio.gather(
        _check_redis(settings),
        _check_tcp_url(f"tcp://{settings.kafka_bootstrap_servers.split(',')[0]}", settings),
        _check_tcp_url(settings.ollama_base_url, settings, default_port=11434),
    )
    components = {
        "redis": redis_ok,
        "kafka": kafka_ok,
        # Registry exists (empty) from B1; populated by drivers in B5.
        "drivers": True,
        "ollama": ollama_ok,
    }
    status = "ready" if all(components.values()) else "degraded"
    return ReadyResponse(status=status, components=components)


async def _check_redis(settings: Settings) -> bool:
    try:
        import redis.asyncio as redis_asyncio

        client = redis_asyncio.from_url(
            settings.redis_url,
            socket_connect_timeout=settings.readiness_timeout_seconds,
            socket_timeout=settings.readiness_timeout_seconds,
        )
        try:
            # redis-py's stub unions ping()'s return as bool | Awaitable[bool]
            # (sync/async overloads), which mypy --strict cannot await blindly.
            return bool(await client.ping())  # type: ignore[misc]
        finally:
            await client.aclose()
    except Exception:  # noqa: BLE001 - a probe must degrade, never raise
        return False


async def _check_tcp_url(url: str, settings: Settings, default_port: int = 80) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname or "localhost"
    port = parsed.port or default_port
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=settings.readiness_timeout_seconds,
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:  # noqa: BLE001 - a probe must degrade, never raise
        return False
