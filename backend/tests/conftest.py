"""Shared fixtures.

HTTP: `client` uses the context-manager form so lifespan runs (builds the
container, attaches app.state) exactly as under uvicorn.
Ports: in-memory fakes for unit tests (no Redis/Kafka/Celery/vendor SDKs).
"""

from __future__ import annotations

import builtins
from collections.abc import Iterator, Mapping
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.composition.app_factory import create_app
from backend.core.config import Settings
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
    TenantId,
)


@pytest.fixture()
def settings() -> Settings:
    return Settings(environment="test", cors_origins="http://localhost:3000")


@pytest.fixture()
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture()
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


class FakeInventoryRepository:
    def __init__(self) -> None:
        self.nodes: dict[UUID, ManagedNode] = {}
        self.relationships: list[NodeRelationship] = []

    async def save(self, node: ManagedNode) -> None:
        self.nodes[node.id] = node

    async def get(self, node_id: UUID) -> ManagedNode | None:
        return self.nodes.get(node_id)

    async def list(
        self,
        tenant_id: TenantId | None = None,
        capability: Capability | None = None,
    ) -> builtins.list[ManagedNode]:
        nodes = list(self.nodes.values())
        if tenant_id is not None:
            nodes = [node for node in nodes if node.tenant_id == tenant_id]
        if capability is not None:
            nodes = [node for node in nodes if node.has_capability(capability)]
        return nodes

    async def save_relationship(self, relationship: NodeRelationship) -> None:
        self.relationships.append(relationship)

    async def list_relationships(self, node_id: UUID) -> builtins.list[NodeRelationship]:
        return [
            rel
            for rel in self.relationships
            if rel.from_node_id == node_id or rel.to_node_id == node_id
        ]


class FakeRequestRepository:
    def __init__(self) -> None:
        self.requests: dict[UUID, ProvisioningRequest] = {}
        self.save_count = 0

    async def save(self, request: ProvisioningRequest) -> None:
        self.save_count += 1
        self.requests[request.id] = request

    async def get(self, request_id: UUID) -> ProvisioningRequest | None:
        return self.requests.get(request_id)

    async def get_by_idempotency_key(self, idempotency_key: str) -> ProvisioningRequest | None:
        for request in self.requests.values():
            if request.idempotency_key == idempotency_key:
                return request
        return None

    async def list(
        self,
        tenant_id: TenantId | None = None,
        state: Any = None,
    ) -> builtins.list[ProvisioningRequest]:
        requests = list(self.requests.values())
        if tenant_id is not None:
            requests = [req for req in requests if req.tenant_id == tenant_id]
        if state is not None:
            requests = [req for req in requests if req.state == state]
        return requests


class FakeDriftRepository:
    def __init__(self) -> None:
        self.findings: dict[UUID, DriftFinding] = {}

    async def save(self, finding: DriftFinding) -> None:
        self.findings[finding.id] = finding

    async def get(self, finding_id: UUID) -> DriftFinding | None:
        return self.findings.get(finding_id)

    async def list_open_for_node(self, node_id: UUID) -> list[DriftFinding]:
        return [
            finding
            for finding in self.findings.values()
            if finding.node_id == node_id and finding.is_open
        ]

    async def list(
        self,
        node_id: UUID | None = None,
        severity: DriftSeverity | None = None,
    ) -> list[DriftFinding]:
        findings = list(self.findings.values())
        if node_id is not None:
            findings = [f for f in findings if f.node_id == node_id]
        if severity is not None:
            findings = [f for f in findings if f.severity == severity]
        return findings


class FakeCache:
    def __init__(self) -> None:
        self.store: dict[str, tuple[str, int]] = {}

    async def get(self, key: str) -> str | None:
        entry = self.store.get(key)
        return entry[0] if entry is not None else None

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self.store[key] = (value, ttl_seconds)

    async def delete(self, key: str) -> None:
        self.store.pop(key, None)


class FakeEventBus:
    def __init__(self) -> None:
        self.published: list[tuple[str, dict[str, Any]]] = []

    async def publish(self, topic: str, event: Mapping[str, Any]) -> None:
        self.published.append((topic, dict(event)))


class FakeWiFiDiscovery:
    """WiFiDiscoveryPort fake: `clients` is whatever the test last set."""

    def __init__(self, clients: list[WiFiClient] | None = None) -> None:
        self.clients: list[WiFiClient] = list(clients or [])
        self.scan_calls: list[UUID] = []

    async def scan(self, ap_node: ManagedNode) -> list[WiFiClient]:
        self.scan_calls.append(ap_node.id)
        return list(self.clients)


class FakeTaskQueue:
    def __init__(self) -> None:
        self.enqueued: list[tuple[str, dict[str, Any]]] = []

    async def enqueue(self, task_name: str, payload: Mapping[str, Any]) -> str:
        self.enqueued.append((task_name, dict(payload)))
        return f"job-{len(self.enqueued)}"


class FakeDriverRegistry:
    def __init__(self, drivers: dict[tuple[Capability, str], Any] | None = None) -> None:
        self.drivers = drivers or {}

    def resolve(self, capability: Capability, vendor: str) -> Any:
        return self.drivers[(capability, vendor)]

    def has(self, capability: Capability, vendor: str) -> bool:
        return (capability, vendor) in self.drivers


class FakeLlm:
    def __init__(self, proposal: ProposedIntent | None = None) -> None:
        self.proposal = proposal or ProposedIntent(
            capability=Capability.NETWORK,
            vendor="cisco_ios",
            action="create_vlan",
            intent=Intent.from_dict({"vlan_id": 42}),
            rationale="Stub proposal from FakeLlm.",
            model_version="fake-llm",
        )
        self.prompts: list[str] = []

    async def propose_intent(self, prompt: str) -> ProposedIntent:
        self.prompts.append(prompt)
        return self.proposal


@pytest.fixture()
def fake_inventory_repo() -> FakeInventoryRepository:
    return FakeInventoryRepository()


@pytest.fixture()
def fake_request_repo() -> FakeRequestRepository:
    return FakeRequestRepository()


@pytest.fixture()
def fake_drift_repo() -> FakeDriftRepository:
    return FakeDriftRepository()


@pytest.fixture()
def fake_cache() -> FakeCache:
    return FakeCache()


@pytest.fixture()
def fake_event_bus() -> FakeEventBus:
    return FakeEventBus()


@pytest.fixture()
def fake_wifi_scanner() -> FakeWiFiDiscovery:
    return FakeWiFiDiscovery()


@pytest.fixture()
def fake_task_queue() -> FakeTaskQueue:
    return FakeTaskQueue()


@pytest.fixture()
def fake_driver_registry() -> FakeDriverRegistry:
    return FakeDriverRegistry()


@pytest.fixture()
def fake_llm() -> FakeLlm:
    return FakeLlm()
