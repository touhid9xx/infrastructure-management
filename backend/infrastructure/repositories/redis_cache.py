"""Redis cache adapter (CachePort). Logical keys are namespaced to
`infra:cache:<key>` and every write carries a mandatory TTL (rule 19) —
this instance (DB 0) serves cache only, never Celery task state (DB 1)."""

from __future__ import annotations

from redis.asyncio import Redis

KEY_PREFIX = "infra:cache:"


class RedisCache:
    # redis.asyncio.Redis is NOT generic in redis-py 7 (Redis[str] raises
    # TypeError at runtime); decode_responses=True makes values str.
    def __init__(self, client: Redis, key_prefix: str = KEY_PREFIX) -> None:
        self._client = client
        self._key_prefix = key_prefix

    def _namespaced(self, key: str) -> str:
        return f"{self._key_prefix}{key}"

    async def get(self, key: str) -> str | None:
        raw = await self._client.get(self._namespaced(key))
        if raw is None:
            return None
        return raw.decode("utf-8") if isinstance(raw, bytes) else raw

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive (cache keys are TTL-bound)")
        await self._client.set(self._namespaced(key), value, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        await self._client.delete(self._namespaced(key))
