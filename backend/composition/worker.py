"""Celery worker entry (SPE): builds the SAME Container as the API and
registers the task bodies. Run inside Docker on Windows (prefork pool is
unreliable natively):

  celery -A backend.composition.worker:celery_app worker -B --loglevel=info

The *_by_id helpers are the testable async cores; the Celery tasks
registered in celery_queue.register_tasks are thin asyncio.run wrappers.
"""

from __future__ import annotations

from time import monotonic
from typing import Any
from uuid import UUID

from celery import Celery

from backend.application.use_cases.discover_wifi import DiscoverWiFiUseCase
from backend.application.use_cases.execute_request import ExecuteRequestUseCase
from backend.application.use_cases.reconcile_node import ReconcileNodeUseCase
from backend.composition.container import Container, build_container
from backend.core.config import Settings, load_settings
from backend.core.logging import configure_logging, get_logger
from backend.core.metrics import observe_provisioning_duration, record_drift_findings
from backend.domain.value_objects import Capability
from backend.infrastructure.external.celery_queue import create_celery_app, register_tasks

logger = get_logger(__name__)


def build_worker_container(settings: Settings | None = None) -> Container:
    return build_container(settings or load_settings())


def _require(repo: Any, name: str) -> Any:
    if repo is None:
        raise RuntimeError(f"container.{name} is not wired")
    return repo


async def execute_request_by_id(request_id: str, container: Container) -> dict[str, str]:
    use_case = ExecuteRequestUseCase(
        _require(container.request_repo, "request_repo"),
        _require(container.driver_registry, "driver_registry"),
        container.event_bus,
    )
    started = monotonic()
    request = await use_case(UUID(request_id))
    observe_provisioning_duration(request.capability.value, monotonic() - started)
    return {"request_id": str(request.id), "state": request.state.value}


async def reconcile_node_by_id(node_id: str, container: Container) -> dict[str, Any]:
    use_case = ReconcileNodeUseCase(
        _require(container.inventory_repo, "inventory_repo"),
        _require(container.drift_repo, "drift_repo"),
        _require(container.node_enumerator, "node_enumerator"),
    )
    findings = await use_case(UUID(node_id))
    for finding in findings:
        record_drift_findings(finding.severity.value)
    return {"node_id": node_id, "findings_created": len(findings)}


async def reconcile_all_nodes(container: Container) -> dict[str, Any]:
    inventory = _require(container.inventory_repo, "inventory_repo")
    nodes = await inventory.list()
    total = 0
    succeeded = 0
    for node in nodes:
        try:
            result = await reconcile_node_by_id(str(node.id), container)
        except Exception:  # noqa: BLE001 - one bad node must not stop the sweep
            logger.warning("reconcile_failed node=%s", node.name, exc_info=True)
            continue
        succeeded += 1
        total += int(result["findings_created"])
    return {"nodes": len(nodes), "succeeded": succeeded, "findings_created": total}


async def discover_all_wifi(container: Container) -> dict[str, Any]:
    """Beat entry: scan every Wi-Fi-capable AP, emitting join/left events."""
    inventory = _require(container.inventory_repo, "inventory_repo")
    scanner = _require(container.wifi_scanner, "wifi_scanner")
    use_case = DiscoverWiFiUseCase(inventory, scanner, container.event_bus, container.cache)
    nodes = await inventory.list(capability=Capability.WIFI)
    joined = 0
    left = 0
    for node in nodes:
        try:
            result = await use_case(node.id)
        except Exception:  # noqa: BLE001 - one bad AP must not stop the sweep
            logger.warning("wifi_discovery_failed node=%s", node.name, exc_info=True)
            continue
        joined += len(result.joined)
        left += len(result.left)
    return {"access_points": len(nodes), "joined": joined, "left": left}


def build_celery_app(settings: Settings | None = None) -> Celery:
    resolved = settings or load_settings()
    configure_logging(resolved.log_level)

    # Fresh container per task invocation: each task runs under its own
    # asyncio.run() loop, and asyncpg engines are loop-bound — a cached
    # container's second task dies with "attached to a different loop".
    async def _execute(request_id: str) -> dict[str, str]:
        container = build_worker_container(resolved)
        try:
            return await execute_request_by_id(request_id, container)
        finally:
            await container.dispose()

    async def _reconcile(node_id: str) -> dict[str, Any]:
        container = build_worker_container(resolved)
        try:
            return await reconcile_node_by_id(node_id, container)
        finally:
            await container.dispose()

    async def _reconcile_all() -> dict[str, Any]:
        container = build_worker_container(resolved)
        try:
            return await reconcile_all_nodes(container)
        finally:
            await container.dispose()

    async def _discover_all() -> dict[str, Any]:
        container = build_worker_container(resolved)
        try:
            return await discover_all_wifi(container)
        finally:
            await container.dispose()

    app = create_celery_app(resolved.redis_broker_url, resolved.redis_broker_url)
    register_tasks(app, _execute, _reconcile, _reconcile_all, _discover_all)
    return app


celery_app = build_celery_app()


def main() -> None:
    celery_app.worker_main(["worker", "-B", "--loglevel=info"])


if __name__ == "__main__":
    main()
