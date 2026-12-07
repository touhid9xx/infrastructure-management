"""Capability composition (rule 31): one node, multiple capabilities;
protocols compose structurally with no NotImplemented stubs."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from backend.domain.capabilities import (
    BlockStorageCapable,
    Capability,
    ComputeCapable,
    FileStorageCapable,
    NetworkCapable,
    OsCapable,
)
from backend.domain.entities import (
    BlockVolume,
    FileShare,
    ManagedNode,
    Package,
    Service,
    Vlan,
    Vm,
)
from backend.domain.exceptions import ValidationError
from backend.domain.value_objects import NodeStatus, TenantId


def _node(capabilities: set[Capability]) -> ManagedNode:
    return ManagedNode.create(
        name="nas-01",
        vendor="netapp",
        model="AFF-A250",
        tenant_id=TenantId("t1"),
        mgmt_endpoint="https://nas-01.example.com",
        capabilities=capabilities,
    )


def test_capability_enum_values_match_persisted_strings() -> None:
    assert [capability.value for capability in Capability] == [
        "net",
        "compute",
        "san",
        "nas",
        "os",
        "wifi",
    ]
    assert NodeStatus.UP.value == "up"
    assert NodeStatus.UNREACHABLE.value == "unreachable"


def test_wifi_capable_protocol_is_structural() -> None:
    from backend.domain.capabilities import WiFiCapable
    from backend.domain.entities import WiFiClient

    class ApView:
        def list_connected_clients(self) -> list[WiFiClient]:
            return []

    assert isinstance(ApView(), WiFiCapable)
    assert not isinstance(object(), WiFiCapable)


def test_node_with_multiple_capabilities_reports_each() -> None:
    # The §3 example: a NAS that also runs VMs.
    node = _node({Capability.FILE_STORAGE, Capability.COMPUTE})

    assert node.has_capability(Capability.FILE_STORAGE)
    assert node.has_capability(Capability.COMPUTE)
    assert not node.has_capability(Capability.NETWORK)
    assert not node.has_capability(Capability.BLOCK_STORAGE)


def test_node_defaults_to_up_with_empty_labels() -> None:
    node = _node({Capability.NETWORK})
    assert node.status is NodeStatus.UP
    assert node.labels == {}
    assert node.id


def test_managed_node_rejects_blank_name() -> None:
    import pytest

    with pytest.raises(ValidationError):
        ManagedNode.create(
            name=" ",
            vendor="cisco",
            model="C9300",
            tenant_id=TenantId("t1"),
            mgmt_endpoint="https://sw1.example.com",
            capabilities={Capability.NETWORK},
        )


@dataclass
class LabNasVmNode:
    """Test double composing three capability bases structurally."""

    vlans: tuple[Vlan, ...] = ()
    vms: tuple[Vm, ...] = ()
    file_shares: tuple[FileShare, ...] = ()
    block_volumes: tuple[BlockVolume, ...] = ()
    services: tuple[Service, ...] = ()
    packages: tuple[Package, ...] = ()


def test_capability_protocols_compose_on_one_node() -> None:
    node_id = uuid4()
    node = LabNasVmNode(
        vlans=(Vlan(id=uuid4(), node_id=node_id, vlan_id=42, name="prod"),),
        vms=(Vm(id=uuid4(), node_id=node_id, name="vm-1"),),
        file_shares=(FileShare(id=uuid4(), node_id=node_id, path="/exports/data"),),
    )

    assert isinstance(node, NetworkCapable)
    assert isinstance(node, ComputeCapable)
    assert isinstance(node, FileStorageCapable)
    assert isinstance(node, BlockStorageCapable)
    assert isinstance(node, OsCapable)
    assert node.vlans[0].vlan_id == 42
    assert node.file_shares[0].path == "/exports/data"


def test_plain_object_is_not_capability_capable() -> None:
    assert not isinstance(object(), NetworkCapable)
    assert not isinstance(object(), FileStorageCapable)
