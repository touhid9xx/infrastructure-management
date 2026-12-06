"""Provisioning-request boundary schemas (§9.1-9.3)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.entities import ProvisioningRequest, RequestStep
from backend.domain.value_objects import Capability, RequestState


class SubmitRequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(min_length=1)
    requester: str = Field(min_length=1)
    capability: Capability
    vendor: str = Field(min_length=1)
    action: str = Field(min_length=1)
    intent: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str = Field(min_length=1)
    model_version: str = ""


class ApproveRequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approver: str = Field(min_length=1)


class SubmitRequestResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    state: RequestState
    tenant_id: str
    capability: Capability
    vendor: str
    action: str
    idempotency_key: str
    created_at: datetime

    @classmethod
    def from_domain(cls, request: ProvisioningRequest) -> SubmitRequestResponse:
        return cls(
            request_id=request.id,
            state=request.state,
            tenant_id=str(request.tenant_id),
            capability=request.capability,
            vendor=request.vendor,
            action=request.action,
            idempotency_key=request.idempotency_key,
            created_at=request.created_at,
        )


class RequestStepResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    step_name: str
    status: str
    detail: dict[str, str]
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def from_domain(cls, step: RequestStep) -> RequestStepResponse:
        return cls(
            id=step.id,
            step_name=step.step_name,
            status=step.status,
            detail=dict(step.detail),
            started_at=step.started_at,
            finished_at=step.finished_at,
        )


class ProvisioningRequestResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    tenant_id: str
    requester: str
    capability: Capability
    vendor: str
    action: str
    intent: dict[str, Any]
    state: RequestState
    idempotency_key: str
    model_version: str
    created_at: datetime
    updated_at: datetime
    steps: list[RequestStepResponse]

    @classmethod
    def from_domain(cls, request: ProvisioningRequest) -> ProvisioningRequestResponse:
        return cls(
            id=request.id,
            tenant_id=str(request.tenant_id),
            requester=request.requester,
            capability=request.capability,
            vendor=request.vendor,
            action=request.action,
            intent=request.intent.as_dict(),
            state=request.state,
            idempotency_key=request.idempotency_key,
            model_version=request.model_version,
            created_at=request.created_at,
            updated_at=request.updated_at,
            steps=[RequestStepResponse.from_domain(step) for step in request.steps],
        )
