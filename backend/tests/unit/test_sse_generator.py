"""SSE frame formatting + generator cleanup (routes_stream helpers)."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
from typing import Any

from backend.interfaces.api.v1.routes_stream import (
    format_sse,
    format_sse_data,
    sse_from_events,
    sse_from_metrics,
)


def test_format_sse_produces_event_and_data_lines() -> None:
    frame = format_sse("infra.request.created", {"b": 2, "a": 1})
    assert frame == 'event: infra.request.created\ndata: {"a": 1, "b": 2}\n\n'


def test_format_sse_data_passes_raw_payload() -> None:
    frame = format_sse_data("metrics", '{"capability":"net"}')
    assert frame == 'event: metrics\ndata: {"capability":"net"}\n\n'


async def _fake_events(
    items: list[tuple[str, Mapping[str, Any]]], closed: list[bool]
) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]:
    try:
        for item in items:
            yield item
    finally:
        closed.append(True)


async def _fake_frames(items: list[str], closed: list[bool]) -> AsyncGenerator[str, None]:
    try:
        for item in items:
            yield item
    finally:
        closed.append(True)


async def test_sse_from_events_yields_frames_and_closes_source() -> None:
    closed: list[bool] = []
    source = _fake_events(
        [
            ("infra.request.created", {"request_id": "r-1"}),
            ("infra.request.approved", {"request_id": "r-1"}),
        ],
        closed,
    )
    stream = sse_from_events(source)

    first = await stream.__anext__()
    second = await stream.__anext__()
    assert first.startswith("event: infra.request.created\ndata: ")
    assert "r-1" in second
    await stream.aclose()
    assert closed == [True]


async def test_sse_from_events_closes_source_on_early_exit() -> None:
    closed: list[bool] = []
    source = _fake_events(
        [("infra.request.created", {"n": 1}), ("infra.request.created", {"n": 2})], closed
    )
    stream = sse_from_events(source)

    await stream.__anext__()
    await stream.aclose()
    assert closed == [True]


async def test_sse_from_metrics_yields_frames_and_closes_source() -> None:
    closed: list[bool] = []
    source = _fake_frames(['{"value": 1}', '{"value": 2}'], closed)
    stream = sse_from_metrics(source)

    frame = await stream.__anext__()
    assert frame == 'event: metrics\ndata: {"value": 1}\n\n'
    await stream.aclose()
    assert closed == [True]
