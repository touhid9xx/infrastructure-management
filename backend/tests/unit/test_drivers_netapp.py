"""NetApp ONTAP driver: Intent -> volume/LUN calls against a recording fake."""

from __future__ import annotations

import pytest

from backend.domain.exceptions import ProvisioningError, ValidationError
from backend.domain.value_objects import Intent
from backend.infrastructure.drivers.san_netapp_ontap.driver import NetAppOntapDriver


class FakeNetApp:
    def __init__(self, fail: bool = False) -> None:
        self.volumes: list[tuple[str, int, str]] = []
        self.deleted: list[str] = []
        self.luns: list[tuple[str, str, str]] = []
        self.fail = fail

    def create_volume(self, name: str, size_gib: int, aggregate: str) -> str:
        if self.fail:
            raise RuntimeError("ontap api 500")
        self.volumes.append((name, size_gib, aggregate))
        return f"uuid-{name}"

    def delete_volume(self, name: str) -> None:
        self.deleted.append(name)

    def create_lun(self, volume: str, name: str, os_type: str) -> str:
        self.luns.append((volume, name, os_type))
        return f"lun-{name}"


async def test_netapp_create_volume_default_aggregate() -> None:
    client = FakeNetApp()
    driver = NetAppOntapDriver(client)

    result = await driver.apply(
        "create_volume", Intent.from_dict({"name": "vol1", "size_gib": 100})
    )

    assert result == "uuid-vol1"
    assert client.volumes == [("vol1", 100, "aggr1")]


async def test_netapp_create_volume_explicit_aggregate() -> None:
    client = FakeNetApp()
    driver = NetAppOntapDriver(client)

    await driver.apply(
        "create_volume",
        Intent.from_dict({"name": "vol1", "size_gib": 50, "aggregate": "aggr2"}),
    )

    assert client.volumes == [("vol1", 50, "aggr2")]


async def test_netapp_delete_volume() -> None:
    client = FakeNetApp()
    driver = NetAppOntapDriver(client)

    result = await driver.apply("delete_volume", Intent.from_dict({"name": "vol1"}))

    assert result == "volume vol1 deleted"
    assert client.deleted == ["vol1"]


async def test_netapp_create_lun_default_os() -> None:
    client = FakeNetApp()
    driver = NetAppOntapDriver(client)

    result = await driver.apply("create_lun", Intent.from_dict({"volume": "vol1", "name": "lun1"}))

    assert result == "lun-lun1"
    assert client.luns == [("vol1", "lun1", "linux")]


async def test_netapp_missing_size_rejected() -> None:
    driver = NetAppOntapDriver(FakeNetApp())
    with pytest.raises(ValidationError):
        await driver.apply("create_volume", Intent.from_dict({"name": "vol1"}))


async def test_netapp_zero_size_rejected() -> None:
    driver = NetAppOntapDriver(FakeNetApp())
    with pytest.raises(ValidationError):
        await driver.apply("create_volume", Intent.from_dict({"name": "vol1", "size_gib": 0}))


async def test_netapp_unsupported_action() -> None:
    driver = NetAppOntapDriver(FakeNetApp())
    with pytest.raises(ProvisioningError, match="does not support"):
        await driver.apply("snap_clone", Intent.from_dict({"name": "vol1"}))


async def test_netapp_client_failure_wrapped() -> None:
    driver = NetAppOntapDriver(FakeNetApp(fail=True))
    with pytest.raises(ProvisioningError, match="ontap api 500"):
        await driver.apply("create_volume", Intent.from_dict({"name": "vol1", "size_gib": 10}))
