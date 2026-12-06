"""Inventory boundary schemas. Field-for-field the F3 frontend contract
(frontend/src/lib/api/inventory.ts) — B4 implements exactly that shape:
bare-array GET /api/v1/inventory, snake_case fields, enum values as-is."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.domain.entities import ManagedNode, NodeRelationship
from backend.domain.value_objects import Capability, NodeStatus, RelationshipType


class InventoryNodeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    vendor: str
    model: str
    tenant_id: str
    mgmt_endpoint: str
    status: NodeStatus
    capabilities: list[Capability]
    labels: dict[str, str]
    created_at: datetime

    @classmethod
    def from_domain(cls, node: ManagedNode) -> InventoryNodeResponse:
        return cls(
            id=node.id,
            name=node.name,
            vendor=node.vendor,
            model=node.model,
            tenant_id=str(node.tenant_id),
            mgmt_endpoint=node.mgmt_endpoint,
            status=node.status,
            capabilities=sorted(node.capabilities),
            labels=dict(node.labels),
            created_at=node.created_at,
        )


class NodeRelationshipResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    from_node_id: UUID
    to_node_id: UUID
    relationship_type: RelationshipType
    metadata: dict[str, str]

    @classmethod
    def from_domain(cls, relationship: NodeRelationship) -> NodeRelationshipResponse:
        return cls(
            id=relationship.id,
            from_node_id=relationship.from_node_id,
            to_node_id=relationship.to_node_id,
            relationship_type=relationship.relationship_type,
            metadata=dict(relationship.metadata),
        )
