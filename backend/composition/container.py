"""Composition root (SPE): the ONLY place adapters/clients are instantiated.

B3 wiring state:
  - cache / inventory_repo / request_repo: REAL adapters (Redis DB 0 cache,
    SQLAlchemy async repos over settings.database_url)
  - event_bus / event_stream: REAL Kafka adapters (producer + consumer)
  - driver_registry: REAL registry (B5 drivers; live transports bind in DOCKER-D)
  - task_queue: REAL Celery queue (Redis broker DB 1; worker in Docker, B6)
  - llm: REAL Ollama adapter (advisory only; degrades to 503 envelope when down)

No module outside composition/ may call redis.Redis(...), Celery(...),
KafkaProducer(...), or instantiate a vendor driver directly.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import redis.asyncio as redis_asyncio
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.application.ports import (
    CachePort,
    DriftRepositoryPort,
    DriverRegistryPort,
    EventBusPort,
    EventStreamPort,
    InventoryRepositoryPort,
    LlmPort,
    MetricsStreamPort,
    NodeEnumeratorPort,
    RequestRepositoryPort,
    TaskQueuePort,
    WiFiDiscoveryPort,
)
from backend.core.config import Settings
from backend.infrastructure.drivers.registry import build_default_registry
from backend.infrastructure.drivers.wifi_scanner.adapter import WiFiScannerAdapter
from backend.infrastructure.external.celery_queue import CeleryTaskQueue, create_celery_app
from backend.infrastructure.external.kafka_consumer import DomainEventConsumer
from backend.infrastructure.external.kafka_producer import KafkaEventBus
from backend.infrastructure.external.ollama_llm import OllamaLlmAdapter
from backend.infrastructure.external.redis_metrics import RedisMetricsStream
from backend.infrastructure.external.snmp_poller import SnmpNodeEnumerator
from backend.infrastructure.repositories.redis_cache import RedisCache
from backend.infrastructure.repositories.sqlalchemy_drift import SqlAlchemyDriftRepository
from backend.infrastructure.repositories.sqlalchemy_inventory import SqlAlchemyInventoryRepository
from backend.infrastructure.repositories.sqlalchemy_request import SqlAlchemyRequestRepository


@dataclass(slots=True)
class Container:
    settings: Settings
    cache: CachePort | None = None
    inventory_repo: InventoryRepositoryPort | None = None
    request_repo: RequestRepositoryPort | None = None
    drift_repo: DriftRepositoryPort | None = None
    node_enumerator: NodeEnumeratorPort | None = None
    wifi_scanner: WiFiDiscoveryPort | None = None
    event_bus: EventBusPort | None = None
    event_stream: EventStreamPort | None = None
    metrics_stream: MetricsStreamPort | None = None
    task_queue: TaskQueuePort | None = None
    driver_registry: DriverRegistryPort | None = None
    llm: LlmPort | None = None
    session_factory: async_sessionmaker[AsyncSession] | None = None
    redis_client: Redis | None = None
    engine: AsyncEngine | None = None

    async def dispose(self) -> None:
        """Close owned clients: flush Kafka producer, close Redis, dispose engine."""
        if isinstance(self.event_bus, KafkaEventBus):
            await asyncio.get_running_loop().run_in_executor(None, self.event_bus.flush, 5.0)
        if self.redis_client is not None:
            await self.redis_client.aclose()
            self.redis_client = None
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None


def build_container(settings: Settings) -> Container:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        engine, expire_on_commit=False
    )
    # redis.asyncio.Redis is not generic in redis-py 7 — bare type here;
    # decode_responses=True guarantees str values at runtime.
    redis_client: Redis = redis_asyncio.from_url(settings.redis_url, decode_responses=True)
    return Container(
        settings=settings,
        cache=RedisCache(redis_client),
        inventory_repo=SqlAlchemyInventoryRepository(session_factory),
        request_repo=SqlAlchemyRequestRepository(session_factory),
        drift_repo=SqlAlchemyDriftRepository(session_factory),
        node_enumerator=SnmpNodeEnumerator(),
        wifi_scanner=WiFiScannerAdapter(simulation=settings.wifi_scanner_simulation),
        event_bus=KafkaEventBus(settings.kafka_bootstrap_servers),
        event_stream=DomainEventConsumer(settings.kafka_bootstrap_servers),
        metrics_stream=RedisMetricsStream(redis_client),
        task_queue=CeleryTaskQueue(
            create_celery_app(settings.redis_broker_url, settings.redis_broker_url)
        ),
        driver_registry=build_default_registry(settings.vendor_transport),
        llm=OllamaLlmAdapter(
            settings.ollama_base_url,
            model_fast=settings.ollama_model_fast,
            model_deep=settings.ollama_model_deep,
            timeout_seconds=settings.ollama_timeout_seconds,
        ),
        session_factory=session_factory,
        redis_client=redis_client,
        engine=engine,
    )
