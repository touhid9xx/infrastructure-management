"""Use case: reconcile_node (§9.11) — enumerated actuals vs inventory desired.

For every desired field present in the snapshot:
  - mismatch + no open finding  -> create DriftFinding (warn; critical when
    desired status=up but actual is down/unreachable)
  - mismatch + open finding     -> keep the existing finding (no duplicates)
  - match + open finding        -> auto-resolve it
Returns the findings CREATED by this run. Capability sub-resource fields are
compared once drivers enumerate them (DOCKER-D); B6 compares node-level
fields (status/vendor/model/mgmt_endpoint).
"""

from __future__ import annotations

from uuid import UUID

from backend.application.ports import (
    DriftRepositoryPort,
    InventoryRepositoryPort,
    NodeEnumeratorPort,
)
from backend.domain.entities import DriftFinding, ManagedNode
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import Capability, DriftSeverity


def _desired_fields(node: ManagedNode) -> dict[str, object]:
    return {
        "status": node.status.value,
        "vendor": node.vendor,
        "model": node.model,
        "mgmt_endpoint": node.mgmt_endpoint,
    }


def _finding_capability(node: ManagedNode) -> Capability:
    if node.capabilities:
        return sorted(node.capabilities)[0]
    return Capability.OS


class ReconcileNodeUseCase:
    def __init__(
        self,
        inventory: InventoryRepositoryPort,
        drifts: DriftRepositoryPort,
        enumerator: NodeEnumeratorPort,
    ) -> None:
        self._inventory = inventory
        self._drifts = drifts
        self._enumerator = enumerator

    async def __call__(self, node_id: UUID) -> list[DriftFinding]:
        node = await self._inventory.get(node_id)
        if node is None:
            raise ResourceNotFoundError(f"managed node not found: {node_id}")

        snapshot = await self._enumerator.enumerate(node)
        desired = _desired_fields(node)
        open_by_field = {
            finding.field: finding for finding in await self._drifts.list_open_for_node(node_id)
        }

        created: list[DriftFinding] = []
        for field_name, desired_value in desired.items():
            if field_name not in snapshot:
                continue
            actual_value = snapshot[field_name]
            existing = open_by_field.get(field_name)
            if actual_value == desired_value:
                if existing is not None:
                    existing.resolve()
                    await self._drifts.save(existing)
                continue
            if existing is not None:
                continue
            severity = (
                DriftSeverity.CRITICAL
                if field_name == "status" and actual_value in ("down", "unreachable")
                else DriftSeverity.WARN
            )
            finding = DriftFinding.create(
                node_id=node.id,
                capability=_finding_capability(node),
                field=field_name,
                desired=desired_value,
                actual=actual_value,
                severity=severity,
            )
            await self._drifts.save(finding)
            created.append(finding)
        return created
