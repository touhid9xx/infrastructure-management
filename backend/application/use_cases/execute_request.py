"""Use case: execute_request (§9.10) — runs inside the Celery worker.

APPROVING -> PROVISIONING (step recorded + event) -> driver.apply ->
COMPLETED (step result + event) | FAILED (step error + event, terminal).

Driver failures are terminal for the request: the ProvisioningError is
re-raised after marking FAILED so the task layer can log it, but Celery
does NOT autoretry terminal driver failures (retrying a half-applied
vendor change is worse than failing loudly). Infrastructure errors
before/during load-save escape as-is for the task's autoretry policy.
Redelivery of a COMPLETED request is an idempotent no-op.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from backend.application.ports import DriverRegistryPort, EventBusPort, RequestRepositoryPort
from backend.domain.entities import ProvisioningRequest, RequestStep
from backend.domain.exceptions import ProvisioningError, ResourceNotFoundError, ValidationError
from backend.domain.value_objects import RequestState

PROVISIONING_TOPIC = "infra.request.provisioning"
COMPLETED_TOPIC = "infra.request.completed"
FAILED_TOPIC = "infra.request.failed"


class ExecuteRequestUseCase:
    def __init__(
        self,
        requests: RequestRepositoryPort,
        drivers: DriverRegistryPort,
        event_bus: EventBusPort | None = None,
    ) -> None:
        self._requests = requests
        self._drivers = drivers
        self._event_bus = event_bus

    async def __call__(self, request_id: UUID) -> ProvisioningRequest:
        request = await self._requests.get(request_id)
        if request is None:
            raise ResourceNotFoundError(f"provisioning request not found: {request_id}")
        if request.state is RequestState.COMPLETED:
            return request
        if request.state is not RequestState.APPROVING:
            raise ValidationError(
                f"request {request_id} is {request.state.value}, expected APPROVING"
            )

        request.transition_to(RequestState.PROVISIONING)
        step = RequestStep(
            id=uuid4(),
            request_id=request.id,
            step_name="provision",
            status="running",
            started_at=datetime.now(UTC),
        )
        request.with_step(step)
        await self._requests.save(request)
        await self._publish(
            PROVISIONING_TOPIC,
            {
                "event": PROVISIONING_TOPIC,
                "request_id": str(request.id),
                "tenant_id": str(request.tenant_id),
                "capability": request.capability.value,
                "vendor": request.vendor,
                "action": request.action,
                "state": request.state.value,
            },
        )

        try:
            driver = self._drivers.resolve(request.capability, request.vendor)
            result = await driver.apply(request.action, request.intent)
        except Exception as exc:  # noqa: BLE001 - terminal failure boundary
            step.status = "failed"
            step.detail = {"error": str(exc)[:500]}
            step.finished_at = datetime.now(UTC)
            request.transition_to(RequestState.FAILED)
            await self._requests.save(request)
            await self._publish(
                FAILED_TOPIC,
                {
                    "event": FAILED_TOPIC,
                    "request_id": str(request.id),
                    "tenant_id": str(request.tenant_id),
                    "capability": request.capability.value,
                    "vendor": request.vendor,
                    "action": request.action,
                    "state": request.state.value,
                    "error": str(exc)[:500],
                },
            )
            raise ProvisioningError(f"provisioning failed for request {request.id}: {exc}") from exc

        step.status = "completed"
        step.detail = {"result": result[:500]}
        step.finished_at = datetime.now(UTC)
        request.transition_to(RequestState.COMPLETED)
        await self._requests.save(request)
        await self._publish(
            COMPLETED_TOPIC,
            {
                "event": COMPLETED_TOPIC,
                "request_id": str(request.id),
                "tenant_id": str(request.tenant_id),
                "capability": request.capability.value,
                "vendor": request.vendor,
                "action": request.action,
                "state": request.state.value,
                "result": result[:500],
            },
        )
        return request

    async def _publish(self, topic: str, event: dict[str, Any]) -> None:
        if self._event_bus is not None:
            await self._event_bus.publish(topic, event)
