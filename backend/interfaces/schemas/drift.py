"""Drift-finding boundary schemas (§9.6). Matches the F5 frontend contract
(frontend/src/lib/api/drift.ts)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.domain.entities import DriftFinding
from backend.domain.value_objects import Capability, DriftSeverity


class DriftFindingResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    node_id: UUID
    capability: Capability
    field: str
    desired: Any
    actual: Any
    severity: DriftSeverity
    detected_at: datetime
    resolved_at: datetime | None

    @classmethod
    def from_domain(cls, finding: DriftFinding) -> DriftFindingResponse:
        return cls(
            id=finding.id,
            node_id=finding.node_id,
            capability=finding.capability,
            field=finding.field,
            desired=finding.desired,
            actual=finding.actual,
            severity=finding.severity,
            detected_at=finding.detected_at,
            resolved_at=finding.resolved_at,
        )


class ResolveDriftBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution: Literal["accept_actual", "enforce_desired"]


class ResolveDriftResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding: DriftFindingResponse
    provisioning_request_id: UUID | None
