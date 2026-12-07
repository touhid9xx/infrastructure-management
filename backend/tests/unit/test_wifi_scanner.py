"""Wi-Fi scanner adapter: arp-scan parsing (stubbed subprocess) + simulation mode."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest

from backend.domain.entities import ManagedNode, WiFiClient
from backend.domain.exceptions import ProvisioningError
from backend.domain.value_objects import Capability, TenantId
from backend.infrastructure.drivers.wifi_scanner.adapter import (
    WiFiScannerAdapter,
    parse_arp_scan_output,
)

AP_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


class FakeRunner:
    def __init__(self, output: str = "", fail: bool = False) -> None:
        self.output = output
        self.fail = fail
        self.calls: list[list[str]] = []

    def run(self, args: list[str]) -> str:
        self.calls.append(list(args))
        if self.fail:
            raise FileNotFoundError("arp-scan: command not found")
        return self.output


def _ap() -> ManagedNode:
    return ManagedNode(
        id=AP_ID,
        name="ap-01",
        vendor="cisco_ios",
        model="Catalyst 9800",
        tenant_id=TenantId("t1"),
        mgmt_endpoint="https://ap-01.example.com",
        status=ManagedNode.create(
            name="tmp",
            vendor="v",
            model="m",
            tenant_id=TenantId("t1"),
            mgmt_endpoint="https://x.example.com",
            capabilities=set(),
        ).status,
        capabilities=frozenset({Capability.WIFI}),
    )


SAMPLE_OUTPUT = """Interface: eth0, Type: Ethernet, Addr: 00:11:22:33:44:55, PcapId: 1
Starting arp-scan 1.10.0 with 256 hosts (https://github.com/royhills/arp-scan)
192.168.10.42 aa:bb:cc:dd:ee:01 Apple, Inc.
192.168.10.43 aa:bb:cc:dd:ee:02 Dell Inc.
192.168.10.42 aa:bb:cc:dd:ee:01 Apple, Inc.
garbage line without structure
10 ending packets received from 3 hosts
"""


def test_parse_arp_scan_output_extracts_clients() -> None:
    clients = parse_arp_scan_output(SAMPLE_OUTPUT, ap_id=AP_ID, connected_at=NOW)

    assert [client.mac_address for client in clients] == [
        "AA:BB:CC:DD:EE:01",
        "AA:BB:CC:DD:EE:02",
    ]
    assert clients[0].ip_address == "192.168.10.42"
    assert clients[0].hostname == "client-ee01"
    assert clients[0].signal_strength == -70
    assert clients[0].ap_id == AP_ID
    assert clients[0].connected_at == NOW


async def test_adapter_scan_uses_arp_scan_subprocess() -> None:
    runner = FakeRunner(SAMPLE_OUTPUT)
    adapter = WiFiScannerAdapter(runner=runner)

    clients = await adapter.scan(_ap())

    assert runner.calls == [["arp-scan", "--localnet"]]
    assert len(clients) == 2


async def test_adapter_scan_missing_binary_wrapped() -> None:
    adapter = WiFiScannerAdapter(runner=FakeRunner(fail=True))
    with pytest.raises(ProvisioningError, match="arp-scan failed"):
        await adapter.scan(_ap())


async def test_adapter_simulation_returns_default_clients_for_ap() -> None:
    adapter = WiFiScannerAdapter(simulation=True)

    clients = await adapter.scan(_ap())

    assert {client.hostname for client in clients} == {"phone-1", "laptop-1", "iot-sensor-07"}
    assert all(client.ap_id == AP_ID for client in clients)


async def test_adapter_simulation_filters_custom_clients_by_ap() -> None:
    mine = WiFiClient.create(
        mac_address="aa:bb:cc:dd:ee:09",
        ip_address="192.168.10.50",
        hostname="mine",
        signal_strength=-60,
        ap_id=AP_ID,
    )
    other = WiFiClient.create(
        mac_address="aa:bb:cc:dd:ee:10",
        ip_address="192.168.10.51",
        hostname="other-ap-device",
        signal_strength=-60,
        ap_id=UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
    )
    adapter = WiFiScannerAdapter(simulation=True, simulation_clients=[mine, other])

    clients = await adapter.scan(_ap())

    assert [client.hostname for client in clients] == ["mine"]
