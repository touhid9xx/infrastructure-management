"""Redis Pub/Sub metrics stream (MetricsStreamPort).

Channel convention: `infra:metrics:<capability-value>` (e.g. `infra:metrics:net`),
plus `infra:metrics:all` when no capability filter is given. Producers
(SNMP poller B6, adapter metric collectors) publish JSON strings there;
the SSE route re-emits them verbatim. Constructed ONLY in composition.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from redis.asyncio import Redis

from backend.domain.value_objects import Capability


def metrics_channel(capability: Capability | None) -> str:
    suffix = capability.value if capability is not None else "all"
    return f"infra:metrics:{suffix}"


class RedisMetricsStream:
    def __init__(self, client: Redis) -> None:
        self._client = client

    async def stream_metrics(
        self, capability: Capability | None = None
    ) -> AsyncGenerator[str, None]:
        # Any: redis-py's PubSub.aclose() stub is untyped under mypy --strict.
        pubsub: Any = self._client.pubsub()
        await pubsub.subscribe(metrics_channel(capability))
        try:
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                data = message.get("data")
                if data is None:
                    continue
                yield data.decode("utf-8") if isinstance(data, bytes) else str(data)
        finally:
            await pubsub.aclose()
