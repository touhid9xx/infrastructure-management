"""Cisco IOS driver: Intent -> CLI mapping against a recording fake client."""

from __future__ import annotations

import pytest

from backend.domain.exceptions import ProvisioningError, ValidationError
from backend.domain.value_objects import Intent
from backend.infrastructure.drivers.net_cisco_ios.driver import CiscoIosDriver


class FakeCiscoClient:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.fail = fail

    def execute(self, commands: list[str]) -> str:
        self.calls.append(list(commands))
        if self.fail:
            raise RuntimeError("ssh connection refused")
        return "OK:" + commands[-1]


async def test_cisco_create_vlan_builds_configure_commands() -> None:
    client = FakeCiscoClient()
    driver = CiscoIosDriver(client)

    result = await driver.apply("create_vlan", Intent.from_dict({"vlan_id": 42, "name": "prod"}))

    assert client.calls == [
        ["configure terminal", "vlan 42", "name prod", "state active", "end", "show vlan id 42"]
    ]
    assert result == "OK:show vlan id 42"


async def test_cisco_create_vlan_without_name_skips_name_line() -> None:
    client = FakeCiscoClient()
    driver = CiscoIosDriver(client)

    await driver.apply("create_vlan", Intent.from_dict({"vlan_id": 7}))

    assert client.calls == [
        ["configure terminal", "vlan 7", "state active", "end", "show vlan id 7"]
    ]


async def test_cisco_delete_vlan_commands() -> None:
    client = FakeCiscoClient()
    driver = CiscoIosDriver(client)

    await driver.apply("delete_vlan", Intent.from_dict({"vlan_id": 42}))

    assert client.calls == [["configure terminal", "no vlan 42", "end"]]


async def test_cisco_set_interface_description_commands() -> None:
    client = FakeCiscoClient()
    driver = CiscoIosDriver(client)

    await driver.apply(
        "set_interface_description",
        Intent.from_dict({"interface": "GigabitEthernet1/0/1", "description": "uplink"}),
    )

    assert client.calls == [
        [
            "configure terminal",
            "interface GigabitEthernet1/0/1",
            "description uplink",
            "end",
            "show interfaces GigabitEthernet1/0/1 description",
        ]
    ]


async def test_cisco_missing_vlan_id_raises_validation() -> None:
    driver = CiscoIosDriver(FakeCiscoClient())
    with pytest.raises(ValidationError):
        await driver.apply("create_vlan", Intent.from_dict({}))


async def test_cisco_bool_vlan_id_rejected() -> None:
    driver = CiscoIosDriver(FakeCiscoClient())
    with pytest.raises(ValidationError):
        await driver.apply("create_vlan", Intent.from_dict({"vlan_id": True}))


async def test_cisco_newline_in_name_rejected() -> None:
    client = FakeCiscoClient()
    driver = CiscoIosDriver(client)
    with pytest.raises(ValidationError):
        await driver.apply(
            "create_vlan", Intent.from_dict({"vlan_id": 42, "name": "prod\nshutdown"})
        )
    assert client.calls == []


async def test_cisco_unsupported_action_raises_provisioning() -> None:
    driver = CiscoIosDriver(FakeCiscoClient())
    with pytest.raises(ProvisioningError, match="does not support"):
        await driver.apply("explode", Intent.from_dict({}))


async def test_cisco_client_failure_wrapped_as_provisioning() -> None:
    driver = CiscoIosDriver(FakeCiscoClient(fail=True))
    with pytest.raises(ProvisioningError, match="ssh connection refused"):
        await driver.apply("create_vlan", Intent.from_dict({"vlan_id": 42}))
