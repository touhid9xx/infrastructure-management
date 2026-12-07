"""Domain entities (§8 tables): ManagedNode, NodeRelationship,
ProvisioningRequest (+ RequestStep), and capability sub-resources
(Vlan, Vm, BlockVolume, FileShare, Service, Package).

Pure dataclasses, zero I/O, zero vendor shapes: adapters translate
vendor payloads into these types at the infrastructure boundary.
Persistence mapping lives in infrastructure/repositories/.
"""

from __future__ import annotations

import dataclasses
import ipaddress
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from backend.domain.exceptions import ValidationError
from backend.domain.value_objects import (
    Capability,
    DriftSeverity,
    Intent,
    NodeStatus,
    RelationshipType,
    RequestState,
    TenantId,
)


def _require_non_empty(value: str, field_name: str) -> None:
    if not value or not value.strip():
        raise ValidationError(f"{field_name} must be a non-empty string")


@dataclass
class ManagedNode:
    id: UUID
    name: str
    vendor: str
    model: str
    tenant_id: TenantId
    mgmt_endpoint: str
    status: NodeStatus
    capabilities: frozenset[Capability]
    labels: dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        _require_non_empty(self.name, "name")
        _require_non_empty(self.vendor, "vendor")
        _require_non_empty(self.model, "model")
        _require_non_empty(self.mgmt_endpoint, "mgmt_endpoint")
        self.capabilities = frozenset(self.capabilities)

    @classmethod
    def create(
        cls,
        *,
        name: str,
        vendor: str,
        model: str,
        tenant_id: TenantId,
        mgmt_endpoint: str,
        capabilities: frozenset[Capability] | set[Capability],
        status: NodeStatus = NodeStatus.UP,
        labels: dict[str, str] | None = None,
    ) -> ManagedNode:
        return cls(
            id=uuid4(),
            name=name,
            vendor=vendor,
            model=model,
            tenant_id=tenant_id,
            mgmt_endpoint=mgmt_endpoint,
            status=status,
            capabilities=frozenset(capabilities),
            labels=dict(labels or {}),
        )

    def has_capability(self, capability: Capability) -> bool:
        return capability in self.capabilities


@dataclass
class NodeRelationship:
    id: UUID
    from_node_id: UUID
    to_node_id: UUID
    relationship_type: RelationshipType
    metadata: dict[str, str] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        from_node_id: UUID,
        to_node_id: UUID,
        relationship_type: RelationshipType,
        metadata: dict[str, str] | None = None,
    ) -> NodeRelationship:
        return cls(
            id=uuid4(),
            from_node_id=from_node_id,
            to_node_id=to_node_id,
            relationship_type=relationship_type,
            metadata=dict(metadata or {}),
        )


@dataclass
class RequestStep:
    id: UUID
    request_id: UUID
    step_name: str
    status: str = "pending"
    detail: dict[str, str] = field(default_factory=dict)
    started_at: datetime | None = None
    finished_at: datetime | None = None

    def __post_init__(self) -> None:
        _require_non_empty(self.step_name, "step_name")
        _require_non_empty(self.status, "status")


# Legal state transitions (rule §8 states). Terminal states have no exits.
_ALLOWED_TRANSITIONS: dict[RequestState, frozenset[RequestState]] = {
    RequestState.PENDING_APPROVAL: frozenset({RequestState.APPROVING, RequestState.REJECTED}),
    RequestState.APPROVING: frozenset({RequestState.PROVISIONING, RequestState.REJECTED}),
    RequestState.PROVISIONING: frozenset({RequestState.COMPLETED, RequestState.FAILED}),
    RequestState.COMPLETED: frozenset(),
    RequestState.FAILED: frozenset(),
    RequestState.REJECTED: frozenset(),
}


@dataclass
class ProvisioningRequest:
    id: UUID
    tenant_id: TenantId
    requester: str
    capability: Capability
    vendor: str
    action: str
    intent: Intent
    state: RequestState
    idempotency_key: str
    model_version: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    steps: tuple[RequestStep, ...] = ()

    def __post_init__(self) -> None:
        _require_non_empty(self.requester, "requester")
        _require_non_empty(self.vendor, "vendor")
        _require_non_empty(self.action, "action")
        _require_non_empty(self.idempotency_key, "idempotency_key")

    @classmethod
    def create(
        cls,
        *,
        tenant_id: TenantId,
        requester: str,
        capability: Capability,
        vendor: str,
        action: str,
        intent: Intent,
        idempotency_key: str,
        model_version: str = "",
    ) -> ProvisioningRequest:
        now = datetime.now(UTC)
        return cls(
            id=uuid4(),
            tenant_id=tenant_id,
            requester=requester,
            capability=capability,
            vendor=vendor,
            action=action,
            intent=intent,
            state=RequestState.PENDING_APPROVAL,
            idempotency_key=idempotency_key,
            model_version=model_version,
            created_at=now,
            updated_at=now,
        )

    def transition_to_approving(self) -> None:
        self.transition_to(RequestState.APPROVING)

    def transition_to(self, new_state: RequestState) -> None:
        if new_state not in _ALLOWED_TRANSITIONS[self.state]:
            raise ValidationError(
                f"illegal state transition {self.state.value} -> {new_state.value}"
            )
        self.state = new_state
        self.updated_at = datetime.now(UTC)

    def with_step(self, step: RequestStep) -> None:
        self.steps = (*self.steps, step)
        self.updated_at = datetime.now(UTC)


@dataclass
class DriftFinding:
    id: UUID
    node_id: UUID
    capability: Capability
    field: str
    desired: object
    actual: object
    severity: DriftSeverity
    # dataclasses.field qualified: the `field: str` attribute above would
    # otherwise shadow the imported factory for type checkers.
    detected_at: datetime = dataclasses.field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None

    def __post_init__(self) -> None:
        _require_non_empty(self.field, "field")

    @classmethod
    def create(
        cls,
        *,
        node_id: UUID,
        capability: Capability,
        field: str,
        desired: object,
        actual: object,
        severity: DriftSeverity,
    ) -> DriftFinding:
        return cls(
            id=uuid4(),
            node_id=node_id,
            capability=capability,
            field=field,
            desired=desired,
            actual=actual,
            severity=severity,
        )

    @property
    def is_open(self) -> bool:
        return self.resolved_at is None

    def resolve(self) -> None:
        if self.resolved_at is None:
            self.resolved_at = datetime.now(UTC)


_MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")


def normalize_mac(value: str) -> str:
    if not _MAC_RE.match(value.strip()):
        raise ValidationError(f"invalid mac_address: {value!r}")
    return value.strip().upper()


@dataclass(frozen=True)
class WiFiClient:
    """A device associated with a Wi-Fi access point (discovery snapshot)."""

    mac_address: str
    ip_address: str
    hostname: str
    connected_at: datetime
    signal_strength: int
    ap_id: UUID

    def __post_init__(self) -> None:
        object.__setattr__(self, "mac_address", normalize_mac(self.mac_address))
        try:
            ipaddress.IPv4Address(self.ip_address)
        except ValueError as exc:
            raise ValidationError(f"invalid ip_address: {self.ip_address!r}") from exc
        _require_non_empty(self.hostname, "hostname")
        if isinstance(self.signal_strength, bool) or not (-100 <= self.signal_strength <= 0):
            raise ValidationError("signal_strength must be an integer in [-100, 0] dBm")

    @classmethod
    def create(
        cls,
        *,
        mac_address: str,
        ip_address: str,
        hostname: str,
        signal_strength: int,
        ap_id: UUID,
        connected_at: datetime | None = None,
    ) -> WiFiClient:
        return cls(
            mac_address=mac_address,
            ip_address=ip_address,
            hostname=hostname,
            connected_at=connected_at or datetime.now(UTC),
            signal_strength=signal_strength,
            ap_id=ap_id,
        )


@dataclass(frozen=True)
class Vlan:
    id: UUID
    node_id: UUID
    vlan_id: int
    name: str
    status: str = "active"


@dataclass(frozen=True)
class Vm:
    id: UUID
    node_id: UUID
    name: str
    status: str = "running"


@dataclass(frozen=True)
class BlockVolume:
    id: UUID
    node_id: UUID
    name: str
    size_gib: int
    status: str = "available"


@dataclass(frozen=True)
class FileShare:
    id: UUID
    node_id: UUID
    path: str
    quota_gib: int | None = None
    used_gib: int = 0


@dataclass(frozen=True)
class Service:
    id: UUID
    node_id: UUID
    name: str
    status: str = "running"


@dataclass(frozen=True)
class Package:
    id: UUID
    node_id: UUID
    name: str
    version: str = ""
