"""Composition root (SPE): the ONLY place adapters/clients are instantiated.

B1 shape: settings only. Each later stage adds exactly its own fields here
(cache/repos in B2, event bus in B3, drivers in B5, task queue + LLM in B6+):

    @dataclass
    class Container:
        settings, cache, inventory_repo, request_repo,
        event_bus, task_queue, driver_registry, llm

No module outside composition/ may call redis.Redis(...), Celery(...),
KafkaProducer(...), or instantiate a vendor driver directly.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.core.config import Settings


@dataclass(slots=True)
class Container:
    settings: Settings

    def dispose(self) -> None:
        """Close owned clients (flush Kafka, close Redis, ...). No-op in B1:
        settings own no connections yet. Later stages extend this method."""
        return None


def build_container(settings: Settings) -> Container:
    return Container(settings=settings)
