"""Use case: approve_request (§9.2).

ApprovalPolicy: approver != requester (PolicyViolationError otherwise).
    -> load request (ResourceNotFoundError if absent)
    -> transition PENDING_APPROVAL -> APPROVING (domain state machine)
    -> save
    -> enqueue execute_request task (if a task queue is wired — B6 Celery)
    -> publish "infra.request.approved" (with task_id when enqueued)

The 202 response in B4 comes after this use case returns.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from backend.application.ports import EventBusPort, RequestRepositoryPort, TaskQueuePort
from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import (
    PolicyViolationError,
    ResourceNotFoundError,
    ValidationError,
)

REQUEST_APPROVED_TOPIC = "infra.request.approved"
EXECUTE_REQUEST_TASK = "execute_request"


@dataclass(frozen=True)
class ApproveRequestCommand:
    request_id: UUID
    approver: str


class ApproveRequestUseCase:
    def __init__(
        self,
        requests: RequestRepositoryPort,
        event_bus: EventBusPort | None = None,
        task_queue: TaskQueuePort | None = None,
    ) -> None:
        self._requests = requests
        self._event_bus = event_bus
        self._task_queue = task_queue

    async def __call__(self, command: ApproveRequestCommand) -> ProvisioningRequest:
        if not command.approver or not command.approver.strip():
            raise ValidationError("approver must be a non-empty string")

        request = await self._requests.get(command.request_id)
        if request is None:
            raise ResourceNotFoundError(f"provisioning request not found: {command.request_id}")

        if request.requester == command.approver:
            raise PolicyViolationError("approver must differ from requester")

        request.transition_to_approving()

        await self._requests.save(request)

        task_id: str | None = None
        if self._task_queue is not None:
            task_id = await self._task_queue.enqueue(
                EXECUTE_REQUEST_TASK, {"request_id": str(request.id)}
            )

        if self._event_bus is not None:
            event: dict[str, Any] = {
                "event": REQUEST_APPROVED_TOPIC,
                "request_id": str(request.id),
                "tenant_id": str(request.tenant_id),
                "requester": request.requester,
                "approver": command.approver,
                "capability": request.capability.value,
                "vendor": request.vendor,
                "action": request.action,
                "state": request.state.value,
                "task_id": task_id,
            }
            await self._event_bus.publish(REQUEST_APPROVED_TOPIC, event)

        return request
