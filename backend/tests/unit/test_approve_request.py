"""approve_request use case with fake ports: policy, state, event, enqueue."""

from __future__ import annotations

from uuid import uuid4

import pytest

from backend.application.use_cases.approve_request import (
    EXECUTE_REQUEST_TASK,
    REQUEST_APPROVED_TOPIC,
    ApproveRequestCommand,
    ApproveRequestUseCase,
)
from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import (
    PolicyViolationError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.domain.value_objects import Capability, Intent, RequestState, TenantId
from backend.tests.conftest import FakeEventBus, FakeRequestRepository, FakeTaskQueue


def _seeded_request(requester: str = "alice@example.com") -> ProvisioningRequest:
    return ProvisioningRequest.create(
        tenant_id=TenantId("t1"),
        requester=requester,
        capability=Capability.NETWORK,
        vendor="cisco_ios",
        action="create_vlan",
        intent=Intent.from_dict({"vlan_id": 42}),
        idempotency_key="req-0001",
    )


async def test_approve_request_transitions_to_approving_and_persists(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _seeded_request()
    fake_request_repo.requests[request.id] = request
    use_case = ApproveRequestUseCase(fake_request_repo, fake_event_bus)

    approved = await use_case(
        ApproveRequestCommand(request_id=request.id, approver="bob@example.com")
    )

    assert approved.state is RequestState.APPROVING
    stored = await fake_request_repo.get(request.id)
    assert stored is not None and stored.state is RequestState.APPROVING


async def test_approval_requires_different_actor_than_requester(
    fake_request_repo: FakeRequestRepository,
    fake_event_bus: FakeEventBus,
    fake_task_queue: FakeTaskQueue,
) -> None:
    request = _seeded_request(requester="alice@example.com")
    fake_request_repo.requests[request.id] = request
    use_case = ApproveRequestUseCase(fake_request_repo, fake_event_bus, fake_task_queue)

    with pytest.raises(PolicyViolationError):
        await use_case(ApproveRequestCommand(request_id=request.id, approver="alice@example.com"))

    assert request.state is RequestState.PENDING_APPROVAL
    assert fake_request_repo.save_count == 0
    assert fake_event_bus.published == []
    assert fake_task_queue.enqueued == []


async def test_approve_missing_request_raises_not_found(
    fake_request_repo: FakeRequestRepository,
) -> None:
    use_case = ApproveRequestUseCase(fake_request_repo)
    with pytest.raises(ResourceNotFoundError):
        await use_case(ApproveRequestCommand(request_id=uuid4(), approver="bob@example.com"))


async def test_approve_blank_approver_raises_validation(
    fake_request_repo: FakeRequestRepository,
) -> None:
    request = _seeded_request()
    fake_request_repo.requests[request.id] = request
    use_case = ApproveRequestUseCase(fake_request_repo)
    with pytest.raises(ValidationError):
        await use_case(ApproveRequestCommand(request_id=request.id, approver="  "))


async def test_double_approve_raises_validation(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _seeded_request()
    fake_request_repo.requests[request.id] = request
    use_case = ApproveRequestUseCase(fake_request_repo, fake_event_bus)
    command = ApproveRequestCommand(request_id=request.id, approver="bob@example.com")

    await use_case(command)
    with pytest.raises(ValidationError):
        await use_case(command)


async def test_approve_emits_approved_event_with_approver(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _seeded_request()
    fake_request_repo.requests[request.id] = request
    use_case = ApproveRequestUseCase(fake_request_repo, fake_event_bus)

    await use_case(ApproveRequestCommand(request_id=request.id, approver="bob@example.com"))

    assert len(fake_event_bus.published) == 1
    topic, event = fake_event_bus.published[0]
    assert topic == REQUEST_APPROVED_TOPIC == "infra.request.approved"
    assert event["request_id"] == str(request.id)
    assert event["approver"] == "bob@example.com"
    assert event["state"] == "APPROVING"
    assert event["task_id"] is None


async def test_approve_enqueues_execute_request_when_queue_wired(
    fake_request_repo: FakeRequestRepository,
    fake_event_bus: FakeEventBus,
    fake_task_queue: FakeTaskQueue,
) -> None:
    request = _seeded_request()
    fake_request_repo.requests[request.id] = request
    use_case = ApproveRequestUseCase(fake_request_repo, fake_event_bus, fake_task_queue)

    await use_case(ApproveRequestCommand(request_id=request.id, approver="bob@example.com"))

    assert fake_task_queue.enqueued == [(EXECUTE_REQUEST_TASK, {"request_id": str(request.id)})]
    _, event = fake_event_bus.published[0]
    assert event["task_id"] == "job-1"
