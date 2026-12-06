"""RedisCache against fakeredis: roundtrip, namespacing, TTL enforcement."""

from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from backend.infrastructure.repositories.redis_cache import KEY_PREFIX, RedisCache


@pytest.fixture()
def redis_client() -> Redis:
    return FakeRedis(decode_responses=True)


@pytest.fixture()
def cache(redis_client: Redis) -> RedisCache:
    return RedisCache(redis_client)


async def test_cache_set_get_roundtrip(cache: RedisCache) -> None:
    await cache.set("node:summary:1", "hello", ttl_seconds=60)
    assert await cache.get("node:summary:1") == "hello"


async def test_cache_get_missing_returns_none(cache: RedisCache) -> None:
    assert await cache.get("nope") is None


async def test_cache_delete_removes_key(cache: RedisCache) -> None:
    await cache.set("k", "v", ttl_seconds=60)
    await cache.delete("k")
    assert await cache.get("k") is None


async def test_cache_keys_are_namespaced(cache: RedisCache, redis_client: Redis) -> None:
    await cache.set("summary", "v", ttl_seconds=60)
    raw_keys = await redis_client.keys(f"{KEY_PREFIX}*")
    assert raw_keys == [f"{KEY_PREFIX}summary"]


async def test_cache_set_applies_ttl(cache: RedisCache, redis_client: Redis) -> None:
    await cache.set("summary", "v", ttl_seconds=30)
    ttl = await redis_client.ttl(f"{KEY_PREFIX}summary")
    assert 0 < ttl <= 30


async def test_cache_rejects_non_positive_ttl(cache: RedisCache) -> None:
    with pytest.raises(ValueError):
        await cache.set("k", "v", ttl_seconds=0)


async def test_cache_overwrite_replaces_value(cache: RedisCache) -> None:
    await cache.set("k", "first", ttl_seconds=60)
    await cache.set("k", "second", ttl_seconds=60)
    assert await cache.get("k") == "second"
