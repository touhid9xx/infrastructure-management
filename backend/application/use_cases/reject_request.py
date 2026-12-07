"""Use case: reject_request — closes the FRONTEND-F4 reject contract.

Policy mirrors approve: the rejecting actor must differ from the requester.
PENDING_APPROVAL/APPROVING -> REJECTED via the domain state machine;
publishes "infra.request.rejected". No task is enqueued.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from backend.application.ports import EventBusPort, RequestRepositoryPort
from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import (
    PolicyViolationError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.domain.value_objects import RequestState

REQUEST_REJECTED_TOPIC = "infra.request.rejected"


@dataclass(frozen=True)
class RejectRequestCommand:
    request_id: UUID
    actor: str


class RejectRequestUseCase:
    def __init__(
        self,
        requests: RequestRepositoryPort,
        event_bus: EventBusPort | None = None,
    ) -> None:
        self._requests = requests
        self._event_bus = event_bus

    async def __call__(self, command: RejectRequestCommand) -> ProvisioningRequest:
        if not command.actor or not command.actor.strip():
            raise ValidationError("actor must be a non-empty string")

        request = await self._requests.get(command.request_id)
        if request is None:
            raise ResourceNotFoundError(f"provisioning request not found: {command.request_id}")

        if request.requester == command.actor:
            raise PolicyViolationError("actor must differ from requester")

        request.transition_to(RequestState.REJECTED)
        await self._requests.save(request)

        if self._event_bus is not None:
            event: dict[str, Any] = {
                "event": REQUEST_REJECTED_TOPIC,
                "request_id": str(request.id),
                "tenant_id": str(request.tenant_id),
                "requester": request.requester,
                "approver": command.actor,
                "capability": request.capability.value,
                "vendor": request.vendor,
                "action": request.action,
                "state": request.state.value,
            }
            await self._event_bus.publish(REQUEST_REJECTED_TOPIC, event)

        return request
