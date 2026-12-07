"""Use case: stream_events (§9.8) — live domain-event stream for SSE.

Delegates to EventStreamPort; the Kafka consumer adapter owns polling,
topic subscription, and shutdown. Filtering by request_id happens here in
the application layer so every transport (SSE today, WebSocket later)
shares the same semantics.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
from typing import Any

from backend.application.ports import EventStreamPort
from backend.application.use_cases.approve_request import REQUEST_APPROVED_TOPIC
from backend.application.use_cases.discover_wifi import (
    WIFI_CLIENT_JOINED_TOPIC,
    WIFI_CLIENT_LEFT_TOPIC,
)
from backend.application.use_cases.reject_request import REQUEST_REJECTED_TOPIC
from backend.application.use_cases.submit_request import REQUEST_CREATED_TOPIC

DRIFT_DETECTED_TOPIC = "infra.drift.detected"

DEFAULT_TOPICS: tuple[str, ...] = (
    REQUEST_CREATED_TOPIC,
    REQUEST_APPROVED_TOPIC,
    REQUEST_REJECTED_TOPIC,
    DRIFT_DETECTED_TOPIC,
    WIFI_CLIENT_JOINED_TOPIC,
    WIFI_CLIENT_LEFT_TOPIC,
)


class StreamEventsUseCase:
    def __init__(self, event_stream: EventStreamPort) -> None:
        self._event_stream = event_stream

    def stream(
        self,
        topics: tuple[str, ...] = DEFAULT_TOPICS,
        request_id: str | None = None,
    ) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]:
        return self._event_stream.stream(topics, request_id=request_id)

    async def stream_for_request(
        self, request_id: str
    ) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]:
        # Explicitly close the inner stream: `async for` does not guarantee
        # the inner generator is closed when this generator is closed,
        # which would leak the Kafka consumer subscription.
        inner = self.stream(request_id=request_id)
        try:
            async for item in inner:
                yield item
        finally:
            aclose = getattr(inner, "aclose", None)
            if aclose is not None:
                await aclose()
