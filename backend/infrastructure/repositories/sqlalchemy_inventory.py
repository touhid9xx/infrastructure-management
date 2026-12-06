"""SQLAlchemy async inventory repository (managed_node, node_relationship).

Portability note: `capabilities`/`labels`/`metadata` use JSON columns
(not Postgres ARRAY/JSONB) so the same models run on PostgreSQL (prod) and
SQLite (tests). Wizardry like GIN capability indexes is a later migration,
not a B2 concern. This module also owns the shared declarative `Base` —
alembic/env.py imports both repository modules to build full metadata.
"""

from __future__ import annotations

import builtins
from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from backend.domain.entities import ManagedNode, NodeRelationship
from backend.domain.value_objects import Capability, NodeStatus, RelationshipType, TenantId


class Base(DeclarativeBase):
    pass


class ManagedNodeModel(Base):
    __tablename__ = "managed_node"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    vendor: Mapped[str] = mapped_column(String(255))
    model: Mapped[str] = mapped_column(String(255))
    tenant_id: Mapped[str] = mapped_column(String(255), index=True)
    mgmt_endpoint: Mapped[str] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(32))
    capabilities: Mapped[list[str]] = mapped_column(JSON, default=list)
    labels: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class NodeRelationshipModel(Base):
    __tablename__ = "node_relationship"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    from_node_id: Mapped[UUID] = mapped_column(ForeignKey("managed_node.id"), index=True)
    to_node_id: Mapped[UUID] = mapped_column(ForeignKey("managed_node.id"), index=True)
    relationship_type: Mapped[str] = mapped_column(String(32))
    metadata_: Mapped[dict[str, str]] = mapped_column("metadata", JSON, default=dict)


def _node_to_model(node: ManagedNode) -> ManagedNodeModel:
    return ManagedNodeModel(
        id=node.id,
        name=node.name,
        vendor=node.vendor,
        model=node.model,
        tenant_id=str(node.tenant_id),
        mgmt_endpoint=node.mgmt_endpoint,
        status=node.status.value,
        capabilities=[capability.value for capability in sorted(node.capabilities)],
        labels=dict(node.labels),
        created_at=node.created_at,
    )


def _node_to_domain(model: ManagedNodeModel) -> ManagedNode:
    return ManagedNode(
        id=model.id,
        name=model.name,
        vendor=model.vendor,
        model=model.model,
        tenant_id=TenantId(model.tenant_id),
        mgmt_endpoint=model.mgmt_endpoint,
        status=NodeStatus(model.status),
        capabilities=frozenset(Capability(value) for value in model.capabilities),
        labels=dict(model.labels),
        created_at=model.created_at,
    )


def _relationship_to_model(relationship: NodeRelationship) -> NodeRelationshipModel:
    return NodeRelationshipModel(
        id=relationship.id,
        from_node_id=relationship.from_node_id,
        to_node_id=relationship.to_node_id,
        relationship_type=relationship.relationship_type.value,
        metadata_=dict(relationship.metadata),
    )


def _relationship_to_domain(model: NodeRelationshipModel) -> NodeRelationship:
    return NodeRelationship(
        id=model.id,
        from_node_id=model.from_node_id,
        to_node_id=model.to_node_id,
        relationship_type=RelationshipType(model.relationship_type),
        metadata=dict(model.metadata_),
    )


class SqlAlchemyInventoryRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def save(self, node: ManagedNode) -> None:
        async with self._session_factory() as session:
            await session.merge(_node_to_model(node))
            await session.commit()

    async def get(self, node_id: UUID) -> ManagedNode | None:
        async with self._session_factory() as session:
            model = await session.get(ManagedNodeModel, node_id)
            return _node_to_domain(model) if model is not None else None

    async def list(
        self,
        tenant_id: TenantId | None = None,
        capability: Capability | None = None,
    ) -> builtins.list[ManagedNode]:
        stmt = select(ManagedNodeModel)
        if tenant_id is not None:
            stmt = stmt.where(ManagedNodeModel.tenant_id == str(tenant_id))
        async with self._session_factory() as session:
            models = list((await session.execute(stmt)).scalars().all())
        nodes = [_node_to_domain(model) for model in models]
        if capability is not None:
            nodes = [node for node in nodes if node.has_capability(capability)]
        return nodes

    async def save_relationship(self, relationship: NodeRelationship) -> None:
        async with self._session_factory() as session:
            await session.merge(_relationship_to_model(relationship))
            await session.commit()

    async def list_relationships(self, node_id: UUID) -> builtins.list[NodeRelationship]:
        stmt = select(NodeRelationshipModel).where(
            (NodeRelationshipModel.from_node_id == node_id)
            | (NodeRelationshipModel.to_node_id == node_id)
        )
        async with self._session_factory() as session:
            models = list((await session.execute(stmt)).scalars().all())
        return [_relationship_to_domain(model) for model in models]
