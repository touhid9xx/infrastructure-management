"""Kafka adapters with fake producer/consumer: serialization round-trip,
headers, DLQ on delivery failure, consumer poll + request-id filtering.
No broker required (real-broker smoke happens in the Docker lab stage)."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Callable, Mapping
from typing import Any

import pytest

from backend.application.use_cases.stream_events import StreamEventsUseCase
from backend.infrastructure.external.kafka_consumer import DomainEventConsumer
from backend.infrastructure.external.kafka_producer import (
    KafkaEventBus,
    deserialize_event,
    serialize_event,
)


class FakeKafkaError:
    def __str__(self) -> str:
        return "BROKER_BOOM"


class FakeMessage:
    def __init__(self, topic: str, value: bytes | None, error: Any = None) -> None:
        self._topic = topic
        self._value = value
        self._error = error

    def topic(self) -> str:
        return self._topic

    def value(self) -> bytes | None:
        return self._value

    def error(self) -> Any:
        return self._error


class FakeProducer:
    def __init__(self, fail_delivery: bool = False, raise_on_dlq: bool = False) -> None:
        self.calls: list[tuple[str, bytes | None, list[tuple[str, bytes]] | None]] = []
        self.fail_delivery = fail_delivery
        self.raise_on_dlq = raise_on_dlq
        self.last_callback: Callable[[Any, Any], None] | None = None
        self.flush_calls: list[float] = []

    def produce(
        self,
        topic: str,
        value: bytes | None = None,
        headers: list[tuple[str, bytes]] | None = None,
        on_delivery: Callable[[Any, Any], None] | None = None,
    ) -> None:
        if self.raise_on_dlq and topic.endswith(".dlq"):
            raise RuntimeError("dlq broker down")
        self.calls.append((topic, value, headers))
        if on_delivery is not None:
            self.last_callback = on_delivery
            if self.fail_delivery and not topic.endswith(".dlq"):
                on_delivery(FakeKafkaError(), FakeMessage(topic, value))
        return None

    def poll(self, timeout: float) -> int:
        return 0

    def flush(self, timeout: float) -> int:
        self.flush_calls.append(timeout)
        return 0


class FakeConsumer:
    def __init__(self, messages: list[FakeMessage]) -> None:
        self.messages = messages
        self.subscribed: list[str] | None = None
        self.closed = False

    def subscribe(self, topics: list[str]) -> None:
        self.subscribed = topics

    def poll(self, timeout: float) -> FakeMessage | None:
        if not self.messages:
            return None
        return self.messages.pop(0)

    def close(self) -> None:
        self.closed = True


def test_kafka_producer_serializes_event_json() -> None:
    event = {"b": 2, "a": {"nested": [1, 2]}, "request_id": "r-1"}

    payload = serialize_event(event)

    assert payload == b'{"a":{"nested":[1,2]},"b":2,"request_id":"r-1"}'
    assert deserialize_event(payload) == event


def test_kafka_deserialize_rejects_non_object() -> None:
    with pytest.raises(ValueError):
        deserialize_event(b"[1,2,3]")


async def test_kafka_event_bus_publishes_with_request_id_header() -> None:
    producer = FakeProducer()
    bus = KafkaEventBus("localhost:9092", producer=producer)
    event = {"request_id": "r-1", "state": "APPROVING"}

    await bus.publish("infra.request.approved", event)

    assert len(producer.calls) == 1
    topic, value, headers = producer.calls[0]
    assert topic == "infra.request.approved"
    assert value is not None and json.loads(value) == event
    assert headers == [("request_id", b"r-1")]


async def test_kafka_event_bus_without_request_id_has_no_header() -> None:
    producer = FakeProducer()
    bus = KafkaEventBus("localhost:9092", producer=producer)

    await bus.publish("infra.drift.detected", {"node_id": "n1"})

    assert producer.calls[0][2] is None


async def test_kafka_delivery_callback_success_is_noop() -> None:
    producer = FakeProducer()
    bus = KafkaEventBus("localhost:9092", producer=producer)
    await bus.publish("infra.request.created", {"request_id": "r-1"})

    assert producer.last_callback is not None
    producer.last_callback(None, FakeMessage("infra.request.created", b"{}"))
    assert len(producer.calls) == 1


async def test_kafka_delivery_failure_goes_to_dlq() -> None:
    producer = FakeProducer(fail_delivery=True)
    bus = KafkaEventBus("localhost:9092", producer=producer)

    await bus.publish("infra.request.created", {"request_id": "r-1"})

    topics = [call[0] for call in producer.calls]
    assert topics == ["infra.request.created", "infra.request.created.dlq"]
    dlq_headers = producer.calls[1][2]
    assert dlq_headers is not None and dlq_headers[0][0] == "error"


async def test_kafka_dlq_failure_never_raises() -> None:
    producer = FakeProducer(fail_delivery=True, raise_on_dlq=True)
    bus = KafkaEventBus("localhost:9092", producer=producer)

    await bus.publish("infra.request.created", {"request_id": "r-1"})  # must not raise
    assert producer.calls[0][0] == "infra.request.created"


def test_kafka_event_bus_flush_delegates() -> None:
    producer = FakeProducer()
    bus = KafkaEventBus("localhost:9092", producer=producer)
    assert bus.flush(1.5) == 0
    assert producer.flush_calls == [1.5]


def test_kafka_event_bus_default_construction() -> None:
    bus = KafkaEventBus("localhost:9092")
    assert bus.flush(0.2) == 0


async def test_kafka_consumer_poll_once_deserializes_and_skips_bad() -> None:
    valid = serialize_event({"request_id": "r-1", "state": "APPROVING"})
    consumer = DomainEventConsumer(
        "localhost:9092",
        consumer=FakeConsumer(
            [
                FakeMessage("infra.request.approved", valid),
                FakeMessage("infra.request.approved", b"ignored", error=FakeKafkaError()),
                FakeMessage("infra.request.approved", None),
                FakeMessage("infra.request.approved", b"not-json"),
            ]
        ),
    )

    first = await consumer.poll_once(0.01)
    assert first == ("infra.request.approved", {"request_id": "r-1", "state": "APPROVING"})
    assert await consumer.poll_once(0.01) is None  # error message skipped
    assert await consumer.poll_once(0.01) is None  # empty value skipped
    assert await consumer.poll_once(0.01) is None  # malformed JSON skipped
    await consumer.aclose()


async def test_kafka_consumer_stream_filters_by_request_id() -> None:
    fake = FakeConsumer(
        [
            FakeMessage(
                "infra.request.approved",
                serialize_event({"request_id": "r-2", "state": "APPROVING"}),
            ),
            FakeMessage(
                "infra.request.approved",
                serialize_event({"request_id": "r-1", "state": "APPROVING"}),
            ),
        ]
    )
    consumer = DomainEventConsumer("localhost:9092", consumer=fake)
    stream: AsyncGenerator[tuple[str, Mapping[str, Any]], None] = consumer.stream(
        ("infra.request.approved",), request_id="r-1"
    )

    topic, event = await stream.__anext__()

    assert topic == "infra.request.approved"
    assert event["request_id"] == "r-1"
    assert fake.subscribed == ["infra.request.approved"]
    await stream.aclose()
    assert fake.closed is True


async def test_stream_events_use_case_forwards_filtered_events() -> None:
    fake = FakeConsumer(
        [
            FakeMessage(
                "infra.request.created",
                serialize_event({"request_id": "r-9", "state": "PENDING_APPROVAL"}),
            )
        ]
    )
    consumer = DomainEventConsumer("localhost:9092", consumer=fake)
    use_case = StreamEventsUseCase(consumer)

    stream: AsyncGenerator[tuple[str, Mapping[str, Any]], None] = use_case.stream_for_request("r-9")
    topic, event = await stream.__anext__()

    assert topic == "infra.request.created"
    assert event["request_id"] == "r-9"
    await stream.aclose()
    assert fake.closed is True


async def test_kafka_consumer_stream_creates_fresh_consumer_each_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import backend.infrastructure.external.kafka_consumer as consumer_module

    created: list[FakeConsumer] = []

    def fake_factory() -> FakeConsumer:
        fake = FakeConsumer(
            [
                FakeMessage(
                    "infra.request.created",
                    serialize_event({"request_id": "r-1", "state": "PENDING_APPROVAL"}),
                )
            ]
        )
        created.append(fake)
        return fake

    monkeypatch.setattr(consumer_module, "Consumer", lambda _config: fake_factory())
    consumer = DomainEventConsumer("localhost:9092")

    first = consumer.stream(("infra.request.created",), request_id="r-1")
    _topic, event = await first.__anext__()
    assert event["request_id"] == "r-1"
    await first.aclose()

    second = consumer.stream(("infra.request.created",), request_id="r-1")
    _topic2, event2 = await second.__anext__()
    assert event2["request_id"] == "r-1"
    await second.aclose()

    # Two streams -> two distinct consumers, each closed at stream end.
    assert len(created) == 3  # constructor placeholder + one per stream
    assert created[1].closed is True
    assert created[2].closed is True
    await consumer.aclose()


async def test_kafka_consumer_default_construction_closes() -> None:
    consumer = DomainEventConsumer("localhost:9092")
    await consumer.aclose()
    await consumer.aclose()  # idempotent
