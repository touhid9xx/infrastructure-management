"""submit_request use case with fake ports: creation, persistence, event,
idempotent replay, validation (behavior-named per rule 27)."""

from __future__ import annotations

import pytest

from backend.application.use_cases.submit_request import (
    REQUEST_CREATED_TOPIC,
    SubmitRequestCommand,
    SubmitRequestUseCase,
)
from backend.domain.exceptions import ValidationError
from backend.domain.value_objects import Capability, Intent, RequestState, TenantId
from backend.tests.conftest import FakeEventBus, FakeRequestRepository


def _command(**overrides: object) -> SubmitRequestCommand:
    kwargs: dict[str, object] = {
        "tenant_id": TenantId("t1"),
        "requester": "alice@example.com",
        "capability": Capability.NETWORK,
        "vendor": "cisco_ios",
        "action": "create_vlan",
        "intent": Intent.from_dict({"vlan_id": 42}),
        "idempotency_key": "req-0001",
    }
    kwargs.update(overrides)
    return SubmitRequestCommand(**kwargs)  # type: ignore[arg-type]


async def test_submit_request_returns_pending_approval_with_id(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    use_case = SubmitRequestUseCase(fake_request_repo, fake_event_bus)

    request = await use_case(_command())

    assert request.state is RequestState.PENDING_APPROVAL
    assert request.id
    assert request.created_at is not None
    assert request.capability is Capability.NETWORK
    assert request.intent.as_dict() == {"vlan_id": 42}


async def test_submit_request_persists_via_repository(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    use_case = SubmitRequestUseCase(fake_request_repo, fake_event_bus)
    request = await use_case(_command())

    stored = await fake_request_repo.get(request.id)
    assert stored is request


async def test_submit_request_emits_created_event(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    use_case = SubmitRequestUseCase(fake_request_repo, fake_event_bus)
    request = await use_case(_command())

    assert len(fake_event_bus.published) == 1
    topic, event = fake_event_bus.published[0]
    assert topic == REQUEST_CREATED_TOPIC == "infra.request.created"
    assert event["request_id"] == str(request.id)
    assert event["tenant_id"] == "t1"
    assert event["capability"] == "net"
    assert event["state"] == "PENDING_APPROVAL"
    assert event["idempotency_key"] == "req-0001"


async def test_submit_request_idempotent_replay_returns_original(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus
) -> None:
    use_case = SubmitRequestUseCase(fake_request_repo, fake_event_bus)
    first = await use_case(_command())
    second = await use_case(_command())

    assert second.id == first.id
    assert fake_request_repo.save_count == 1
    assert len(fake_event_bus.published) == 1


async def test_submit_request_without_event_bus_still_succeeds(
    fake_request_repo: FakeRequestRepository,
) -> None:
    use_case = SubmitRequestUseCase(fake_request_repo)
    request = await use_case(_command())
    assert request.state is RequestState.PENDING_APPROVAL


@pytest.mark.parametrize("field", ["requester", "vendor", "action", "idempotency_key"])
async def test_submit_request_rejects_blank_field(
    fake_request_repo: FakeRequestRepository, fake_event_bus: FakeEventBus, field: str
) -> None:
    use_case = SubmitRequestUseCase(fake_request_repo, fake_event_bus)
    with pytest.raises(ValidationError):
        await use_case(_command(**{field: "  "}))
    assert fake_request_repo.save_count == 0
    assert fake_event_bus.published == []
