"""Celery task boundaries + execute_request flow through the worker core.

The async cores in composition/worker.py are tested with a fake container;
Celery registration is asserted without a broker (no connection is made
by building the app or inspecting its task registry).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest

from backend.application.use_cases.execute_request import (
    COMPLETED_TOPIC,
    FAILED_TOPIC,
    PROVISIONING_TOPIC,
)
from backend.composition.container import Container
from backend.composition.worker import build_celery_app, execute_request_by_id
from backend.core.config import Settings
from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import ProvisioningError, ResourceNotFoundError
from backend.domain.value_objects import Capability, Intent, RequestState, TenantId
from backend.infrastructure.external.celery_queue import CeleryTaskQueue
from backend.tests.conftest import FakeEventBus, FakeRequestRepository


class RecordingDriver:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[tuple[str, Intent]] = []
        self.fail = fail

    async def apply(self, action: str, intent: Intent) -> str:
        self.calls.append((action, intent))
        if self.fail:
            raise ProvisioningError("vendor exploded")
        return "driver-ok"


class FakeRegistry:
    def __init__(self, driver: Any) -> None:
        self.driver = driver

    def resolve(self, capability: Capability, vendor: str) -> Any:
        return self.driver

    def has(self, capability: Capability, vendor: str) -> bool:
        return True


def _container(
    settings: Settings,
    repo: FakeRequestRepository,
    driver: Any,
    bus: FakeEventBus,
) -> Container:
    return Container(
        settings=settings,
        request_repo=repo,
        driver_registry=FakeRegistry(driver),
        event_bus=bus,
    )


def _approved_request() -> ProvisioningRequest:
    request = ProvisioningRequest.create(
        tenant_id=TenantId("t1"),
        requester="alice@example.com",
        capability=Capability.NETWORK,
        vendor="cisco_ios",
        action="create_vlan",
        intent=Intent.from_dict({"vlan_id": 42}),
        idempotency_key="exec-0001",
    )
    request.transition_to_approving()
    return request


async def test_execute_request_completes_via_worker_core(
    settings: Settings, fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _approved_request()
    fake_request_repo.requests[request.id] = request
    driver = RecordingDriver()
    container = _container(settings, fake_request_repo, driver, fake_event_bus)

    result = await execute_request_by_id(str(request.id), container)

    assert result == {"request_id": str(request.id), "state": "COMPLETED"}
    assert driver.calls[0][0] == "create_vlan"
    stored = fake_request_repo.requests[request.id]
    assert stored.state is RequestState.COMPLETED
    assert stored.steps[0].status == "completed"
    assert stored.steps[0].detail == {"result": "driver-ok"}
    topics = [topic for topic, _event in fake_event_bus.published]
    assert topics == [PROVISIONING_TOPIC, COMPLETED_TOPIC]


async def test_execute_request_driver_failure_marks_failed(
    settings: Settings, fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _approved_request()
    fake_request_repo.requests[request.id] = request
    container = _container(settings, fake_request_repo, RecordingDriver(fail=True), fake_event_bus)

    with pytest.raises(ProvisioningError, match="vendor exploded"):
        await execute_request_by_id(str(request.id), container)

    stored = fake_request_repo.requests[request.id]
    assert stored.state is RequestState.FAILED
    assert stored.steps[0].status == "failed"
    topics = [topic for topic, _event in fake_event_bus.published]
    assert topics == [PROVISIONING_TOPIC, FAILED_TOPIC]


async def test_execute_request_missing_raises_not_found(
    settings: Settings, fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    container = _container(settings, fake_request_repo, RecordingDriver(), fake_event_bus)
    with pytest.raises(ResourceNotFoundError):
        await execute_request_by_id(str(UUID(int=999)), container)


async def test_execute_completed_request_is_idempotent_noop(
    settings: Settings, fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _approved_request()
    request.transition_to(RequestState.PROVISIONING)
    request.transition_to(RequestState.COMPLETED)
    fake_request_repo.requests[request.id] = request
    driver = RecordingDriver()
    container = _container(settings, fake_request_repo, driver, fake_event_bus)

    result = await execute_request_by_id(str(request.id), container)

    assert result["state"] == "COMPLETED"
    assert driver.calls == []


def test_celery_app_registers_tasks_and_beat_schedule(settings: Settings) -> None:
    app = build_celery_app(settings)
    assert "execute_request" in app.tasks
    assert "reconcile_node" in app.tasks
    assert "reconcile_all_nodes" in app.tasks
    assert "discover_wifi_all" in app.tasks
    schedule = app.conf.beat_schedule
    assert schedule["reconcile-all-nodes"]["task"] == "reconcile_all_nodes"
    assert schedule["discover-wifi-clients"]["task"] == "discover_wifi_all"
    assert app.conf.task_serializer == "json"


class _FakeAsyncResult:
    id = "job-42"


class _FakeCeleryApp:
    def __init__(self) -> None:
        self.sent: list[tuple[str, dict[str, Any]]] = []

    def send_task(self, name: str, kwargs: dict[str, Any] | None = None) -> _FakeAsyncResult:
        self.sent.append((name, kwargs or {}))
        return _FakeAsyncResult()


async def test_celery_task_queue_enqueues_by_name() -> None:
    fake_app = _FakeCeleryApp()
    queue = CeleryTaskQueue(fake_app)

    task_id = await queue.enqueue("execute_request", {"request_id": "r-1"})

    assert task_id == "job-42"
    assert fake_app.sent == [("execute_request", {"request_id": "r-1"})]


def test_celery_executor_wrappers_exist(settings: Settings) -> None:
    # The registered task objects are callable wrappers around asyncio.run;
    # merely asserting the registry entries here keeps broker-free.
    app = build_celery_app(settings)
    assert app.tasks["execute_request"].name == "execute_request"
