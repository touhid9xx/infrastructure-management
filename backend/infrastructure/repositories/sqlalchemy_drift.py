"""SQLAlchemy async drift-finding repository (drift_finding table, §8)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.entities import DriftFinding
from backend.domain.value_objects import Capability, DriftSeverity
from backend.infrastructure.repositories.sqlalchemy_inventory import Base


class DriftFindingModel(Base):
    __tablename__ = "drift_finding"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    node_id: Mapped[UUID] = mapped_column(ForeignKey("managed_node.id"), index=True)
    capability: Mapped[str] = mapped_column(String(32))
    field: Mapped[str] = mapped_column(String(255))
    desired: Mapped[Any] = mapped_column(JSON)
    actual: Mapped[Any] = mapped_column(JSON)
    severity: Mapped[str] = mapped_column(String(32), index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def _to_model(finding: DriftFinding) -> DriftFindingModel:
    return DriftFindingModel(
        id=finding.id,
        node_id=finding.node_id,
        capability=finding.capability.value,
        field=finding.field,
        desired=finding.desired,
        actual=finding.actual,
        severity=finding.severity.value,
        detected_at=finding.detected_at,
        resolved_at=finding.resolved_at,
    )


def _to_domain(model: DriftFindingModel) -> DriftFinding:
    return DriftFinding(
        id=model.id,
        node_id=model.node_id,
        capability=Capability(model.capability),
        field=model.field,
        desired=model.desired,
        actual=model.actual,
        severity=DriftSeverity(model.severity),
        detected_at=model.detected_at,
        resolved_at=model.resolved_at,
    )


class SqlAlchemyDriftRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def save(self, finding: DriftFinding) -> None:
        async with self._session_factory() as session:
            await session.merge(_to_model(finding))
            await session.commit()

    async def get(self, finding_id: UUID) -> DriftFinding | None:
        async with self._session_factory() as session:
            model = await session.get(DriftFindingModel, finding_id)
            return _to_domain(model) if model is not None else None

    async def list_open_for_node(self, node_id: UUID) -> list[DriftFinding]:
        stmt = select(DriftFindingModel).where(
            DriftFindingModel.node_id == node_id,
            DriftFindingModel.resolved_at.is_(None),
        )
        async with self._session_factory() as session:
            models = list((await session.execute(stmt)).scalars().all())
        return [_to_domain(model) for model in models]

    async def list(
        self,
        node_id: UUID | None = None,
        severity: DriftSeverity | None = None,
    ) -> list[DriftFinding]:
        stmt = select(DriftFindingModel)
        if node_id is not None:
            stmt = stmt.where(DriftFindingModel.node_id == node_id)
        if severity is not None:
            stmt = stmt.where(DriftFindingModel.severity == severity.value)
        async with self._session_factory() as session:
            models = list((await session.execute(stmt)).scalars().all())
        return [_to_domain(model) for model in models]
