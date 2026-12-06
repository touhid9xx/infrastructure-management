"""Use case: query_inventory (§9.4/9.5) — list nodes with tenant/capability
filters, and fetch one node by id (404 semantics via ResourceNotFoundError,
mapped to HTTP in interfaces/errors.py)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from backend.application.ports import InventoryRepositoryPort
from backend.domain.entities import ManagedNode
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import Capability, TenantId


@dataclass(frozen=True)
class InventoryFilter:
    tenant_id: TenantId | None = None
    capability: Capability | None = None


class QueryInventoryUseCase:
    def __init__(self, inventory: InventoryRepositoryPort) -> None:
        self._inventory = inventory

    async def __call__(self, inventory_filter: InventoryFilter) -> list[ManagedNode]:
        return await self._inventory.list(
            tenant_id=inventory_filter.tenant_id,
            capability=inventory_filter.capability,
        )

    async def get_node(self, node_id: UUID) -> ManagedNode:
        node = await self._inventory.get(node_id)
        if node is None:
            raise ResourceNotFoundError(f"managed node not found: {node_id}")
        return node
