"""Drift routes (§9.6): list findings (F5 badge + F6 view), resolve via
accept_actual or enforce_desired (creates a provisioning request)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query

from backend.application.ports import (
    DriftRepositoryPort,
    EventBusPort,
    InventoryRepositoryPort,
    RequestRepositoryPort,
)
from backend.application.use_cases.resolve_drift import ResolveDriftUseCase
from backend.domain.value_objects import DriftSeverity
from backend.interfaces.deps import (
    get_drift_repo,
    get_event_bus,
    get_inventory_repo,
    get_request_repo,
)
from backend.interfaces.schemas.drift import (
    DriftFindingResponse,
    ResolveDriftBody,
    ResolveDriftResponse,
)

router = APIRouter(prefix="/api/v1", tags=["drift"])


@router.get("/drift", response_model=list[DriftFindingResponse])
async def list_drift_findings(
    node_id: UUID | None = Query(default=None),
    severity: DriftSeverity | None = Query(default=None),
    drift_repo: DriftRepositoryPort = Depends(get_drift_repo),
) -> list[DriftFindingResponse]:
    findings = await drift_repo.list(node_id=node_id, severity=severity)
    return [DriftFindingResponse.from_domain(finding) for finding in findings]


@router.post("/drift/{finding_id}/resolve", response_model=ResolveDriftResponse)
async def resolve_drift_finding(
    body: ResolveDriftBody,
    finding_id: UUID = Path(),
    drift_repo: DriftRepositoryPort = Depends(get_drift_repo),
    inventory_repo: InventoryRepositoryPort = Depends(get_inventory_repo),
    request_repo: RequestRepositoryPort = Depends(get_request_repo),
    event_bus: EventBusPort | None = Depends(get_event_bus),
) -> ResolveDriftResponse:
    use_case = ResolveDriftUseCase(drift_repo, inventory_repo, request_repo, event_bus)
    finding, request = await use_case(finding_id, body.resolution)
    return ResolveDriftResponse(
        finding=DriftFindingResponse.from_domain(finding),
        provisioning_request_id=request.id if request is not None else None,
    )
