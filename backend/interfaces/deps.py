"""FastAPI DI providers. These READ the already-built container from
app.state (attached by composition/lifespan.py) — they never construct
anything. That is what keeps interfaces/ free of infrastructure imports."""

from __future__ import annotations

from typing import Any

from fastapi import Request

from backend.core.config import Settings


def get_container(request: Request) -> Any:
    container: Any = getattr(request.app.state, "container", None)
    if container is None:
        raise RuntimeError("Container not initialised: lifespan did not run")
    return container


def get_settings(request: Request) -> Settings:
    settings: Any = getattr(get_container(request), "settings", None)
    if settings is None:
        raise RuntimeError("Settings not present on container")
    return settings  # type: ignore[no-any-return]
