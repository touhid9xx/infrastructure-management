"""Use case: discover_wifi — scan an AP, diff against the last known set,
emit join/leave events (§9 + rule 30: every transition is an event).

Known-client state persists in CachePort (`wifi:known:<ap_id>`, TTL-bound)
so the diff survives process restarts; without a cache every scan reports
all current clients as joined (documented degradation, tests cover both).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from backend.application.ports import (
    CachePort,
    EventBusPort,
    InventoryRepositoryPort,
    WiFiDiscoveryPort,
)
from backend.domain.entities import WiFiClient
from backend.domain.exceptions import ResourceNotFoundError, ValidationError
from backend.domain.value_objects import Capability

WIFI_CLIENT_JOINED_TOPIC = "infra.wifi.client_joined"
WIFI_CLIENT_LEFT_TOPIC = "infra.wifi.client_left"


@dataclass(frozen=True)
class WifiDiscoveryResult:
    joined: tuple[WiFiClient, ...]
    left: tuple[WiFiClient, ...]
    current: tuple[WiFiClient, ...]


def _known_key(ap_id: UUID) -> str:
    return f"wifi:known:{ap_id}"


def _client_to_dict(client: WiFiClient) -> dict[str, Any]:
    return {
        "mac_address": client.mac_address,
        "ip_address": client.ip_address,
        "hostname": client.hostname,
        "connected_at": client.connected_at.isoformat(),
        "signal_strength": client.signal_strength,
        "ap_id": str(client.ap_id),
    }


def _client_from_dict(raw: Any) -> WiFiClient | None:
    if not isinstance(raw, dict):
        return None
    try:
        return WiFiClient.create(
            mac_address=str(raw["mac_address"]),
            ip_address=str(raw["ip_address"]),
            hostname=str(raw["hostname"]),
            signal_strength=int(raw["signal_strength"]),
            ap_id=UUID(str(raw["ap_id"])),
            connected_at=datetime.fromisoformat(str(raw["connected_at"])),
        )
    except (KeyError, TypeError, ValueError):
        return None


class DiscoverWiFiUseCase:
    def __init__(
        self,
        inventory: InventoryRepositoryPort,
        scanner: WiFiDiscoveryPort,
        event_bus: EventBusPort | None = None,
        cache: CachePort | None = None,
        state_ttl_seconds: int = 3600,
    ) -> None:
        self._inventory = inventory
        self._scanner = scanner
        self._event_bus = event_bus
        self._cache = cache
        self._state_ttl_seconds = state_ttl_seconds

    async def __call__(self, ap_id: UUID) -> WifiDiscoveryResult:
        node = await self._inventory.get(ap_id)
        if node is None:
            raise ResourceNotFoundError(f"managed node not found: {ap_id}")
        if not node.has_capability(Capability.WIFI):
            raise ValidationError(f"node {ap_id} is not WiFi-capable")

        current = await self._scanner.scan(node)
        previous = await self._load_known(ap_id)

        current_by_mac = {client.mac_address: client for client in current}
        previous_by_mac = {client.mac_address: client for client in previous}
        joined = tuple(
            client for mac, client in current_by_mac.items() if mac not in previous_by_mac
        )
        left = tuple(client for mac, client in previous_by_mac.items() if mac not in current_by_mac)

        for client in joined:
            await self._publish(WIFI_CLIENT_JOINED_TOPIC, client)
        for client in left:
            await self._publish(WIFI_CLIENT_LEFT_TOPIC, client)

        await self._store_known(ap_id, current)
        return WifiDiscoveryResult(joined=joined, left=left, current=tuple(current_by_mac.values()))

    async def _load_known(self, ap_id: UUID) -> tuple[WiFiClient, ...]:
        if self._cache is None:
            return ()
        raw = await self._cache.get(_known_key(ap_id))
        if raw is None:
            return ()
        try:
            parsed: Any = json.loads(raw)
        except json.JSONDecodeError:
            return ()
        if not isinstance(parsed, list):
            return ()
        clients = [_client_from_dict(item) for item in parsed]
        return tuple(client for client in clients if client is not None)

    async def _store_known(self, ap_id: UUID, current: list[WiFiClient]) -> None:
        if self._cache is None:
            return
        payload = json.dumps([_client_to_dict(client) for client in current], sort_keys=True)
        await self._cache.set(_known_key(ap_id), payload, ttl_seconds=self._state_ttl_seconds)

    async def _publish(self, topic: str, client: WiFiClient) -> None:
        if self._event_bus is None:
            return
        await self._event_bus.publish(
            topic,
            {
                "event": topic,
                "ap_id": str(client.ap_id),
                "mac_address": client.mac_address,
                "ip_address": client.ip_address,
                "hostname": client.hostname,
                "signal_strength": client.signal_strength,
                "connected_at": client.connected_at.isoformat(),
            },
        )
