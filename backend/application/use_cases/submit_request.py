"""Use case: submit_request (§9.1).

policy checks (validation here; RBAC/quota at the B4 route boundary)
  -> idempotency replay check
  -> request_repo.save
  -> event_bus.publish("infra.request.created", ...)
  -> ProvisioningRequest in PENDING_APPROVAL

Idempotency: a replay with the same idempotency_key returns the original
request unchanged — no duplicate row, no duplicate event.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.application.ports import EventBusPort, RequestRepositoryPort
from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import ValidationError
from backend.domain.value_objects import Capability, Intent, TenantId

REQUEST_CREATED_TOPIC = "infra.request.created"


@dataclass(frozen=True)
class SubmitRequestCommand:
    tenant_id: TenantId
    requester: str
    capability: Capability
    vendor: str
    action: str
    intent: Intent
    idempotency_key: str
    model_version: str = ""


class SubmitRequestUseCase:
    def __init__(
        self,
        requests: RequestRepositoryPort,
        event_bus: EventBusPort | None = None,
    ) -> None:
        self._requests = requests
        self._event_bus = event_bus

    async def __call__(self, command: SubmitRequestCommand) -> ProvisioningRequest:
        for field_name, value in (
            ("requester", command.requester),
            ("vendor", command.vendor),
            ("action", command.action),
            ("idempotency_key", command.idempotency_key),
        ):
            if not value or not value.strip():
                raise ValidationError(f"{field_name} must be a non-empty string")

        existing = await self._requests.get_by_idempotency_key(command.idempotency_key)
        if existing is not None:
            return existing

        request = ProvisioningRequest.create(
            tenant_id=command.tenant_id,
            requester=command.requester,
            capability=command.capability,
            vendor=command.vendor,
            action=command.action,
            intent=command.intent,
            idempotency_key=command.idempotency_key,
            model_version=command.model_version,
        )
        await self._requests.save(request)

        if self._event_bus is not None:
            await self._event_bus.publish(
                REQUEST_CREATED_TOPIC,
                {
                    "event": REQUEST_CREATED_TOPIC,
                    "request_id": str(request.id),
                    "tenant_id": str(request.tenant_id),
                    "requester": request.requester,
                    "capability": request.capability.value,
                    "vendor": request.vendor,
                    "action": request.action,
                    "state": request.state.value,
                    "idempotency_key": request.idempotency_key,
                },
            )
        return request
