"""SPE wiring: deps read (never build) the container; worker reuses the factory."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from backend.composition.container import Container
from backend.composition.worker import build_worker_container
from backend.composition.worker import main as worker_main
from backend.core.config import Settings
from backend.interfaces.deps import get_container, get_settings


def test_deps_read_container_from_app_state(app: FastAPI, settings: Settings) -> None:
    with TestClient(app) as _client:
        request = Request(scope={"type": "http", "app": app})
        container = get_container(request)
        assert isinstance(container, Container)
        assert get_settings(request) is settings


def test_worker_container_comes_from_same_factory(settings: Settings) -> None:
    container = build_worker_container(settings)
    assert isinstance(container, Container)
    assert container.settings is settings


def test_worker_main_exits_loudly_until_b6() -> None:
    with pytest.raises(SystemExit, match="BACKEND-B6"):
        worker_main()


def test_main_entry_exposes_app() -> None:
    import backend.main as main_module

    assert isinstance(main_module.app, FastAPI)
