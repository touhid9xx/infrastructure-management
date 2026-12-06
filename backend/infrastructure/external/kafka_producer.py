"""Kafka event-bus adapter (EventBusPort) built on confluent-kafka.

Serialization is canonical JSON (sorted keys) so producer tests can assert
exact round-trips. Delivery is at-least-once with librdkafka retries
(backoff configured); terminal delivery failures go to `<topic>.dlq`
(best-effort, from the delivery callback — callbacks never raise).

This class is constructed ONLY in composition/container.py (SPE).
Tests inject a fake producer via the `producer=` constructor argument.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Mapping
from typing import Any, Protocol, cast

from confluent_kafka import Producer

from backend.core.logging import get_logger
from backend.core.metrics import record_kafka_event

logger = get_logger(__name__)


class _ProducerPort(Protocol):
    def produce(
        self,
        topic: str,
        value: bytes | None = None,
        headers: list[tuple[str, bytes]] | None = None,
        on_delivery: Callable[[Any, Any], None] | None = None,
    ) -> Any: ...

    def poll(self, timeout: float) -> int: ...

    def flush(self, timeout: float) -> int: ...


def serialize_event(event: Mapping[str, Any]) -> bytes:
    """Canonical JSON encoding: sorted keys, compact separators, UTF-8."""
    return json.dumps(dict(event), sort_keys=True, separators=(",", ":"), default=str).encode(
        "utf-8"
    )


def deserialize_event(raw: bytes | str) -> dict[str, Any]:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    parsed: Any = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("event payload must be a JSON object")
    return parsed


class KafkaEventBus:
    def __init__(
        self,
        bootstrap_servers: str,
        producer: _ProducerPort | None = None,
        message_timeout_ms: int = 30_000,
    ) -> None:
        if producer is not None:
            self._producer: _ProducerPort = producer
        else:
            self._producer = cast(
                _ProducerPort,
                Producer(
                    {
                        "bootstrap.servers": bootstrap_servers,
                        "enable.idempotence": True,
                        "acks": "all",
                        "retries": 5,
                        "retry.backoff.ms": 200,
                        "retry.backoff.max.ms": 5_000,
                        "message.timeout.ms": message_timeout_ms,
                        "linger.ms": 5,
                    }
                ),
            )

    async def publish(self, topic: str, event: Mapping[str, Any]) -> None:
        payload = serialize_event(event)
        headers: list[tuple[str, bytes]] = []
        request_id = event.get("request_id")
        if isinstance(request_id, str) and request_id:
            headers.append(("request_id", request_id.encode("utf-8")))

        def _send() -> None:
            self._producer.produce(
                topic,
                value=payload,
                headers=headers or None,
                on_delivery=self._on_delivery,
            )
            self._producer.poll(0)

        await asyncio.get_running_loop().run_in_executor(None, _send)
        record_kafka_event(topic)

    def _on_delivery(self, err: Any, msg: Any) -> None:
        if not err:
            return
        topic = str(msg.topic())
        value = msg.value()
        logger.error(
            "kafka_delivery_failed topic=%s error=%s", topic, err, extra={"capability": topic}
        )
        try:
            self._producer.produce(
                f"{topic}.dlq",
                value=value,
                headers=[("error", str(err).encode("utf-8"))],
            )
            self._producer.poll(0)
        except Exception:  # noqa: BLE001 - a callback must never raise into librdkafka
            logger.exception("kafka_dlq_produce_failed topic=%s", topic)

    def flush(self, timeout: float = 10.0) -> int:
        """Block until queued messages are delivered; returns undelivered count."""
        return self._producer.flush(timeout)
