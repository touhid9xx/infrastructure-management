"""discover_wifi use case + WiFiClient entity: joined/left diffing via fake
ports, event emission, cache state, capability gate, entity validation."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from backend.application.use_cases.discover_wifi import (
    WIFI_CLIENT_JOINED_TOPIC,
    WIFI_CLIENT_LEFT_TOPIC,
    DiscoverWiFiUseCase,
)
from backend.domain.entities import ManagedNode, WiFiClient
from backend.domain.exceptions import ResourceNotFoundError, ValidationError
from backend.domain.value_objects import Capability, TenantId
from backend.tests.conftest import (
    FakeCache,
    FakeEventBus,
    FakeInventoryRepository,
    FakeWiFiDiscovery,
)

AP_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def _ap(capabilities: set[Capability] | None = None) -> ManagedNode:
    return ManagedNode.create(
        name="ap-01",
        vendor="cisco_ios",
        model="Catalyst 9800",
        tenant_id=TenantId("t1"),
        mgmt_endpoint="https://ap-01.example.com",
        capabilities=capabilities or {Capability.WIFI, Capability.NETWORK},
    )


def _client(mac: str, hostname: str, signal: int = -55) -> WiFiClient:
    return WiFiClient.create(
        mac_address=mac,
        ip_address="192.168.10.42",
        hostname=hostname,
        signal_strength=signal,
        ap_id=AP_ID,
        connected_at=datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
    )


async def _seed(repo: FakeInventoryRepository, node: ManagedNode) -> ManagedNode:
    # ManagedNode.create mints its own id; rebuild with the fixed AP_ID.
    seeded = ManagedNode(
        id=AP_ID,
        name=node.name,
        vendor=node.vendor,
        model=node.model,
        tenant_id=node.tenant_id,
        mgmt_endpoint=node.mgmt_endpoint,
        status=node.status,
        capabilities=node.capabilities,
        labels=node.labels,
        created_at=node.created_at,
    )
    await repo.save(seeded)
    return seeded


async def test_first_scan_emits_joined_for_all_current_clients(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
    fake_event_bus: FakeEventBus,
    fake_cache: FakeCache,
) -> None:
    await _seed(fake_inventory_repo, _ap())
    fake_wifi_scanner.clients = [
        _client("aa:bb:cc:dd:ee:01", "phone-1"),
        _client("aa:bb:cc:dd:ee:02", "laptop-1"),
    ]
    use_case = DiscoverWiFiUseCase(
        fake_inventory_repo, fake_wifi_scanner, fake_event_bus, fake_cache
    )

    result = await use_case(AP_ID)

    assert len(result.current) == 2
    assert len(result.joined) == 2
    assert result.left == ()
    topics = [topic for topic, _event in fake_event_bus.published]
    assert topics == [WIFI_CLIENT_JOINED_TOPIC, WIFI_CLIENT_JOINED_TOPIC]
    assert fake_wifi_scanner.scan_calls == [AP_ID]


async def test_second_scan_without_changes_emits_nothing(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
    fake_event_bus: FakeEventBus,
    fake_cache: FakeCache,
) -> None:
    await _seed(fake_inventory_repo, _ap())
    fake_wifi_scanner.clients = [_client("aa:bb:cc:dd:ee:01", "phone-1")]
    use_case = DiscoverWiFiUseCase(
        fake_inventory_repo, fake_wifi_scanner, fake_event_bus, fake_cache
    )

    await use_case(AP_ID)
    fake_event_bus.published.clear()
    result = await use_case(AP_ID)

    assert result.joined == ()
    assert result.left == ()
    assert fake_event_bus.published == []


async def test_client_left_emits_left_event(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
    fake_event_bus: FakeEventBus,
    fake_cache: FakeCache,
) -> None:
    await _seed(fake_inventory_repo, _ap())
    phone = _client("aa:bb:cc:dd:ee:01", "phone-1")
    laptop = _client("aa:bb:cc:dd:ee:02", "laptop-1")
    fake_wifi_scanner.clients = [phone, laptop]
    use_case = DiscoverWiFiUseCase(
        fake_inventory_repo, fake_wifi_scanner, fake_event_bus, fake_cache
    )
    await use_case(AP_ID)
    fake_event_bus.published.clear()

    fake_wifi_scanner.clients = [phone]
    result = await use_case(AP_ID)

    assert [client.hostname for client in result.left] == ["laptop-1"]
    topic, event = fake_event_bus.published[0]
    assert topic == WIFI_CLIENT_LEFT_TOPIC == "infra.wifi.client_left"
    assert event["mac_address"] == "AA:BB:CC:DD:EE:02"
    assert event["ap_id"] == str(AP_ID)


async def test_new_client_join_emits_only_joined(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
    fake_event_bus: FakeEventBus,
    fake_cache: FakeCache,
) -> None:
    await _seed(fake_inventory_repo, _ap())
    fake_wifi_scanner.clients = [_client("aa:bb:cc:dd:ee:01", "phone-1")]
    use_case = DiscoverWiFiUseCase(
        fake_inventory_repo, fake_wifi_scanner, fake_event_bus, fake_cache
    )
    await use_case(AP_ID)
    fake_event_bus.published.clear()

    fake_wifi_scanner.clients = [
        _client("aa:bb:cc:dd:ee:01", "phone-1"),
        _client("aa:bb:cc:dd:ee:03", "iot-sensor"),
    ]
    result = await use_case(AP_ID)

    assert [client.hostname for client in result.joined] == ["iot-sensor"]
    assert len(fake_event_bus.published) == 1


async def test_missing_node_raises_not_found(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
) -> None:
    use_case = DiscoverWiFiUseCase(
        fake_inventory_repo, fake_wifi_scanner, FakeEventBus(), FakeCache()
    )
    with pytest.raises(ResourceNotFoundError):
        await use_case(uuid4())
    assert fake_wifi_scanner.scan_calls == []


async def test_non_wifi_node_rejected_without_scanning(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
) -> None:
    await _seed(fake_inventory_repo, _ap({Capability.NETWORK}))
    use_case = DiscoverWiFiUseCase(
        fake_inventory_repo, fake_wifi_scanner, FakeEventBus(), FakeCache()
    )

    with pytest.raises(ValidationError, match="not WiFi-capable"):
        await use_case(AP_ID)
    assert fake_wifi_scanner.scan_calls == []


async def test_without_cache_every_scan_reports_joins(
    fake_inventory_repo: FakeInventoryRepository,
    fake_wifi_scanner: FakeWiFiDiscovery,
    fake_event_bus: FakeEventBus,
) -> None:
    await _seed(fake_inventory_repo, _ap())
    fake_wifi_scanner.clients = [_client("aa:bb:cc:dd:ee:01", "phone-1")]
    use_case = DiscoverWiFiUseCase(fake_inventory_repo, fake_wifi_scanner, fake_event_bus)

    first = await use_case(AP_ID)
    second = await use_case(AP_ID)

    assert len(first.joined) == 1
    assert len(second.joined) == 1  # no remembered state without a cache


def test_wifi_client_mac_normalised_to_uppercase() -> None:
    client = _client("aa:bb:cc:dd:ee:ff", "phone-1")
    assert client.mac_address == "AA:BB:CC:DD:EE:FF"


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"mac_address": "not-a-mac"}, "mac_address"),
        ({"ip_address": "999.1.1.1"}, "ip_address"),
        ({"hostname": " "}, "hostname"),
        ({"signal_strength": -101}, "signal_strength"),
        ({"signal_strength": 5}, "signal_strength"),
        ({"signal_strength": True}, "signal_strength"),
    ],
)
def test_wifi_client_validation(kwargs: dict[str, object], match: str) -> None:
    base: dict[str, object] = {
        "mac_address": "aa:bb:cc:dd:ee:01",
        "ip_address": "192.168.10.42",
        "hostname": "phone-1",
        "signal_strength": -55,
        "ap_id": AP_ID,
    }
    base.update(kwargs)
    with pytest.raises(ValidationError, match=match):
        WiFiClient.create(**base)  # type: ignore[arg-type]
