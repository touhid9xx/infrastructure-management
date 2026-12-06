"""Single lifespan: build the container once, attach to app.state, dispose
on shutdown. The worker entry (composition/worker.py) builds the same
Container from the same factory — one wiring truth for API and worker."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.composition.container import build_container
from backend.core.config import Settings, load_settings
from backend.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = getattr(app.state, "settings", None) or load_settings()
    configure_logging(settings.log_level)
    container = build_container(settings)
    app.state.container = container
    app.state.settings = settings
    logger.info("service_started environment=%s", settings.environment)
    try:
        yield
    finally:
        await container.dispose()
        app.state.container = None
        logger.info("service_stopped")
