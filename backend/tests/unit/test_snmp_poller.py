"""SNMP poller: stub-transport polling + publish, BER codec round-trips."""

from __future__ import annotations

import asyncio
import json
from typing import Any, cast

import pytest
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from backend.domain.entities import ManagedNode
from backend.domain.exceptions import ProvisioningError
from backend.domain.value_objects import Capability, TenantId
from backend.infrastructure.external.snmp_poller import (
    SYS_DESCR_OID,
    SYS_UPTIME_OID,
    SnmpPoller,
    UdpSnmpTransport,
    encode_get_request,
    host_from_endpoint,
    parse_first_varbind_value,
)


class FakeTransport:
    def __init__(self, values: dict[str, str], fail: bool = False) -> None:
        self.values = values
        self.fail = fail
        self.queried: list[str] = []

    def get(self, oid: str) -> str:
        self.queried.append(oid)
        if self.fail:
            raise ProvisioningError("udp timeout")
        return self.values[oid]


def _node() -> ManagedNode:
    return ManagedNode.create(
        name="sw1",
        vendor="cisco_ios",
        model="C9300",
        tenant_id=TenantId("t1"),
        mgmt_endpoint="https://sw1.example.com",
        capabilities={Capability.NETWORK},
    )


async def test_snmp_poll_node_returns_fields_and_publishes_frames() -> None:
    client: Redis = cast(Redis, FakeRedis(decode_responses=False))
    transport = FakeTransport({SYS_DESCR_OID: "Cisco IOS XE", SYS_UPTIME_OID: "12345"})
    poller = SnmpPoller(transport, client)
    pubsub: Any = client.pubsub()
    await pubsub.subscribe("infra:metrics:net")
    listen = pubsub.listen()
    try:
        fields = await poller.poll_node(_node())
        message = None
        for _ in range(5):
            candidate = await asyncio.wait_for(listen.__anext__(), timeout=2.0)
            if candidate.get("type") == "message":
                message = candidate
                break
    finally:
        await listen.aclose()
        await pubsub.aclose()
    assert fields == {"sys_descr": "Cisco IOS XE", "sys_uptime": "12345"}
    assert transport.queried == [SYS_DESCR_OID, SYS_UPTIME_OID]
    assert message is not None
    frame = json.loads(message["data"])
    assert frame["node_name"] == "sw1"
    assert frame["sys_descr"] == "Cisco IOS XE"
    assert frame["capabilities"] == ["net"]
    await client.aclose()


async def test_snmp_poll_transport_failure_wrapped() -> None:
    client: Redis = cast(Redis, FakeRedis(decode_responses=False))
    poller = SnmpPoller(FakeTransport({}, fail=True), client)
    with pytest.raises(ProvisioningError, match="udp timeout"):
        await poller.poll_node(_node())
    await client.aclose()


def _tlv(tag: int, value: bytes) -> bytes:
    return bytes([tag, len(value)]) + value


def _oid_bytes(oid: str) -> bytes:
    parts = [int(p) for p in oid.split(".")]
    return bytes([40 * parts[0] + parts[1], *parts[2:]])


def _response_packet(value_tlv: bytes) -> bytes:
    varbind = _tlv(0x30, _tlv(0x06, _oid_bytes(SYS_UPTIME_OID)) + value_tlv)
    pdu_body = _tlv(0x02, b"\x64") + _tlv(0x02, b"\x00") + _tlv(0x02, b"\x00") + _tlv(0x30, varbind)
    pdu = bytes([0xA2, len(pdu_body)]) + pdu_body
    message = _tlv(0x02, b"\x01") + _tlv(0x04, b"public") + pdu
    return _tlv(0x30, message)


def test_snmp_encode_get_request_structure() -> None:
    packet = encode_get_request("public", 7, SYS_DESCR_OID)
    assert packet[0] == 0x30  # SEQUENCE
    assert b"public" in packet
    assert packet[2] == 0x02  # version INTEGER follows length byte(s)
    assert _oid_bytes(SYS_DESCR_OID) in packet


def test_snmp_parse_octet_string_value() -> None:
    packet = _response_packet(_tlv(0x04, b"RouterOS"))
    assert parse_first_varbind_value(packet) == "RouterOS"


def test_snmp_parse_timeticks_value() -> None:
    packet = _response_packet(_tlv(0x43, (43621499).to_bytes(4, "big")))
    assert parse_first_varbind_value(packet) == "43621499"


def test_snmp_parse_malformed_raises() -> None:
    with pytest.raises(ProvisioningError, match="malformed"):
        parse_first_varbind_value(b"\x30\x03\x02\x01")


def test_host_from_endpoint() -> None:
    assert host_from_endpoint("https://sw1.example.com:8443/api") == "sw1.example.com"
    assert host_from_endpoint("qemu+ssh://hv1.example.com/system") == "hv1.example.com"


async def test_snmp_enumerator_returns_raw_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.infrastructure.external.snmp_poller as snmp_module

    fake = FakeTransport({SYS_DESCR_OID: "Cisco IOS XE", SYS_UPTIME_OID: "12345"})
    monkeypatch.setattr(snmp_module, "UdpSnmpTransport", lambda host, community="public": fake)

    result = await snmp_module.SnmpNodeEnumerator().enumerate(_node())

    assert result == {"sys_descr": "Cisco IOS XE", "sys_uptime": "12345"}


def test_udp_transport_construction() -> None:
    transport = UdpSnmpTransport("sw1.example.com", community="public", timeout=0.1)
    assert transport is not None
