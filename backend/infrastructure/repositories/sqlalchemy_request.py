"""SQLAlchemy async provisioning-request repository
(provisioning_request + request_step). Save is an upsert (merge) so state
transitions persist through the same call; steps are replaced wholesale
on save (a request's step list is small and append-mostly)."""

from __future__ import annotations

import builtins
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.entities import ProvisioningRequest, RequestStep
from backend.domain.value_objects import Capability, Intent, RequestState, TenantId
from backend.infrastructure.repositories.sqlalchemy_inventory import Base

__all__ = ["Base", "ProvisioningRequestModel", "RequestStepModel", "SqlAlchemyRequestRepository"]


class ProvisioningRequestModel(Base):
    __tablename__ = "provisioning_request"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(255), index=True)
    requester: Mapped[str] = mapped_column(String(255))
    capability: Mapped[str] = mapped_column(String(32))
    vendor: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(255))
    intent: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    state: Mapped[str] = mapped_column(String(32), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    model_version: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RequestStepModel(Base):
    __tablename__ = "request_step"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    request_id: Mapped[UUID] = mapped_column(
        ForeignKey("provisioning_request.id", ondelete="CASCADE"), index=True
    )
    step_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="pending")
    detail: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def _step_to_model(step: RequestStep) -> RequestStepModel:
    return RequestStepModel(
        id=step.id,
        request_id=step.request_id,
        step_name=step.step_name,
        status=step.status,
        detail=dict(step.detail),
        started_at=step.started_at,
        finished_at=step.finished_at,
    )


def _step_to_domain(model: RequestStepModel) -> RequestStep:
    return RequestStep(
        id=model.id,
        request_id=model.request_id,
        step_name=model.step_name,
        status=model.status,
        detail=dict(model.detail),
        started_at=model.started_at,
        finished_at=model.finished_at,
    )


def _request_to_model(request: ProvisioningRequest) -> ProvisioningRequestModel:
    return ProvisioningRequestModel(
        id=request.id,
        tenant_id=str(request.tenant_id),
        requester=request.requester,
        capability=request.capability.value,
        vendor=request.vendor,
        action=request.action,
        intent=request.intent.as_dict(),
        state=request.state.value,
        idempotency_key=request.idempotency_key,
        model_version=request.model_version,
        created_at=request.created_at,
        updated_at=request.updated_at,
    )


def _step_sort_key(step: RequestStep) -> datetime:
    # SQLite returns naive datetimes, Postgres aware ones — normalise to
    # naive UTC so ordering never compares naive against aware.
    started = step.started_at
    if started is None:
        return datetime.min
    return started.replace(tzinfo=None)


def _request_to_domain(
    model: ProvisioningRequestModel, steps: list[RequestStep]
) -> ProvisioningRequest:
    ordered = sorted(steps, key=_step_sort_key)
    return ProvisioningRequest(
        id=model.id,
        tenant_id=TenantId(model.tenant_id),
        requester=model.requester,
        capability=Capability(model.capability),
        vendor=model.vendor,
        action=model.action,
        intent=Intent.from_dict(dict(model.intent)),
        state=RequestState(model.state),
        idempotency_key=model.idempotency_key,
        model_version=model.model_version,
        created_at=model.created_at,
        updated_at=model.updated_at,
        steps=tuple(ordered),
    )


class SqlAlchemyRequestRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def save(self, request: ProvisioningRequest) -> None:
        async with self._session_factory() as session:
            await session.merge(_request_to_model(request))
            await session.execute(
                delete(RequestStepModel).where(RequestStepModel.request_id == request.id)
            )
            for step in request.steps:
                session.add(_step_to_model(step))
            await session.commit()

    async def _load_steps(
        self, session: AsyncSession, request_id: UUID
    ) -> builtins.list[RequestStep]:
        stmt = select(RequestStepModel).where(RequestStepModel.request_id == request_id)
        models = list((await session.execute(stmt)).scalars().all())
        return [_step_to_domain(model) for model in models]

    async def get(self, request_id: UUID) -> ProvisioningRequest | None:
        async with self._session_factory() as session:
            model = await session.get(ProvisioningRequestModel, request_id)
            if model is None:
                return None
            steps = await self._load_steps(session, request_id)
            return _request_to_domain(model, steps)

    async def get_by_idempotency_key(self, idempotency_key: str) -> ProvisioningRequest | None:
        stmt = select(ProvisioningRequestModel).where(
            ProvisioningRequestModel.idempotency_key == idempotency_key
        )
        async with self._session_factory() as session:
            model = (await session.execute(stmt)).scalars().first()
            if model is None:
                return None
            steps = await self._load_steps(session, model.id)
            return _request_to_domain(model, steps)

    async def list(
        self,
        tenant_id: TenantId | None = None,
        state: RequestState | None = None,
    ) -> builtins.list[ProvisioningRequest]:
        stmt = select(ProvisioningRequestModel)
        if tenant_id is not None:
            stmt = stmt.where(ProvisioningRequestModel.tenant_id == str(tenant_id))
        if state is not None:
            stmt = stmt.where(ProvisioningRequestModel.state == state.value)
        async with self._session_factory() as session:
            models = list((await session.execute(stmt)).scalars().all())
            requests: list[ProvisioningRequest] = []
            for model in models:
                steps = await self._load_steps(session, model.id)
                requests.append(_request_to_domain(model, steps))
            return requests
