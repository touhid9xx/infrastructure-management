"""Application PORTS (typing.Protocol): the interfaces infrastructure
adapters implement. Application code depends only on these + domain.

Async throughout: FastAPI handlers, SQLAlchemy async sessions, Redis async
client, Kafka AIO producer, and Celery enqueue all sit behind async ports.
"""

from __future__ import annotations

import builtins
from collections.abc import AsyncGenerator, Mapping
from typing import Any, Protocol
from uuid import UUID

from backend.domain.entities import (
    DriftFinding,
    ManagedNode,
    NodeRelationship,
    ProvisioningRequest,
    WiFiClient,
)
from backend.domain.value_objects import (
    Capability,
    DriftSeverity,
    Intent,
    ProposedIntent,
    RequestState,
    TenantId,
)


class InventoryRepositoryPort(Protocol):
    async def save(self, node: ManagedNode) -> None: ...

    async def get(self, node_id: UUID) -> ManagedNode | None: ...

    async def list(
        self,
        tenant_id: TenantId | None = None,
        capability: Capability | None = None,
    ) -> builtins.list[ManagedNode]: ...

    async def save_relationship(self, relationship: NodeRelationship) -> None: ...

    async def list_relationships(self, node_id: UUID) -> builtins.list[NodeRelationship]: ...


class RequestRepositoryPort(Protocol):
    async def save(self, request: ProvisioningRequest) -> None: ...

    async def get(self, request_id: UUID) -> ProvisioningRequest | None: ...

    async def get_by_idempotency_key(self, idempotency_key: str) -> ProvisioningRequest | None: ...

    async def list(
        self,
        tenant_id: TenantId | None = None,
        state: RequestState | None = None,
    ) -> builtins.list[ProvisioningRequest]: ...


class DriftRepositoryPort(Protocol):
    async def save(self, finding: DriftFinding) -> None: ...

    async def get(self, finding_id: UUID) -> DriftFinding | None: ...

    async def list_open_for_node(self, node_id: UUID) -> builtins.list[DriftFinding]: ...

    async def list(
        self,
        node_id: UUID | None = None,
        severity: DriftSeverity | None = None,
    ) -> builtins.list[DriftFinding]: ...


class NodeEnumeratorPort(Protocol):
    """Enumerates a node's actual field values (domain field names).

    Adapters translate vendor/SNMP payloads into this mapping; the
    reconciler compares it against the inventory record's desired fields.
    """

    async def enumerate(self, node: ManagedNode) -> dict[str, Any]: ...


class WiFiDiscoveryPort(Protocol):
    """Scans an access point and returns its currently associated clients
    (adapter lands in B9; stubbed in B8 tests)."""

    async def scan(self, ap_node: ManagedNode) -> builtins.list[WiFiClient]: ...


class CachePort(Protocol):
    """TTL-bound LRU cache. Keys are logical; the adapter namespaces them
    (`infra:cache:<key>`). Never used for Celery task state (separate DB)."""

    async def get(self, key: str) -> str | None: ...

    async def set(self, key: str, value: str, ttl_seconds: int) -> None: ...

    async def delete(self, key: str) -> None: ...


class EventBusPort(Protocol):
    """Domain-event publisher. Kafka adapter (B3) is the production impl;
    every request state transition MUST publish (audit source of truth)."""

    async def publish(self, topic: str, event: Mapping[str, Any]) -> None: ...


class EventStreamPort(Protocol):
    """Live domain-event stream (SSE backing). Yields (topic, event) pairs,
    optionally filtered to one request_id. Implemented by the Kafka
    consumer adapter; the stream closes when the caller stops iterating."""

    def stream(
        self,
        topics: tuple[str, ...],
        request_id: str | None = None,
    ) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]: ...


class MetricsStreamPort(Protocol):
    """Live metric frames as raw JSON strings (Redis Pub/Sub behind the
    adapter; SNMP poller + collectors publish in B6/DOCKER-D)."""

    def stream_metrics(self, capability: Capability | None = None) -> AsyncGenerator[str, None]: ...


class TaskQueuePort(Protocol):
    """Finite provisioning jobs (Celery/Redis, B6). Returns a job/task id
    the caller can poll or stream events for."""

    async def enqueue(self, task_name: str, payload: Mapping[str, Any]) -> str: ...


class VendorDriverPort(Protocol):
    """One vendor+capability adapter (B5). Translates Intent <-> vendor API;
    vendor payloads never leak above this boundary. `action` travels beside
    the Intent because requests store action separately from parameters."""

    async def apply(self, action: str, intent: Intent) -> str: ...


class DriverRegistryPort(Protocol):
    def resolve(self, capability: Capability, vendor: str) -> VendorDriverPort: ...

    def has(self, capability: Capability, vendor: str) -> bool: ...


class LlmPort(Protocol):
    """Advisory-only LLM (Ollama qwen2). Returns a structured ProposedIntent;
    execution always re-enters submit_request/approve_request (rule 32)."""

    async def propose_intent(self, prompt: str) -> ProposedIntent: ...
