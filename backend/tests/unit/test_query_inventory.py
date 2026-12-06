"""query_inventory use case with fake port: filters + get_node 404 semantics."""

from __future__ import annotations

from uuid import uuid4

import pytest

from backend.application.use_cases.query_inventory import InventoryFilter, QueryInventoryUseCase
from backend.domain.entities import ManagedNode
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import Capability, TenantId
from backend.tests.conftest import FakeInventoryRepository


def _node(name: str, tenant: str, capabilities: set[Capability]) -> ManagedNode:
    return ManagedNode.create(
        name=name,
        vendor="cisco_ios",
        model="C9300",
        tenant_id=TenantId(tenant),
        mgmt_endpoint=f"https://{name}.example.com",
        capabilities=capabilities,
    )


async def test_query_inventory_lists_all_nodes(
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    await fake_inventory_repo.save(_node("sw1", "t1", {Capability.NETWORK}))
    await fake_inventory_repo.save(_node("nas1", "t1", {Capability.FILE_STORAGE}))
    use_case = QueryInventoryUseCase(fake_inventory_repo)

    nodes = await use_case(InventoryFilter())
    assert {node.name for node in nodes} == {"sw1", "nas1"}


async def test_query_inventory_filters_by_tenant(
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    await fake_inventory_repo.save(_node("sw1", "t1", {Capability.NETWORK}))
    await fake_inventory_repo.save(_node("sw2", "t2", {Capability.NETWORK}))
    use_case = QueryInventoryUseCase(fake_inventory_repo)

    nodes = await use_case(InventoryFilter(tenant_id=TenantId("t2")))
    assert [node.name for node in nodes] == ["sw2"]


async def test_query_inventory_filters_by_capability(
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    await fake_inventory_repo.save(_node("sw1", "t1", {Capability.NETWORK}))
    await fake_inventory_repo.save(_node("vmhost", "t1", {Capability.COMPUTE}))
    use_case = QueryInventoryUseCase(fake_inventory_repo)

    nodes = await use_case(InventoryFilter(capability=Capability.COMPUTE))
    assert [node.name for node in nodes] == ["vmhost"]


async def test_get_node_returns_saved_node(
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    node = _node("sw1", "t1", {Capability.NETWORK})
    await fake_inventory_repo.save(node)
    use_case = QueryInventoryUseCase(fake_inventory_repo)

    assert (await use_case.get_node(node.id)).name == "sw1"


async def test_get_node_missing_raises_not_found(
    fake_inventory_repo: FakeInventoryRepository,
) -> None:
    use_case = QueryInventoryUseCase(fake_inventory_repo)
    with pytest.raises(ResourceNotFoundError):
        await use_case.get_node(uuid4())
