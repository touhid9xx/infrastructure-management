"""Use case: resolve_drift (§9.6).

accept_actual: mark the finding resolved (inventory record wins next
  enumeration only if the enumerator is updated — accept means operators
  agree reality is correct as-is).
enforce_desired: create a provisioning request through the normal submit
  pipeline (action=enforce_desired, intent carries the desired value);
  the finding stays OPEN until a later reconcile sees the fix land.
"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from backend.application.ports import (
    DriftRepositoryPort,
    EventBusPort,
    InventoryRepositoryPort,
    RequestRepositoryPort,
)
from backend.application.use_cases.submit_request import SubmitRequestCommand, SubmitRequestUseCase
from backend.domain.entities import DriftFinding, ProvisioningRequest
from backend.domain.exceptions import ResourceNotFoundError, ValidationError
from backend.domain.value_objects import Intent

Resolution = Literal["accept_actual", "enforce_desired"]


class ResolveDriftUseCase:
    def __init__(
        self,
        drifts: DriftRepositoryPort,
        inventory: InventoryRepositoryPort,
        requests: RequestRepositoryPort,
        event_bus: EventBusPort | None = None,
    ) -> None:
        self._drifts = drifts
        self._inventory = inventory
        self._requests = requests
        self._event_bus = event_bus

    async def __call__(
        self, finding_id: UUID, resolution: str
    ) -> tuple[DriftFinding, ProvisioningRequest | None]:
        finding = await self._drifts.get(finding_id)
        if finding is None:
            raise ResourceNotFoundError(f"drift finding not found: {finding_id}")

        if resolution == "accept_actual":
            finding.resolve()
            await self._drifts.save(finding)
            return finding, None

        if resolution == "enforce_desired":
            node = await self._inventory.get(finding.node_id)
            if node is None:
                raise ResourceNotFoundError(f"managed node not found: {finding.node_id}")
            submit = SubmitRequestUseCase(self._requests, self._event_bus)
            request = await submit(
                SubmitRequestCommand(
                    tenant_id=node.tenant_id,
                    requester="drift-reconciler",
                    capability=finding.capability,
                    vendor=node.vendor,
                    action="enforce_desired",
                    intent=Intent.from_dict(
                        {
                            "drift_finding_id": str(finding.id),
                            "field": finding.field,
                            "desired": finding.desired,
                        }
                    ),
                    idempotency_key=f"drift:{finding.id}:enforce",
                )
            )
            return finding, request

        raise ValidationError(f"unknown drift resolution: {resolution!r}")
