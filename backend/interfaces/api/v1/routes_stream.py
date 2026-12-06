"""SSE streaming routes (§9.7/9.8):

  GET /api/v1/stream/metrics?capability=<cap>   Redis Pub/Sub metric frames
  GET /api/v1/stream/events?request_id=<id>     Kafka domain events (filtered)
       (?task_id=<id> accepted as alias — §9.8/§10 spellings)

Wire format: `event: <event-name>\\ndata: <json>\\n\\n`, media type
text/event-stream. Closing the client connection cancels the generator,
which closes the underlying consumer/pubsub (finally blocks in adapters).
"""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Mapping
from typing import Any

from fastapi import APIRouter, Depends, Query
from starlette.responses import StreamingResponse

from backend.application.ports import EventStreamPort, MetricsStreamPort
from backend.application.use_cases.stream_events import StreamEventsUseCase
from backend.domain.value_objects import Capability
from backend.interfaces.deps import get_event_stream, get_metrics_stream

router = APIRouter(prefix="/api/v1", tags=["stream"])


def format_sse(event_name: str, data: Mapping[str, Any]) -> str:
    payload = json.dumps(dict(data), sort_keys=True, default=str)
    return f"event: {event_name}\ndata: {payload}\n\n"


def format_sse_data(event_name: str, raw_data: str) -> str:
    return f"event: {event_name}\ndata: {raw_data}\n\n"


async def sse_from_events(
    items: AsyncGenerator[tuple[str, Mapping[str, Any]], None],
) -> AsyncGenerator[str, None]:
    """Format (topic, event) pairs as SSE frames; always close the source."""
    try:
        async for topic, event in items:
            yield format_sse(topic, event)
    finally:
        await items.aclose()


async def sse_from_metrics(
    frames: AsyncGenerator[str, None],
) -> AsyncGenerator[str, None]:
    """Format raw metric JSON frames as SSE; always close the source."""
    try:
        async for frame in frames:
            yield format_sse_data("metrics", frame)
    finally:
        await frames.aclose()


def _sse_response(body: AsyncGenerator[str, None]) -> StreamingResponse:
    return StreamingResponse(
        body,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/stream/metrics")
async def stream_metrics(
    capability: Capability | None = Query(default=None),
    metrics_stream: MetricsStreamPort = Depends(get_metrics_stream),
) -> StreamingResponse:
    frames = metrics_stream.stream_metrics(capability)
    return _sse_response(sse_from_metrics(frames))


@router.get("/stream/events")
async def stream_events(
    request_id: str | None = Query(default=None),
    task_id: str | None = Query(default=None),
    event_stream: EventStreamPort = Depends(get_event_stream),
) -> StreamingResponse:
    use_case = StreamEventsUseCase(event_stream)
    effective_id = request_id or task_id
    items = (
        use_case.stream_for_request(effective_id) if effective_id is not None else use_case.stream()
    )
    return _sse_response(sse_from_events(items))
