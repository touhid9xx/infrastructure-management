"""Wi-Fi routes (B9): current clients + live join/left SSE stream.

GET /clients runs discovery on read (scan -> diff -> events -> fresh list),
so the periodic beat task and on-demand reads share one code path.
GET /stream re-emits infra.wifi.client_* Kafka events as SSE frames.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from starlette.responses import StreamingResponse

from backend.application.ports import (
    CachePort,
    EventBusPort,
    EventStreamPort,
    InventoryRepositoryPort,
    WiFiDiscoveryPort,
)
from backend.application.use_cases.discover_wifi import (
    WIFI_CLIENT_JOINED_TOPIC,
    WIFI_CLIENT_LEFT_TOPIC,
    DiscoverWiFiUseCase,
)
from backend.application.use_cases.query_inventory import QueryInventoryUseCase
from backend.application.use_cases.stream_events import StreamEventsUseCase
from backend.domain.value_objects import Capability
from backend.interfaces.api.v1.routes_stream import _sse_response, sse_from_events
from backend.interfaces.deps import (
    get_cache,
    get_event_bus,
    get_event_stream,
    get_inventory_repo,
    get_wifi_scanner,
)
from backend.interfaces.schemas.wifi import WiFiClientResponse

router = APIRouter(prefix="/api/v1/wifi", tags=["wifi"])


@router.get("/clients", response_model=list[WiFiClientResponse])
async def list_wifi_clients(
    ap_id: UUID | None = Query(default=None),
    inventory_repo: InventoryRepositoryPort = Depends(get_inventory_repo),
    scanner: WiFiDiscoveryPort = Depends(get_wifi_scanner),
    event_bus: EventBusPort | None = Depends(get_event_bus),
    cache: CachePort = Depends(get_cache),
) -> list[WiFiClientResponse]:
    use_case = DiscoverWiFiUseCase(inventory_repo, scanner, event_bus, cache)
    if ap_id is not None:
        node = await QueryInventoryUseCase(inventory_repo).get_node(ap_id)
        result = await use_case(node.id)
        return [WiFiClientResponse.from_domain(client) for client in result.current]

    nodes = await inventory_repo.list(capability=Capability.WIFI)
    clients: list[WiFiClientResponse] = []
    for node in nodes:
        result = await use_case(node.id)
        clients.extend(WiFiClientResponse.from_domain(client) for client in result.current)
    return clients


@router.get("/stream")
async def stream_wifi_events(
    event_stream: EventStreamPort = Depends(get_event_stream),
) -> StreamingResponse:
    use_case = StreamEventsUseCase(event_stream)
    items = use_case.stream(topics=(WIFI_CLIENT_JOINED_TOPIC, WIFI_CLIENT_LEFT_TOPIC))
    return _sse_response(sse_from_events(items))
