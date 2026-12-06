"""DriverRegistry routing: (capability, vendor) -> correct driver instance,
duplicate registration, missing-driver errors, default registry wiring."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from backend.domain.exceptions import ProvisioningError, ResourceNotFoundError
from backend.domain.value_objects import Capability, Intent
from backend.infrastructure.drivers.compute_libvirt.driver import LibvirtDriver
from backend.infrastructure.drivers.net_cisco_ios.driver import CiscoIosDriver
from backend.infrastructure.drivers.registry import (
    DriverRegistry,
    UnavailableVendorClient,
    build_default_registry,
)
from backend.infrastructure.drivers.san_netapp_ontap.driver import NetAppOntapDriver
from backend.tests.unit.test_drivers_cisco_ios import FakeCiscoClient
from backend.tests.unit.test_drivers_libvirt import FakeLibvirt
from backend.tests.unit.test_drivers_netapp import FakeNetApp


class DummyDriver:
    def __init__(self, label: str) -> None:
        self.label = label

    async def apply(self, action: str, intent: Intent) -> str:
        return self.label


def _registry() -> DriverRegistry:
    registry = DriverRegistry()
    registry.register(Capability.NETWORK, "cisco_ios", CiscoIosDriver(FakeCiscoClient()))
    registry.register(Capability.COMPUTE, "libvirt", LibvirtDriver(FakeLibvirt()))
    registry.register(Capability.BLOCK_STORAGE, "netapp_ontap", NetAppOntapDriver(FakeNetApp()))
    return registry


async def test_capability_registry_routes_to_correct_vendor_adapter() -> None:
    registry = _registry()

    assert isinstance(registry.resolve(Capability.NETWORK, "cisco_ios"), CiscoIosDriver)
    assert isinstance(registry.resolve(Capability.COMPUTE, "libvirt"), LibvirtDriver)
    netapp = registry.resolve(Capability.BLOCK_STORAGE, "netapp_ontap")
    assert isinstance(netapp, NetAppOntapDriver)

    result = await netapp.apply("create_volume", Intent.from_dict({"name": "vol1", "size_gib": 10}))
    assert result == "uuid-vol1"


def test_registry_has_and_vendors_for() -> None:
    registry = _registry()
    assert registry.has(Capability.NETWORK, "cisco_ios")
    assert not registry.has(Capability.NETWORK, "juniper")
    assert registry.vendors_for(Capability.NETWORK) == ["cisco_ios"]
    assert registry.vendors_for(Capability.OS) == []


def test_registry_duplicate_registration_raises() -> None:
    registry = _registry()
    with pytest.raises(ProvisioningError, match="already registered"):
        registry.register(Capability.NETWORK, "cisco_ios", DummyDriver("dup"))


def test_registry_missing_driver_raises_not_found() -> None:
    registry = _registry()
    with pytest.raises(ResourceNotFoundError, match="no driver registered"):
        registry.resolve(Capability.OS, "linux_ssh")


def test_default_registry_has_b5_drivers() -> None:
    registry = build_default_registry()
    assert registry.has(Capability.NETWORK, "cisco_ios")
    assert registry.has(Capability.COMPUTE, "libvirt")
    assert registry.has(Capability.BLOCK_STORAGE, "netapp_ontap")
    assert isinstance(registry.resolve(Capability.NETWORK, "cisco_ios"), CiscoIosDriver)


async def test_default_registry_apply_fails_loudly_until_lab() -> None:
    registry = build_default_registry()
    driver = registry.resolve(Capability.NETWORK, "cisco_ios")
    with pytest.raises(ProvisioningError, match="DOCKER-D"):
        await driver.apply("create_vlan", Intent.from_dict({"vlan_id": 42}))


def test_unavailable_client_all_methods_raise() -> None:
    client = UnavailableVendorClient(Capability.NETWORK, "cisco_ios")
    calls: list[Callable[[], object]] = [
        lambda: client.execute(["show version"]),
        lambda: client.define_vm("<domain/>"),
        lambda: client.undefine_vm("vm"),
        lambda: client.start_vm("vm"),
        lambda: client.destroy_vm("vm"),
        lambda: client.shutdown_vm("vm"),
        lambda: client.create_volume("v", 1, "aggr1"),
        lambda: client.delete_volume("v"),
        lambda: client.create_lun("v", "l", "linux"),
    ]
    for call in calls:
        with pytest.raises(ProvisioningError, match="DOCKER-D"):
            call()
