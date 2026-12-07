"""FastAPI DI providers. These READ the already-built container from
app.state (attached by composition/lifespan.py) — they never construct
anything. That is what keeps interfaces/ free of infrastructure imports."""

from __future__ import annotations

from typing import Any, cast

from fastapi import Request

from backend.application.ports import (
    CachePort,
    DriftRepositoryPort,
    EventBusPort,
    EventStreamPort,
    InventoryRepositoryPort,
    LlmPort,
    MetricsStreamPort,
    RequestRepositoryPort,
    TaskQueuePort,
    WiFiDiscoveryPort,
)
from backend.core.config import Settings


def get_container(request: Request) -> Any:
    container: Any = getattr(request.app.state, "container", None)
    if container is None:
        raise RuntimeError("Container not initialised: lifespan did not run")
    return container


def get_settings(request: Request) -> Settings:
    settings: Any = getattr(get_container(request), "settings", None)
    if settings is None:
        raise RuntimeError("Settings not present on container")
    return settings  # type: ignore[no-any-return]


def get_inventory_repo(request: Request) -> InventoryRepositoryPort:
    repo: Any = getattr(get_container(request), "inventory_repo", None)
    if repo is None:
        raise RuntimeError("inventory_repo not wired on container")
    return cast(InventoryRepositoryPort, repo)


def get_request_repo(request: Request) -> RequestRepositoryPort:
    repo: Any = getattr(get_container(request), "request_repo", None)
    if repo is None:
        raise RuntimeError("request_repo not wired on container")
    return cast(RequestRepositoryPort, repo)


def get_event_bus(request: Request) -> EventBusPort | None:
    bus: Any = getattr(get_container(request), "event_bus", None)
    return cast(EventBusPort, bus) if bus is not None else None


def get_event_stream(request: Request) -> EventStreamPort:
    stream: Any = getattr(get_container(request), "event_stream", None)
    if stream is None:
        raise RuntimeError("event_stream not wired on container")
    return cast(EventStreamPort, stream)


def get_drift_repo(request: Request) -> DriftRepositoryPort:
    repo: Any = getattr(get_container(request), "drift_repo", None)
    if repo is None:
        raise RuntimeError("drift_repo not wired on container")
    return cast(DriftRepositoryPort, repo)


def get_cache(request: Request) -> CachePort:
    cache: Any = getattr(get_container(request), "cache", None)
    if cache is None:
        raise RuntimeError("cache not wired on container")
    return cast(CachePort, cache)


def get_wifi_scanner(request: Request) -> WiFiDiscoveryPort:
    scanner: Any = getattr(get_container(request), "wifi_scanner", None)
    if scanner is None:
        raise RuntimeError("wifi_scanner not wired on container")
    return cast(WiFiDiscoveryPort, scanner)


def get_llm(request: Request) -> LlmPort:
    llm: Any = getattr(get_container(request), "llm", None)
    if llm is None:
        raise RuntimeError("llm not wired on container")
    return cast(LlmPort, llm)


def get_task_queue(request: Request) -> TaskQueuePort | None:
    queue: Any = getattr(get_container(request), "task_queue", None)
    return cast(TaskQueuePort, queue) if queue is not None else None


def get_metrics_stream(request: Request) -> MetricsStreamPort:
    stream: Any = getattr(get_container(request), "metrics_stream", None)
    if stream is None:
        raise RuntimeError("metrics_stream not wired on container")
    return cast(MetricsStreamPort, stream)
