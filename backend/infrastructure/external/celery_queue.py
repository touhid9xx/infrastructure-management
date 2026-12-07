"""Celery app factory + TaskQueuePort adapter (Redis broker DB 1).

Task bodies live in composition/worker.py (they need the container);
this module registers thin wrappers so infrastructure never imports
composition. Retry policy: autoretry with exponential backoff applies
only to transient OS/connection errors escaping the use cases — terminal
driver failures are marked FAILED by execute_request and not retried.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Mapping
from typing import Any, cast

from celery import Celery

EXECUTE_REQUEST_TASK = "execute_request"
RECONCILE_NODE_TASK = "reconcile_node"
RECONCILE_ALL_TASK = "reconcile_all_nodes"
DISCOVER_WIFI_ALL_TASK = "discover_wifi_all"

RECONCILE_INTERVAL_SECONDS = 300.0
WIFI_DISCOVERY_INTERVAL_SECONDS = 30.0


def create_celery_app(broker_url: str, result_backend: str) -> Celery:
    app = Celery("infra", broker=broker_url, backend=result_backend)
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
        beat_schedule={
            "reconcile-all-nodes": {
                "task": RECONCILE_ALL_TASK,
                "schedule": RECONCILE_INTERVAL_SECONDS,
            },
            "discover-wifi-clients": {
                "task": DISCOVER_WIFI_ALL_TASK,
                "schedule": WIFI_DISCOVERY_INTERVAL_SECONDS,
            },
        },
    )
    return app


def register_tasks(
    app: Celery,
    execute_fn: Callable[[str], Coroutine[Any, Any, dict[str, str]]],
    reconcile_fn: Callable[[str], Coroutine[Any, Any, dict[str, Any]]],
    reconcile_all_fn: Callable[[], Coroutine[Any, Any, dict[str, Any]]],
    discover_all_fn: Callable[[], Coroutine[Any, Any, dict[str, Any]]],
) -> None:
    @app.task(  # type: ignore[untyped-decorator]
        name=EXECUTE_REQUEST_TASK,
        bind=True,
        autoretry_for=(OSError, ConnectionError),
        max_retries=3,
        retry_backoff=True,
        retry_jitter=True,
    )
    def _execute_request(self: Any, request_id: str) -> dict[str, str]:
        return asyncio.run(execute_fn(request_id))

    @app.task(  # type: ignore[untyped-decorator]
        name=RECONCILE_NODE_TASK,
        bind=True,
        autoretry_for=(OSError, ConnectionError),
        max_retries=3,
        retry_backoff=True,
        retry_jitter=True,
    )
    def _reconcile_node(self: Any, node_id: str) -> dict[str, Any]:
        return asyncio.run(reconcile_fn(node_id))

    @app.task(name=RECONCILE_ALL_TASK)  # type: ignore[untyped-decorator]
    def _reconcile_all() -> dict[str, Any]:
        return asyncio.run(reconcile_all_fn())

    @app.task(name=DISCOVER_WIFI_ALL_TASK)  # type: ignore[untyped-decorator]
    def _discover_wifi_all() -> dict[str, Any]:
        return asyncio.run(discover_all_fn())


class CeleryTaskQueue:
    """TaskQueuePort over a Celery app (send_task by registered name)."""

    def __init__(self, celery_app: Celery) -> None:
        self._app = celery_app

    async def enqueue(self, task_name: str, payload: Mapping[str, Any]) -> str:
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None, lambda: self._app.send_task(task_name, kwargs=dict(payload))
        )
        await self._refresh_queue_depth()
        return str(result.id)

    async def _refresh_queue_depth(self) -> None:
        """Best-effort celery_queue_depth gauge from the broker list length."""
        try:
            broker_url = getattr(self._app.conf, "broker_url", None)
            if not isinstance(broker_url, str) or not broker_url.startswith("redis"):
                return
            import redis.asyncio as redis_asyncio

            from backend.core.metrics import set_celery_queue_depth

            client = redis_asyncio.from_url(broker_url)
            try:
                depth = await cast(Awaitable[int], client.llen("celery"))
                set_celery_queue_depth(int(depth))
            finally:
                await client.aclose()
        except Exception:  # noqa: BLE001 - metrics must never break enqueue
            return
