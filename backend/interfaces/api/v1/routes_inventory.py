"""Inventory routes (§9.4/9.5): list with tenant/capability filters,
node detail, node relationships. Response shapes are the F3 contract."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query

from backend.application.ports import InventoryRepositoryPort
from backend.application.use_cases.query_inventory import InventoryFilter, QueryInventoryUseCase
from backend.domain.value_objects import Capability, TenantId
from backend.interfaces.deps import get_inventory_repo
from backend.interfaces.schemas.inventory import InventoryNodeResponse, NodeRelationshipResponse

router = APIRouter(prefix="/api/v1", tags=["inventory"])


@router.get("/inventory", response_model=list[InventoryNodeResponse])
async def list_inventory(
    tenant_id: str | None = Query(default=None),
    capability: Capability | None = Query(default=None),
    inventory_repo: InventoryRepositoryPort = Depends(get_inventory_repo),
) -> list[InventoryNodeResponse]:
    use_case = QueryInventoryUseCase(inventory_repo)
    nodes = await use_case(
        InventoryFilter(
            tenant_id=TenantId(tenant_id) if tenant_id is not None else None,
            capability=capability,
        )
    )
    return [InventoryNodeResponse.from_domain(node) for node in nodes]


@router.get("/nodes/{node_id}", response_model=InventoryNodeResponse)
async def get_node(
    node_id: UUID = Path(),
    inventory_repo: InventoryRepositoryPort = Depends(get_inventory_repo),
) -> InventoryNodeResponse:
    node = await QueryInventoryUseCase(inventory_repo).get_node(node_id)
    return InventoryNodeResponse.from_domain(node)


@router.get("/nodes/{node_id}/relationships", response_model=list[NodeRelationshipResponse])
async def list_node_relationships(
    node_id: UUID = Path(),
    inventory_repo: InventoryRepositoryPort = Depends(get_inventory_repo),
) -> list[NodeRelationshipResponse]:
    await QueryInventoryUseCase(inventory_repo).get_node(node_id)
    relationships = await inventory_repo.list_relationships(node_id)
    return [NodeRelationshipResponse.from_domain(rel) for rel in relationships]
