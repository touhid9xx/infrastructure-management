"""SNMP poller: node enumeration (for reconcile) + metric frames (for SSE).

Transport is a minimal SNMPv2c GET over UDP implemented with the stdlib
socket (single-OID GETs, BER decode of the first varbind). The simulation
lab (DOCKER-D, snmpsim) exercises it for real; unit tests stub the
transport port and craft response bytes for the codec.

Published metric frames are JSON published to the same Redis channels the
SSE metrics route subscribes to (`infra:metrics:<capability>` + `:all`).
"""

from __future__ import annotations

import asyncio
import json
import socket
from collections.abc import Awaitable
from datetime import UTC, datetime
from typing import Any, Protocol
from urllib.parse import urlparse

from backend.core.logging import get_logger
from backend.domain.entities import ManagedNode
from backend.domain.exceptions import ProvisioningError
from backend.infrastructure.external.redis_metrics import metrics_channel

logger = get_logger(__name__)

SYS_DESCR_OID = "1.3.6.1.2.1.1.1.0"
SYS_UPTIME_OID = "1.3.6.1.2.1.1.3.0"


class SnmpTransportPort(Protocol):
    def get(self, oid: str) -> str: ...


class _PublisherPort(Protocol):
    # Non-async def returning Awaitable: matches redis-py's publish() stub
    # (`Awaitable[Any] | Any`), which an `async def` protocol rejects.
    def publish(self, channel: str, message: str) -> Awaitable[Any]: ...


# --- Minimal BER helpers (single-byte lengths suffice for our packets) ---


def _encode_length(length: int) -> bytes:
    if length < 0x80:
        return bytes([length])
    raw = length.to_bytes((length.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(raw)]) + raw


def _tlv(tag: int, value: bytes) -> bytes:
    return bytes([tag]) + _encode_length(len(value)) + value


def _encode_oid(oid: str) -> bytes:
    parts = [int(part) for part in oid.split(".")]
    if len(parts) < 2:
        raise ProvisioningError(f"invalid oid: {oid!r}")
    body = bytes([40 * parts[0] + parts[1]])
    for number in parts[2:]:
        if number == 0:
            body += b"\x00"
            continue
        encoded = []
        while number > 0:
            encoded.append(number & 0x7F)
            number >>= 7
        encoded.reverse()
        for index, byte in enumerate(encoded):
            body += bytes([byte | (0x80 if index < len(encoded) - 1 else 0)])
    return body


def encode_get_request(community: str, request_id: int, oid: str) -> bytes:
    varbind = _tlv(0x30, _tlv(0x06, _encode_oid(oid)) + b"\x05\x00")
    request = (
        _tlv(0x02, bytes([request_id & 0x7F]))
        + _tlv(0x02, b"\x00")
        + _tlv(0x02, b"\x00")
        + _tlv(0x30, varbind)
    )
    pdu = _tlv(0xA0, request)
    message = _tlv(0x02, b"\x01") + _tlv(0x04, community.encode("utf-8")) + pdu
    return _tlv(0x30, message)


def _read_length(data: bytes, offset: int) -> tuple[int, int]:
    first = data[offset]
    if first < 0x80:
        return first, offset + 1
    count = first & 0x7F
    return int.from_bytes(data[offset + 1 : offset + 1 + count], "big"), offset + 1 + count


def _read_tlv(data: bytes, offset: int) -> tuple[int, bytes, int]:
    tag = data[offset]
    length, cursor = _read_length(data, offset + 1)
    return tag, data[cursor : cursor + length], cursor + length


def parse_first_varbind_value(packet: bytes) -> str:
    """Walk SEQUENCE -> GET-RESPONSE PDU -> varbind list -> first varbind value."""
    try:
        _, body, _ = _read_tlv(packet, 0)
        # version INTEGER + community OCTET STRING precede the PDU.
        _, _, cursor = _read_tlv(body, 0)
        _, _, cursor = _read_tlv(body, cursor)
        _, pdu, _ = _read_tlv(body, cursor)
        # request-id, error-status, error-index precede the varbind list.
        _, _, cursor = _read_tlv(pdu, 0)
        _, _, cursor = _read_tlv(pdu, cursor)
        _, _, cursor = _read_tlv(pdu, cursor)
        _, varbind_list, _ = _read_tlv(pdu, cursor)
        _, varbind, _ = _read_tlv(varbind_list, 0)
        _, _, cursor = _read_tlv(varbind, 0)  # OID
        tag, raw, _ = _read_tlv(varbind, cursor)
    except (IndexError, AssertionError) as exc:
        raise ProvisioningError("malformed snmp response") from exc
    if tag == 0x04:  # OCTET STRING
        return raw.decode("utf-8", errors="replace")
    return str(int.from_bytes(raw, "big", signed=True)) if raw else "0"


class UdpSnmpTransport:
    """SNMPv2c GET over UDP for one host. Community from settings/env in lab."""

    def __init__(
        self, host: str, port: int = 161, community: str = "public", timeout: float = 1.0
    ) -> None:
        self._host = host
        self._port = port
        self._community = community
        self._timeout = timeout
        self._request_id = 1000

    def get(self, oid: str) -> str:
        self._request_id += 1
        packet = encode_get_request(self._community, self._request_id, oid)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(self._timeout)
                sock.sendto(packet, (self._host, self._port))
                response, _addr = sock.recvfrom(65535)
        except OSError as exc:
            raise ProvisioningError(f"snmp get {oid} to {self._host} failed: {exc}") from exc
        return parse_first_varbind_value(response)


def host_from_endpoint(mgmt_endpoint: str) -> str:
    parsed = urlparse(mgmt_endpoint)
    if parsed.hostname:
        return parsed.hostname
    return mgmt_endpoint.split("/")[0].split(":")[0] or "localhost"


class SnmpPoller:
    def __init__(self, transport: SnmpTransportPort, publisher: _PublisherPort) -> None:
        self._transport = transport
        self._publisher = publisher

    def _poll_fields(self, node: ManagedNode) -> dict[str, str]:
        return {
            "sys_descr": self._transport.get(SYS_DESCR_OID),
            "sys_uptime": self._transport.get(SYS_UPTIME_OID),
        }

    async def poll_node(self, node: ManagedNode) -> dict[str, str]:
        try:
            fields = await asyncio.to_thread(self._poll_fields, node)
        except ProvisioningError:
            raise
        except Exception as exc:  # noqa: BLE001 - transport failure boundary
            raise ProvisioningError(f"snmp poll failed for node {node.name}: {exc}") from exc
        frame = {
            "node_id": str(node.id),
            "node_name": node.name,
            "capabilities": sorted(capability.value for capability in node.capabilities),
            "sys_descr": fields["sys_descr"],
            "sys_uptime": fields["sys_uptime"],
            "polled_at": datetime.now(UTC).isoformat(),
        }
        payload = json.dumps(frame, sort_keys=True)
        await self._publisher.publish(metrics_channel(None), payload)
        for capability in node.capabilities:
            await self._publisher.publish(metrics_channel(capability), payload)
        logger.info("snmp_polled node=%s", node.name)
        return fields


class SnmpNodeEnumerator:
    """NodeEnumeratorPort via a per-node UDP transport (host from endpoint)."""

    def __init__(self, community: str = "public") -> None:
        self._community = community

    async def enumerate(self, node: ManagedNode) -> dict[str, object]:
        transport = UdpSnmpTransport(
            host_from_endpoint(node.mgmt_endpoint), community=self._community
        )
        poller = SnmpPoller(transport, publisher=_NoopPublisher())
        fields = await poller.poll_node(node)
        # Raw SNMP fields for now. Mapping vendor sysDescr -> inventory
        # `model` etc. lands with the lab devices (DOCKER-D); returning
        # unmapped fields keeps reconcile from manufacturing false drift.
        return {"sys_descr": fields["sys_descr"], "sys_uptime": fields["sys_uptime"]}


class _NoopPublisher:
    """Redis-shaped no-op used when enumeration only needs the poll values."""

    async def publish(self, channel: str, message: str) -> int:
        return 0


__all__ = [
    "SYS_DESCR_OID",
    "SYS_UPTIME_OID",
    "SnmpNodeEnumerator",
    "SnmpPoller",
    "SnmpTransportPort",
    "UdpSnmpTransport",
    "encode_get_request",
    "host_from_endpoint",
    "parse_first_varbind_value",
]
