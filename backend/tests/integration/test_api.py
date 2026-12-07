"""API integration via TestClient with a swapped test Container
(fake repos/cache/bus/task-queue/streams — no Postgres/Redis/Kafka)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, Iterator, Mapping
from typing import Any, cast

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis.asyncio import Redis

from backend.composition.container import Container
from backend.core.config import Settings
from backend.domain.entities import DriftFinding, ManagedNode, NodeRelationship
from backend.domain.value_objects import Capability, DriftSeverity, RelationshipType, TenantId
from backend.infrastructure.external.redis_metrics import RedisMetricsStream
from backend.tests.conftest import (
    FakeCache,
    FakeDriftRepository,
    FakeEventBus,
    FakeInventoryRepository,
    FakeLlm,
    FakeRequestRepository,
    FakeTaskQueue,
    FakeWiFiDiscovery,
)


class FakeEventStream:
    def __init__(self, events: list[tuple[str, dict[str, Any]]]) -> None:
        self.events = events
        self.calls: list[tuple[tuple[str, ...], str | None]] = []

    async def stream(
        self,
        topics: tuple[str, ...],
        request_id: str | None = None,
    ) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]:
        self.calls.append((topics, request_id))
        for topic, event in self.events:
            if topics and topic not in topics:
                continue
            if request_id is not None and event.get("request_id") != request_id:
                continue
            yield topic, event


class FakeMetricsStream:
    async def stream_metrics(
        self, capability: Capability | None = None
    ) -> AsyncGenerator[str, None]:
        suffix = capability.value if capability is not None else "all"
        yield json.dumps({"capability": suffix, "value": 1})


@pytest.fixture()
def api_client(
    app: FastAPI,
    settings: Settings,
    fake_inventory_repo: FakeInventoryRepository,
    fake_request_repo: FakeRequestRepository,
    fake_event_bus: FakeEventBus,
    fake_task_queue: FakeTaskQueue,
    fake_drift_repo: FakeDriftRepository,
    fake_llm: FakeLlm,
    fake_wifi_scanner: FakeWiFiDiscovery,
) -> Iterator[TestClient]:
    event_stream = FakeEventStream(
        [
            (
                "infra.request.created",
                {"request_id": "r-1", "state": "PENDING_APPROVAL"},
            ),
            (
                "infra.request.approved",
                {"request_id": "r-1", "state": "APPROVING"},
            ),
            (
                "infra.request.created",
                {"request_id": "r-2", "state": "PENDING_APPROVAL"},
            ),
            (
                "infra.wifi.client_joined",
                {"ap_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "hostname": "phone-1"},
            ),
        ]
    )
    with TestClient(app) as client:
        # Swap the lifespan-built container for the test container. The
        # replaced real container's lazy clients (producer/engine) never
        # connected, so nothing leaks in tests.
        app.state.container = Container(
            settings=settings,
            cache=FakeCache(),
            inventory_repo=fake_inventory_repo,
            request_repo=fake_request_repo,
            drift_repo=fake_drift_repo,
            event_bus=fake_event_bus,
            event_stream=event_stream,
            metrics_stream=FakeMetricsStream(),
            task_queue=fake_task_queue,
            llm=fake_llm,
            wifi_scanner=fake_wifi_scanner,
        )
        yield client


def _node(name: str, tenant: str, capabilities: set[Capability]) -> ManagedNode:
    return ManagedNode.create(
        name=name,
        vendor="cisco_ios",
        model="C9300",
        tenant_id=TenantId(tenant),
        mgmt_endpoint=f"https://{name}.example.com",
        capabilities=capabilities,
        labels={"site": "lab"},
    )


def _seed_inventory(repo: FakeInventoryRepository) -> tuple[ManagedNode, ManagedNode]:
    sw = _node("sw1", "t1", {Capability.NETWORK, Capability.OS})
    nas = _node("nas1", "t1", {Capability.FILE_STORAGE, Capability.COMPUTE})
    asyncio.run(repo.save(sw))
    asyncio.run(repo.save(nas))
    return sw, nas


SUBMIT_BODY: dict[str, Any] = {
    "tenant_id": "t1",
    "requester": "alice@example.com",
    "capability": "net",
    "vendor": "cisco_ios",
    "action": "create_vlan",
    "intent": {"vlan_id": 42},
    "idempotency_key": "req-0001",
}


def test_inventory_list_returns_nodes_in_f3_shape(
    api_client: TestClient, fake_inventory_repo: FakeInventoryRepository
) -> None:
    _seed_inventory(fake_inventory_repo)

    response = api_client.get("/api/v1/inventory")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list) and len(body) == 2
    first = body[0]
    assert set(first) == {
        "id",
        "name",
        "vendor",
        "model",
        "tenant_id",
        "mgmt_endpoint",
        "status",
        "capabilities",
        "labels",
        "created_at",
    }
    assert first["tenant_id"] == "t1"
    assert first["status"] == "up"


def test_inventory_filters_by_tenant_and_capability(
    api_client: TestClient, fake_inventory_repo: FakeInventoryRepository
) -> None:
    _seed_inventory(fake_inventory_repo)

    by_capability = api_client.get("/api/v1/inventory", params={"capability": "nas"})
    assert by_capability.status_code == 200
    assert [n["name"] for n in by_capability.json()] == ["nas1"]

    by_tenant = api_client.get("/api/v1/inventory", params={"tenant_id": "absent"})
    assert by_tenant.status_code == 200
    assert by_tenant.json() == []


def test_get_node_and_missing_node_envelope(
    api_client: TestClient, fake_inventory_repo: FakeInventoryRepository
) -> None:
    sw, _nas = _seed_inventory(fake_inventory_repo)

    found = api_client.get(f"/api/v1/nodes/{sw.id}")
    assert found.status_code == 200
    assert found.json()["name"] == "sw1"

    missing = api_client.get("/api/v1/nodes/99999999-9999-4999-8999-999999999999")
    assert missing.status_code == 404
    error = missing.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"]


def test_node_relationships_route(
    api_client: TestClient, fake_inventory_repo: FakeInventoryRepository
) -> None:
    sw, nas = _seed_inventory(fake_inventory_repo)
    rel = NodeRelationship.create(
        from_node_id=nas.id,
        to_node_id=sw.id,
        relationship_type=RelationshipType.UPLINK,
    )
    asyncio.run(fake_inventory_repo.save_relationship(rel))

    response = api_client.get(f"/api/v1/nodes/{sw.id}/relationships")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["relationship_type"] == "uplink"
    assert body[0]["to_node_id"] == str(sw.id)


def test_submit_request_returns_202_and_persists(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/requests", json=SUBMIT_BODY)

    assert response.status_code == 202
    body = response.json()
    assert body["state"] == "PENDING_APPROVAL"
    assert body["tenant_id"] == "t1"
    assert body["capability"] == "net"

    fetched = api_client.get(f"/api/v1/requests/{body['request_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["intent"] == {"vlan_id": 42}
    assert fetched.json()["steps"] == []


def test_submit_request_idempotent_replay_same_id(api_client: TestClient) -> None:
    first = api_client.post("/api/v1/requests", json=SUBMIT_BODY)
    second = api_client.post("/api/v1/requests", json=SUBMIT_BODY)

    assert first.status_code == second.status_code == 202
    assert first.json()["request_id"] == second.json()["request_id"]


def test_submit_request_invalid_capability_is_422_envelope(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/requests", json={**SUBMIT_BODY, "capability": "bogus"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_approve_flow_and_self_approval_403(api_client: TestClient) -> None:
    submitted = api_client.post("/api/v1/requests", json=SUBMIT_BODY)
    request_id = submitted.json()["request_id"]

    self_approve = api_client.post(
        f"/api/v1/requests/{request_id}/approve", json={"approver": "alice@example.com"}
    )
    assert self_approve.status_code == 403
    assert self_approve.json()["error"]["code"] == "policy_violation"

    approved = api_client.post(
        f"/api/v1/requests/{request_id}/approve", json={"approver": "bob@example.com"}
    )
    assert approved.status_code == 202
    assert approved.json()["state"] == "APPROVING"

    listed = api_client.get("/api/v1/requests", params={"state": "APPROVING"})
    assert [r["id"] for r in listed.json()] == [request_id]


def test_reject_flow_returns_202_rejected(api_client: TestClient) -> None:
    submitted = api_client.post("/api/v1/requests", json=SUBMIT_BODY)
    request_id = submitted.json()["request_id"]

    rejected = api_client.post(
        f"/api/v1/requests/{request_id}/reject", json={"approver": "bob@example.com"}
    )

    assert rejected.status_code == 202
    assert rejected.json()["state"] == "REJECTED"
    fetched = api_client.get(f"/api/v1/requests/{request_id}")
    assert fetched.json()["state"] == "REJECTED"


def test_stream_events_sse_filters_by_request_id(api_client: TestClient, app: FastAPI) -> None:
    response = api_client.get("/api/v1/stream/events", params={"request_id": "r-1"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    text = response.text
    assert "event: infra.request.created" in text
    assert '"request_id": "r-1"' in text
    assert '"request_id": "r-2"' not in text


def test_stream_events_task_id_alias(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/stream/events", params={"task_id": "r-2"})

    assert response.status_code == 200
    assert response.text.count("event: infra.request.created") == 1
    assert '"request_id": "r-2"' in response.text


def test_stream_metrics_sse(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/stream/metrics", params={"capability": "net"})

    assert response.status_code == 200
    assert "event: metrics" in response.text
    assert '"capability": "net"' in response.text


def test_assistant_query_returns_advisory_proposal(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/assistant/query",
        json={"prompt": "create prod vlan 42", "tenant_id": "t1"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["advisory_only"] is True
    proposal = body["proposal"]
    assert proposal["capability"] == "net"
    assert proposal["vendor"] == "cisco_ios"
    assert proposal["action"] == "create_vlan"
    assert proposal["intent"] == {"vlan_id": 42}
    assert "execute" not in body["proposal"]


def test_assistant_query_blank_prompt_is_422(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/assistant/query", json={"prompt": ""})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_wifi_clients_returns_discovered_clients(
    api_client: TestClient,
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
) -> None:
    ap = ManagedNode.create(
        name="ap-01",
        vendor="cisco_ios",
        model="Catalyst 9800",
        tenant_id=TenantId("t1"),
        mgmt_endpoint="https://ap-01.example.com",
        capabilities={Capability.WIFI, Capability.NETWORK},
    )
    asyncio.run(fake_inventory_repo.save(ap))
    from backend.domain.entities import WiFiClient

    fake_wifi_scanner.clients = [
        WiFiClient.create(
            mac_address="aa:bb:cc:dd:ee:01",
            ip_address="192.168.10.42",
            hostname="phone-1",
            signal_strength=-55,
            ap_id=ap.id,
        )
    ]

    response = api_client.get("/api/v1/wifi/clients")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["mac_address"] == "AA:BB:CC:DD:EE:01"
    assert body[0]["hostname"] == "phone-1"
    assert body[0]["ap_id"] == str(ap.id)

    by_ap = api_client.get("/api/v1/wifi/clients", params={"ap_id": str(ap.id)})
    assert by_ap.status_code == 200
    assert len(by_ap.json()) == 1


def test_wifi_clients_unknown_ap_is_404(api_client: TestClient) -> None:
    response = api_client.get(
        "/api/v1/wifi/clients", params={"ap_id": "99999999-9999-4999-8999-999999999999"}
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_wifi_stream_sse_emits_join_events(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/wifi/stream")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: infra.wifi.client_joined" in response.text
    assert '"hostname": "phone-1"' in response.text
    assert "infra.request.created" not in response.text


async def test_redis_metrics_stream_yields_published_frames() -> None:
    client: Redis = cast(Redis, FakeRedis(decode_responses=False))
    stream = RedisMetricsStream(client)
    agen = stream.stream_metrics(Capability.NETWORK)
    task = asyncio.create_task(agen.__anext__())
    try:
        for _ in range(50):
            await client.publish("infra:metrics:net", b'{"interface":"eth0","value":7}')
            if task.done():
                break
            await asyncio.sleep(0.02)
        frame = await asyncio.wait_for(task, timeout=2.0)
        assert '"eth0"' in frame
    finally:
        await agen.aclose()
        await client.aclose()


def test_drift_list_and_accept_actual_resolve(
    api_client: TestClient,
    fake_drift_repo: FakeDriftRepository,
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    sw, _nas = _seed_inventory(fake_inventory_repo)
    finding = DriftFinding.create(
        node_id=sw.id,
        capability=Capability.NETWORK,
        field="vendor",
        desired="cisco_ios",
        actual="juniper",
        severity=DriftSeverity.WARN,
    )
    asyncio.run(fake_drift_repo.save(finding))

    listed = api_client.get("/api/v1/drift", params={"node_id": str(sw.id)})
    assert listed.status_code == 200
    assert [f["id"] for f in listed.json()] == [str(finding.id)]
    assert listed.json()[0]["desired"] == "cisco_ios"

    resolved = api_client.post(
        f"/api/v1/drift/{finding.id}/resolve", json={"resolution": "accept_actual"}
    )
    assert resolved.status_code == 200
    body = resolved.json()
    assert body["finding"]["resolved_at"] is not None
    assert body["provisioning_request_id"] is None


def test_drift_enforce_desired_creates_provisioning_request(
    api_client: TestClient,
    fake_drift_repo: FakeDriftRepository,
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    sw, _nas = _seed_inventory(fake_inventory_repo)
    finding = DriftFinding.create(
        node_id=sw.id,
        capability=Capability.NETWORK,
        field="model",
        desired="C9300",
        actual="C9200",
        severity=DriftSeverity.WARN,
    )
    asyncio.run(fake_drift_repo.save(finding))

    response = api_client.post(
        f"/api/v1/drift/{finding.id}/resolve", json={"resolution": "enforce_desired"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provisioning_request_id"] is not None
    assert body["finding"]["resolved_at"] is None  # stays open until reconcile sees the fix
    created = api_client.get(f"/api/v1/requests/{body['provisioning_request_id']}")
    assert created.status_code == 200
    assert created.json()["action"] == "enforce_desired"
    assert created.json()["requester"] == "drift-reconciler"
