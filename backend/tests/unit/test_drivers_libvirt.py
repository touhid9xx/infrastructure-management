"""libvirt driver: Intent -> domain lifecycle against a recording fake."""

from __future__ import annotations

import pytest

from backend.domain.exceptions import ProvisioningError, ValidationError
from backend.domain.value_objects import Intent
from backend.infrastructure.drivers.compute_libvirt.driver import LibvirtDriver, build_domain_xml


class FakeLibvirt:
    def __init__(self, fail: bool = False) -> None:
        self.defined: list[str] = []
        self.started: list[str] = []
        self.destroyed: list[str] = []
        self.undefined: list[str] = []
        self.shutdown: list[str] = []
        self.fail = fail

    def define_vm(self, xml: str) -> str:
        if self.fail:
            raise RuntimeError("hypervisor unreachable")
        self.defined.append(xml)
        return "uuid-vm-1"

    def undefine_vm(self, name: str) -> None:
        self.undefined.append(name)

    def start_vm(self, name: str) -> None:
        self.started.append(name)

    def destroy_vm(self, name: str) -> None:
        self.destroyed.append(name)

    def shutdown_vm(self, name: str) -> None:
        self.shutdown.append(name)


async def test_libvirt_create_vm_defines_and_starts() -> None:
    client = FakeLibvirt()
    driver = LibvirtDriver(client)

    result = await driver.apply(
        "create_vm", Intent.from_dict({"name": "vm-1", "vcpu": 2, "memory_mb": 2048})
    )

    assert result == "uuid-vm-1"
    assert len(client.defined) == 1
    xml = client.defined[0]
    assert "<name>vm-1</name>" in xml
    assert "<vcpu>2</vcpu>" in xml
    assert "<memory unit='MiB'>2048</memory>" in xml
    assert client.started == ["vm-1"]


async def test_libvirt_create_vm_autostart_false_skips_start() -> None:
    client = FakeLibvirt()
    driver = LibvirtDriver(client)

    await driver.apply("create_vm", Intent.from_dict({"name": "vm-1", "autostart": False}))

    assert client.started == []
    assert "<vcpu>1</vcpu>" in client.defined[0]


async def test_libvirt_delete_vm_destroys_then_undefines() -> None:
    client = FakeLibvirt()
    driver = LibvirtDriver(client)

    result = await driver.apply("delete_vm", Intent.from_dict({"name": "vm-1"}))

    assert result == "vm vm-1 deleted"
    assert client.destroyed == ["vm-1"]
    assert client.undefined == ["vm-1"]


async def test_libvirt_start_and_shutdown() -> None:
    client = FakeLibvirt()
    driver = LibvirtDriver(client)

    assert await driver.apply("start_vm", Intent.from_dict({"name": "vm-1"})) == "vm vm-1 started"
    assert (
        await driver.apply("shutdown_vm", Intent.from_dict({"name": "vm-1"})) == "vm vm-1 shut down"
    )
    assert client.started == ["vm-1"]
    assert client.shutdown == ["vm-1"]


async def test_libvirt_invalid_vcpu_rejected() -> None:
    driver = LibvirtDriver(FakeLibvirt())
    with pytest.raises(ValidationError):
        await driver.apply("create_vm", Intent.from_dict({"name": "vm-1", "vcpu": 0}))


async def test_libvirt_missing_name_rejected() -> None:
    driver = LibvirtDriver(FakeLibvirt())
    with pytest.raises(ValidationError):
        await driver.apply("create_vm", Intent.from_dict({}))


async def test_libvirt_unsupported_action() -> None:
    driver = LibvirtDriver(FakeLibvirt())
    with pytest.raises(ProvisioningError, match="does not support"):
        await driver.apply("migrate_vm", Intent.from_dict({"name": "vm-1"}))


async def test_libvirt_client_failure_wrapped() -> None:
    driver = LibvirtDriver(FakeLibvirt(fail=True))
    with pytest.raises(ProvisioningError, match="hypervisor unreachable"):
        await driver.apply("create_vm", Intent.from_dict({"name": "vm-1"}))


def test_libvirt_xml_escapes_name() -> None:
    xml = build_domain_xml("a<b>&c", vcpu=1, memory_mb=512)
    assert "<name>a&lt;b&gt;&amp;c</name>" in xml
