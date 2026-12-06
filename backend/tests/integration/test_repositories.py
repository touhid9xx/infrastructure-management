"""SQLAlchemy repositories against in-memory SQLite (aiosqlite):
roundtrips, filters, idempotency lookup, step persistence, upsert."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.domain.entities import (
    DriftFinding,
    ManagedNode,
    NodeRelationship,
    ProvisioningRequest,
    RequestStep,
)
from backend.domain.value_objects import (
    Capability,
    DriftSeverity,
    Intent,
    NodeStatus,
    RelationshipType,
    RequestState,
    TenantId,
)
from backend.infrastructure.repositories.sqlalchemy_drift import SqlAlchemyDriftRepository
from backend.infrastructure.repositories.sqlalchemy_inventory import (
    Base,
    SqlAlchemyInventoryRepository,
)
from backend.infrastructure.repositories.sqlalchemy_request import SqlAlchemyRequestRepository


@pytest_asyncio.fixture()
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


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


def _request(key: str, tenant: str = "t1") -> ProvisioningRequest:
    return ProvisioningRequest.create(
        tenant_id=TenantId(tenant),
        requester="alice@example.com",
        capability=Capability.NETWORK,
        vendor="cisco_ios",
        action="create_vlan",
        intent=Intent.from_dict({"vlan_id": 42}),
        idempotency_key=key,
    )


async def test_inventory_save_get_roundtrip(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyInventoryRepository(session_factory)
    node = _node("sw1", "t1", {Capability.NETWORK, Capability.OS})
    await repo.save(node)

    loaded = await repo.get(node.id)
    assert loaded is not None
    assert loaded.name == "sw1"
    assert loaded.tenant_id == TenantId("t1")
    assert loaded.capabilities == frozenset({Capability.NETWORK, Capability.OS})
    assert loaded.labels == {"site": "lab"}
    assert loaded.status is NodeStatus.UP


async def test_inventory_get_missing_returns_none(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyInventoryRepository(session_factory)
    assert await repo.get(uuid4()) is None


async def test_inventory_list_filters_by_tenant_and_capability(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyInventoryRepository(session_factory)
    await repo.save(_node("sw1", "t1", {Capability.NETWORK}))
    await repo.save(_node("nas1", "t1", {Capability.FILE_STORAGE, Capability.COMPUTE}))
    await repo.save(_node("sw2", "t2", {Capability.NETWORK}))

    assert len(await repo.list()) == 3
    assert len(await repo.list(tenant_id=TenantId("t1"))) == 2
    net_t1 = await repo.list(tenant_id=TenantId("t1"), capability=Capability.NETWORK)
    assert [node.name for node in net_t1] == ["sw1"]
    compute = await repo.list(capability=Capability.COMPUTE)
    assert [node.name for node in compute] == ["nas1"]


async def test_inventory_relationships_roundtrip(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyInventoryRepository(session_factory)
    sw = _node("sw1", "t1", {Capability.NETWORK})
    host = _node("host1", "t1", {Capability.COMPUTE})
    await repo.save(sw)
    await repo.save(host)
    rel = NodeRelationship.create(
        from_node_id=host.id,
        to_node_id=sw.id,
        relationship_type=RelationshipType.UPLINK,
        metadata={"port": "Gi1/0/1"},
    )
    await repo.save_relationship(rel)

    from_host = await repo.list_relationships(host.id)
    from_sw = await repo.list_relationships(sw.id)
    assert len(from_host) == 1
    assert from_host[0].relationship_type is RelationshipType.UPLINK
    assert from_host[0].metadata == {"port": "Gi1/0/1"}
    assert len(from_sw) == 1


async def test_request_save_get_roundtrip(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyRequestRepository(session_factory)
    request = _request("roundtrip-1")
    await repo.save(request)

    loaded = await repo.get(request.id)
    assert loaded is not None
    assert loaded.requester == "alice@example.com"
    assert loaded.capability is Capability.NETWORK
    assert loaded.intent.as_dict() == {"vlan_id": 42}
    assert loaded.state is RequestState.PENDING_APPROVAL
    assert loaded.tenant_id == TenantId("t1")


async def test_request_get_missing_and_idempotency_lookup(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyRequestRepository(session_factory)
    assert await repo.get(uuid4()) is None
    assert await repo.get_by_idempotency_key("absent") is None

    request = _request("idem-1")
    await repo.save(request)
    by_key = await repo.get_by_idempotency_key("idem-1")
    assert by_key is not None
    assert by_key.id == request.id


async def test_request_state_transition_upsert(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyRequestRepository(session_factory)
    request = _request("state-1")
    await repo.save(request)

    request.transition_to(RequestState.APPROVING)
    await repo.save(request)

    loaded = await repo.get(request.id)
    assert loaded is not None
    assert loaded.state is RequestState.APPROVING
    assert len(await repo.list()) == 1


async def test_request_steps_persist_in_order(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyRequestRepository(session_factory)
    request = _request("steps-1")
    base = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    request.with_step(
        RequestStep(
            id=uuid4(),
            request_id=request.id,
            step_name="validate",
            status="completed",
            started_at=base,
        )
    )
    request.with_step(
        RequestStep(
            id=uuid4(),
            request_id=request.id,
            step_name="apply",
            status="pending",
        )
    )
    await repo.save(request)

    loaded = await repo.get(request.id)
    assert loaded is not None
    # Steps without started_at sort first (documented ordering in the mapper).
    assert [step.step_name for step in loaded.steps] == ["apply", "validate"]
    assert loaded.steps[1].status == "completed"


async def test_request_list_filters(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repo = SqlAlchemyRequestRepository(session_factory)
    first = _request("list-1", tenant="t1")
    second = _request("list-2", tenant="t2")
    second.transition_to(RequestState.APPROVING)
    await repo.save(first)
    await repo.save(second)

    assert len(await repo.list()) == 2
    assert len(await repo.list(tenant_id=TenantId("t1"))) == 1
    approving = await repo.list(state=RequestState.APPROVING)
    assert [req.id for req in approving] == [second.id]


async def test_drift_finding_roundtrip_and_open_list(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    inventory = SqlAlchemyInventoryRepository(session_factory)
    node = _node("sw1", "t1", {Capability.NETWORK})
    await inventory.save(node)
    drifts = SqlAlchemyDriftRepository(session_factory)
    finding = DriftFinding.create(
        node_id=node.id,
        capability=Capability.NETWORK,
        field="vendor",
        desired="cisco_ios",
        actual="juniper",
        severity=DriftSeverity.WARN,
    )
    await drifts.save(finding)

    loaded = await drifts.get(finding.id)
    assert loaded is not None
    assert loaded.desired == "cisco_ios"
    assert loaded.actual == "juniper"
    assert loaded.severity is DriftSeverity.WARN
    assert [f.id for f in await drifts.list_open_for_node(node.id)] == [finding.id]
    assert [f.id for f in await drifts.list(severity=DriftSeverity.WARN)] == [finding.id]
    assert await drifts.list(severity=DriftSeverity.CRITICAL) == []

    loaded.resolve()
    await drifts.save(loaded)
    assert await drifts.list_open_for_node(node.id) == []
