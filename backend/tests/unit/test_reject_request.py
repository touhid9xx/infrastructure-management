"""reject_request use case: policy, state, event (closes FRONTEND-F4 contract)."""

from __future__ import annotations

import pytest

from backend.application.use_cases.reject_request import (
    REQUEST_REJECTED_TOPIC,
    RejectRequestCommand,
    RejectRequestUseCase,
)
from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import PolicyViolationError, ValidationError
from backend.domain.value_objects import Capability, Intent, RequestState, TenantId
from backend.tests.conftest import FakeEventBus, FakeRequestRepository


def _seeded() -> ProvisioningRequest:
    return ProvisioningRequest.create(
        tenant_id=TenantId("t1"),
        requester="alice@example.com",
        capability=Capability.NETWORK,
        vendor="cisco_ios",
        action="create_vlan",
        intent=Intent.from_dict({"vlan_id": 42}),
        idempotency_key="rej-0001",
    )


async def test_reject_transitions_and_emits(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _seeded()
    fake_request_repo.requests[request.id] = request
    use_case = RejectRequestUseCase(fake_request_repo, fake_event_bus)

    rejected = await use_case(RejectRequestCommand(request_id=request.id, actor="bob@example.com"))

    assert rejected.state is RequestState.REJECTED
    topic, event = fake_event_bus.published[0]
    assert topic == REQUEST_REJECTED_TOPIC == "infra.request.rejected"
    assert event["state"] == "REJECTED"
    assert event["approver"] == "bob@example.com"


async def test_reject_by_requester_raises_policy(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    request = _seeded()
    fake_request_repo.requests[request.id] = request
    use_case = RejectRequestUseCase(fake_request_repo, fake_event_bus)

    with pytest.raises(PolicyViolationError):
        await use_case(RejectRequestCommand(request_id=request.id, actor="alice@example.com"))
    assert request.state is RequestState.PENDING_APPROVAL
    assert fake_event_bus.published == []


async def test_reject_blank_actor_raises_validation(
    fake_request_repo: FakeRequestRepository,
) -> None:
    request = _seeded()
    fake_request_repo.requests[request.id] = request
    use_case = RejectRequestUseCase(fake_request_repo)
    with pytest.raises(ValidationError):
        await use_case(RejectRequestCommand(request_id=request.id, actor=" "))
