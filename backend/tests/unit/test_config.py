"""B1 config: env-driven, fail-fast validation, CORS allowlist parsing."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core.config import Settings


def test_defaults_are_dev_sane() -> None:
    settings = Settings()
    assert settings.port == 8000
    assert settings.cors_origin_list == ["http://localhost:3000"]
    assert settings.redis_url.endswith("/0")
    assert settings.redis_broker_url.endswith("/1")


def test_cors_origins_parse_comma_list() -> None:
    settings = Settings(cors_origins="http://a:3000, http://b:3000 ,")
    assert settings.cors_origin_list == ["http://a:3000", "http://b:3000"]


def test_invalid_port_fails_fast() -> None:
    with pytest.raises(ValidationError):
        Settings(port=70000)
