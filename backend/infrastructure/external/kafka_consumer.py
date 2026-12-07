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
        self._bootstrap_servers = bootstrap_servers
        self._group_id = group_id
        # Injected consumers (tests) are shared; real-mode streams each get
        # a FRESH consumer — closing one client's stream must never poison
        # the next ("Consumer closed" on subscribe otherwise).
        self._owns_consumer = consumer is None
        if consumer is not None:
            self._consumer: _ConsumerPort = consumer
        else:
            self._consumer = self._new_consumer()

    def _new_consumer(self) -> _ConsumerPort:
        return cast(
            _ConsumerPort,
            Consumer(
                {
                    "bootstrap.servers": self._bootstrap_servers,
                    "group.id": self._group_id,
                    "auto.offset.reset": "latest",
                    "enable.auto.commit": True,
                }
            ),
        )

    def subscribe(self, topics: Sequence[str]) -> None:
        self._consumer.subscribe(list(topics))

    async def _poll_from(
        self, consumer: _ConsumerPort, timeout: float = 0.5
    ) -> tuple[str, dict[str, Any]] | None:
        loop = asyncio.get_running_loop()
        message = await loop.run_in_executor(None, consumer.poll, timeout)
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

    async def poll_once(self, timeout: float = 0.5) -> tuple[str, dict[str, Any]] | None:
        return await self._poll_from(self._consumer, timeout)

    async def stream(
        self,
        topics: tuple[str, ...],
        request_id: str | None = None,
    ) -> AsyncGenerator[tuple[str, Mapping[str, Any]], None]:
        # Real mode: fresh consumer per stream, closed when this stream ends.
        # Injected mode (tests): shared fake, closed via aclose() as before.
        consumer = self._new_consumer() if self._owns_consumer else self._consumer
        consumer.subscribe(list(topics))
        try:
            while True:
                item = await self._poll_from(consumer)
                if item is None:
                    await asyncio.sleep(0.01)
                    continue
                topic, event = item
                if request_id is not None and event.get("request_id") != request_id:
                    continue
                yield topic, event
        finally:
            if self._owns_consumer:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, consumer.close)
            else:
                await self.aclose()

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._consumer.close)
