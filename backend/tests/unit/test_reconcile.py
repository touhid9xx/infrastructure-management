"""reconcile_node: mismatch creates findings (no duplicates), match
auto-resolves, status-down is critical. Stub enumerator, fake repos."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest

from backend.application.use_cases.reconcile_node import ReconcileNodeUseCase
from backend.domain.entities import ManagedNode
from backend.domain.exceptions import ResourceNotFoundError
from backend.domain.value_objects import Capability, DriftSeverity, TenantId
from backend.tests.conftest import FakeDriftRepository, FakeInventoryRepository


class FakeEnumerator:
    def __init__(self, snapshot: dict[str, Any]) -> None:
        self.snapshot = snapshot
        self.calls = 0

    async def enumerate(self, node: ManagedNode) -> dict[str, Any]:
        self.calls += 1
        return dict(self.snapshot)


def _node() -> ManagedNode:
    return ManagedNode.create(
        name="sw1",
        vendor="cisco_ios",
        model="C9300",
        tenant_id=TenantId("t1"),
        mgmt_endpoint="https://sw1.example.com",
        capabilities={Capability.NETWORK, Capability.OS},
    )


async def _seed(repo: FakeInventoryRepository) -> ManagedNode:
    node = _node()
    await repo.save(node)
    return node


async def test_reconcile_matching_snapshot_creates_no_findings(
    fake_inventory_repo: FakeInventoryRepository, fake_drift_repo: FakeDriftRepository
) -> None:
    node = await _seed(fake_inventory_repo)
    enumerator = FakeEnumerator(
        {
            "status": "up",
            "vendor": "cisco_ios",
            "model": "C9300",
            "mgmt_endpoint": "https://sw1.example.com",
        }
    )
    use_case = ReconcileNodeUseCase(fake_inventory_repo, fake_drift_repo, enumerator)

    created = await use_case(node.id)

    assert created == []
    assert fake_drift_repo.findings == {}


async def test_drift_detected_on_inventory_mismatch(
    fake_inventory_repo: FakeInventoryRepository, fake_drift_repo: FakeDriftRepository
) -> None:
    node = await _seed(fake_inventory_repo)
    enumerator = FakeEnumerator({"vendor": "juniper"})
    use_case = ReconcileNodeUseCase(fake_inventory_repo, fake_drift_repo, enumerator)

    created = await use_case(node.id)

    assert len(created) == 1
    finding = created[0]
    assert finding.field == "vendor"
    assert finding.desired == "cisco_ios"
    assert finding.actual == "juniper"
    assert finding.severity is DriftSeverity.WARN
    assert finding.is_open


async def test_reconcile_status_down_is_critical(
    fake_inventory_repo: FakeInventoryRepository, fake_drift_repo: FakeDriftRepository
) -> None:
    node = await _seed(fake_inventory_repo)
    use_case = ReconcileNodeUseCase(
        fake_inventory_repo, fake_drift_repo, FakeEnumerator({"status": "down"})
    )

    created = await use_case(node.id)

    assert created[0].severity is DriftSeverity.CRITICAL
    assert created[0].field == "status"


async def test_reconcile_does_not_duplicate_open_findings(
    fake_inventory_repo: FakeInventoryRepository, fake_drift_repo: FakeDriftRepository
) -> None:
    node = await _seed(fake_inventory_repo)
    enumerator = FakeEnumerator({"vendor": "juniper"})
    use_case = ReconcileNodeUseCase(fake_inventory_repo, fake_drift_repo, enumerator)

    first = await use_case(node.id)
    second = await use_case(node.id)

    assert len(first) == 1
    assert second == []
    assert len(fake_drift_repo.findings) == 1


async def test_reconcile_auto_resolves_when_back_in_sync(
    fake_inventory_repo: FakeInventoryRepository, fake_drift_repo: FakeDriftRepository
) -> None:
    node = await _seed(fake_inventory_repo)
    enumerator = FakeEnumerator({"vendor": "juniper"})
    use_case = ReconcileNodeUseCase(fake_inventory_repo, fake_drift_repo, enumerator)
    created = await use_case(node.id)

    enumerator.snapshot = {"vendor": "cisco_ios"}
    again = await use_case(node.id)

    assert again == []
    assert created[0].resolved_at is not None
    assert await fake_drift_repo.list_open_for_node(node.id) == []


async def test_reconcile_missing_node_raises_not_found(
    fake_inventory_repo: FakeInventoryRepository, fake_drift_repo: FakeDriftRepository
) -> None:
    use_case = ReconcileNodeUseCase(fake_inventory_repo, fake_drift_repo, FakeEnumerator({}))
    with pytest.raises(ResourceNotFoundError):
        await use_case(uuid4())
