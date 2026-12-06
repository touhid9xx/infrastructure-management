"""Kafka domain-event consumer (EventStreamPort) built on confluent-kafka.

Live-tail semantics for SSE: group offsets auto-commit, offset reset to
latest — the durable audit trail is the Kafka log itself plus the
repositories; this stream exists to push events to the UI in real time.
Constructed ONLY in composition/container.py (SPE); tests inject a fake
consumer via the `consumer=` constructor argument.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Mapping, Sequence
from typing import Any, Protocol, cast

from confluent_kafka import Consumer

from backend.core.logging import get_logger
from backend.infrastructure.external.kafka_producer import deserialize_event

logger = get_logger(__name__)


class _MessagePort(Protocol):
    def topic(self) -> str: ...

    def value(self) -> bytes | None: ...

    def error(self) -> Any: ...


class _ConsumerPort(Protocol):
    def subscribe(self, topics: list[str]) -> None: ...

    def poll(self, timeout: float) -> _MessagePort | None: ...

    def close(self) -> None: ...


class DomainEventConsumer:
    def __init__(
        self,
        bootstrap_servers: str,
        group_id: str = "infra-api-stream",
        consumer: _ConsumerPort | None = None,
    ) -> None:
        self._closed = False
        if consumer is not None:
            self._consumer: _ConsumerPort = consumer
        else:
            self._consumer = cast(
                _ConsumerPort,
                Consumer(
                    {
                        "bootstrap.servers": bootstrap_servers,
                        "group.id": group_id,
                        "auto.offset.reset": "latest",
                        "enable.auto.commit": True,
                    }
                ),
            )

    def subscribe(self, topics: Sequence[str]) -> None:
        self._consumer.subscribe(list(topics))

    async def poll_once(self, timeout: float = 0.5) -> tuple[str, dict[str, Any]] | None:
        loop = asyncio.get_running_loop()
        message = await loop.run_in_executor(None, self._consumer.poll, timeout)
        if message is None or message.error():
            return None
        raw = message.value()
        if raw is None:
            return None
        try:
            return message.topic(), deserialize_event(raw)
        except ValueError:
            logger.warning("kafka_malformed_event topic=%s", message.topic())
            return None

    async def stream(
        self,
        topics: tuple[str, ...],
        request_id: str | None = None,
    ) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]:
        self.subscribe(topics)
        try:
            while True:
                item = await self.poll_once()
                if item is None:
                    await asyncio.sleep(0.01)
                    continue
                topic, event = item
                if request_id is not None and event.get("request_id") != request_id:
                    continue
                yield topic, event
        finally:
            await self.aclose()

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._consumer.close)
