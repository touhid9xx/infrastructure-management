"""Shared fixtures. `client` uses the context-manager form so lifespan runs
(builds the container, attaches app.state) exactly as under uvicorn."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.composition.app_factory import create_app
from backend.core.config import Settings


@pytest.fixture()
def settings() -> Settings:
    return Settings(environment="test", cors_origins="http://localhost:3000")


@pytest.fixture()
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture()
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
