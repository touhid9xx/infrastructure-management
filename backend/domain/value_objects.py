"""Value objects: TenantId, ResourceId, Intent, RequestState, NodeStatus,
RelationshipType. Immutable, validated at construction, no I/O.
Vendor-specific payloads never live here — Intent carries only the
vendor-neutral parameter mapping; adapters translate it per vendor."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from backend.domain.exceptions import ValidationError


@dataclass(frozen=True)
class TenantId:
    value: str

    def __post_init__(self) -> None:
        if not self.value or not self.value.strip() or self.value != self.value.strip():
            raise ValidationError("tenant_id must be a non-empty trimmed string")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class ResourceId:
    value: UUID

    @classmethod
    def create(cls) -> ResourceId:
        return cls(uuid4())

    @classmethod
    def parse(cls, raw: str) -> ResourceId:
        try:
            return cls(UUID(raw))
        except ValueError as exc:
            raise ValidationError(f"invalid resource id: {raw!r}") from exc

    def __str__(self) -> str:
        return str(self.value)


class Capability(StrEnum):
    """Persisted values match the §8 tables: net|compute|san|nas|os
    (plus wifi, added by the Wi-Fi extension — a node can carry several).

    Lives here (not capabilities.py) so entities can type capability sets
    without a capabilities<->entities import cycle; capabilities.py
    re-exports it as the capability-facing home.
    """

    NETWORK = "net"
    COMPUTE = "compute"
    BLOCK_STORAGE = "san"
    FILE_STORAGE = "nas"
    OS = "os"
    WIFI = "wifi"


class RequestState(StrEnum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVING = "APPROVING"
    PROVISIONING = "PROVISIONING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"


class NodeStatus(StrEnum):
    UP = "up"
    DOWN = "down"
    WARN = "warn"
    UNREACHABLE = "unreachable"


class DriftSeverity(StrEnum):
    INFO = "info"
    WARN = "warn"
    CRITICAL = "critical"


class RelationshipType(StrEnum):
    UPLINK = "uplink"
    HOSTS = "hosts"
    EXPORTS = "exports"
    MAPS = "maps"
    RUNS_ON = "runs_on"


@dataclass(frozen=True)
class ProposedIntent:
    """Structured LLM proposal (advisory only, rule 32): the caller must
    still submit it through the normal request pipeline to execute."""

    capability: Capability
    vendor: str
    action: str
    intent: Intent
    rationale: str = ""
    model_version: str = ""


@dataclass(frozen=True)
class Intent:
    """Vendor-neutral provisioning intent (action parameters).

    Wraps a plain mapping; defensively copied in and out so callers can never
    mutate a stored intent. Keys must be non-empty strings.
    """

    data: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for key in self.data:
            if not isinstance(key, str) or not key.strip():
                raise ValidationError("intent keys must be non-empty strings")
        object.__setattr__(self, "data", copy.deepcopy(dict(self.data)))

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Intent:
        return cls(data=raw)

    def as_dict(self) -> dict[str, Any]:
        return copy.deepcopy(self.data)

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)
