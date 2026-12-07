"""Wi-Fi discovery adapter (WiFiDiscoveryPort).

Modes:
  - simulation (demo/lab default): deterministic canned clients per AP —
    no privileges or binaries needed, drives the whole pipeline.
  - arp-scan (real): runs `arp-scan --localnet` via an injected runner and
    parses `IP MAC Vendor` lines into WiFiClient snapshots. Requires the
    arp-scan binary (installed in the Docker images) + CAP_NET_RAW at
    runtime; failures surface as ProvisioningError, never tracebacks.

Transport runner is injected so unit tests stub subprocess output.
"""

from __future__ import annotations

import asyncio
import subprocess
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from backend.core.logging import get_logger
from backend.domain.entities import ManagedNode, WiFiClient
from backend.domain.exceptions import ProvisioningError

logger = get_logger(__name__)


class SubprocessPort(Protocol):
    def run(self, args: list[str]) -> str: ...


class SubprocessRunner:
    def __init__(self, timeout_seconds: float = 20.0) -> None:
        self._timeout = timeout_seconds

    def run(self, args: list[str]) -> str:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=self._timeout,
            check=False,
        )
        if completed.returncode != 0:
            raise ProvisioningError(
                f"{args[0]} exited {completed.returncode}: {completed.stderr.strip()[:300]}"
            )
        return completed.stdout


def parse_arp_scan_output(
    output: str,
    ap_id: UUID,
    connected_at: datetime,
    default_signal: int = -70,
) -> list[WiFiClient]:
    """Parse `arp-scan` stdout lines (`IP MAC Vendor...`) into clients.

    Malformed lines are skipped; duplicate MACs keep the first sighting.
    arp-scan carries no signal/RSSI, so the configured default is stamped.
    """
    clients: list[WiFiClient] = []
    seen: set[str] = set()
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        ip_address, mac_address = parts[0], parts[1].upper()
        if ":" not in mac_address or mac_address in seen:
            continue
        try:
            client = WiFiClient.create(
                mac_address=mac_address,
                ip_address=ip_address,
                hostname=f"client-{mac_address.replace(':', '')[-4:].lower()}",
                signal_strength=default_signal,
                ap_id=ap_id,
                connected_at=connected_at,
            )
        except Exception:  # noqa: BLE001 - one bad line never sinks the scan
            continue
        seen.add(mac_address)
        clients.append(client)
    return clients


def default_simulation_clients(ap_id: UUID) -> list[WiFiClient]:
    now = datetime.now(UTC)
    return [
        WiFiClient.create(
            mac_address="AA:BB:CC:DD:EE:01",
            ip_address="192.168.10.42",
            hostname="phone-1",
            signal_strength=-55,
            ap_id=ap_id,
            connected_at=now,
        ),
        WiFiClient.create(
            mac_address="AA:BB:CC:DD:EE:02",
            ip_address="192.168.10.43",
            hostname="laptop-1",
            signal_strength=-62,
            ap_id=ap_id,
            connected_at=now,
        ),
        WiFiClient.create(
            mac_address="AA:BB:CC:DD:EE:03",
            ip_address="192.168.10.44",
            hostname="iot-sensor-07",
            signal_strength=-81,
            ap_id=ap_id,
            connected_at=now,
        ),
    ]


class WiFiScannerAdapter:
    def __init__(
        self,
        runner: SubprocessPort | None = None,
        simulation: bool = False,
        simulation_clients: list[WiFiClient] | None = None,
        default_signal: int = -70,
    ) -> None:
        self._runner = runner or SubprocessRunner()
        self._simulation = simulation
        self._simulation_clients = simulation_clients
        self._default_signal = default_signal

    async def scan(self, ap_node: ManagedNode) -> list[WiFiClient]:
        if self._simulation:
            if self._simulation_clients is not None:
                return [client for client in self._simulation_clients if client.ap_id == ap_node.id]
            return default_simulation_clients(ap_node.id)

        args = ["arp-scan", "--localnet"]
        try:
            output = await asyncio.to_thread(self._runner.run, args)
        except ProvisioningError:
            raise
        except Exception as exc:  # noqa: BLE001 - transport failure boundary
            raise ProvisioningError(f"arp-scan failed: {exc}") from exc
        logger.info("wifi_scan ap=%s clients=%s", ap_node.name, output.count("\n"))
        return parse_arp_scan_output(
            output,
            ap_id=ap_node.id,
            connected_at=datetime.now(UTC),
            default_signal=self._default_signal,
        )
