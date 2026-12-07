"""Provisioning-request routes (§9.1-9.3): submit (202), approve (202),
get by id (polling), list with tenant/state filters."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, status

from backend.application.ports import (
    EventBusPort,
    RequestRepositoryPort,
    TaskQueuePort,
)
from backend.application.use_cases.approve_request import (
    ApproveRequestCommand,
    ApproveRequestUseCase,
)
from backend.application.use_cases.reject_request import (
    RejectRequestCommand,
    RejectRequestUseCase,
)
from backend.application.use_cases.submit_request import (
    SubmitRequestCommand,
    SubmitRequestUseCase,
)
from backend.core.metrics import record_provisioning_request
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import Intent, RequestState, TenantId
from backend.interfaces.deps import get_event_bus, get_request_repo, get_task_queue
from backend.interfaces.schemas.requests import (
    ApproveRequestBody,
    ProvisioningRequestResponse,
    SubmitRequestBody,
    SubmitRequestResponse,
)

router = APIRouter(prefix="/api/v1", tags=["requests"])


@router.post(
    "/requests",
    response_model=SubmitRequestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def submit_request(
    body: SubmitRequestBody,
    request_repo: RequestRepositoryPort = Depends(get_request_repo),
    event_bus: EventBusPort | None = Depends(get_event_bus),
) -> SubmitRequestResponse:
    use_case = SubmitRequestUseCase(request_repo, event_bus)
    request = await use_case(
        SubmitRequestCommand(
            tenant_id=TenantId(body.tenant_id),
            requester=body.requester,
            capability=body.capability,
            vendor=body.vendor,
            action=body.action,
            intent=Intent.from_dict(body.intent),
            idempotency_key=body.idempotency_key,
            model_version=body.model_version,
        )
    )
    record_provisioning_request(request.state.value)
    return SubmitRequestResponse.from_domain(request)


@router.post(
    "/requests/{request_id}/approve",
    response_model=SubmitRequestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def approve_request(
    body: ApproveRequestBody,
    request_id: UUID = Path(),
    request_repo: RequestRepositoryPort = Depends(get_request_repo),
    event_bus: EventBusPort | None = Depends(get_event_bus),
    task_queue: TaskQueuePort | None = Depends(get_task_queue),
) -> SubmitRequestResponse:
    # task_queue stays None until B6 (Celery in Docker); approve works without it.
    use_case = ApproveRequestUseCase(request_repo, event_bus, task_queue)
    request = await use_case(ApproveRequestCommand(request_id=request_id, approver=body.approver))
    record_provisioning_request(request.state.value)
    return SubmitRequestResponse.from_domain(request)


@router.post(
    "/requests/{request_id}/reject",
    response_model=SubmitRequestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def reject_request(
    body: ApproveRequestBody,
    request_id: UUID = Path(),
    request_repo: RequestRepositoryPort = Depends(get_request_repo),
    event_bus: EventBusPort | None = Depends(get_event_bus),
) -> SubmitRequestResponse:
    use_case = RejectRequestUseCase(request_repo, event_bus)
    request = await use_case(RejectRequestCommand(request_id=request_id, actor=body.approver))
    record_provisioning_request(request.state.value)
    return SubmitRequestResponse.from_domain(request)


@router.get("/requests", response_model=list[ProvisioningRequestResponse])
async def list_requests(
    tenant_id: str | None = Query(default=None),
    state: RequestState | None = Query(default=None),
    request_repo: RequestRepositoryPort = Depends(get_request_repo),
) -> list[ProvisioningRequestResponse]:
    requests = await request_repo.list(
        tenant_id=TenantId(tenant_id) if tenant_id is not None else None,
        state=state,
    )
    return [ProvisioningRequestResponse.from_domain(request) for request in requests]


@router.get("/requests/{request_id}", response_model=ProvisioningRequestResponse)
async def get_request(
    request_id: UUID = Path(),
    request_repo: RequestRepositoryPort = Depends(get_request_repo),
) -> ProvisioningRequestResponse:
    request = await request_repo.get(request_id)
    if request is None:
        raise ResourceNotFoundError(f"provisioning request not found: {request_id}")
    return ProvisioningRequestResponse.from_domain(request)
