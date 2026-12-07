"""Twelve-Factor settings: env vars only, loaded once via pydantic-settings.

Loaded from process env first, then a repo-root `.env` (see `.env.example`).
Validation fails fast at startup: an invalid value raises before the app boots.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    service_name: str = "infrastructure-management"
    environment: str = "dev"
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = "INFO"

    # Comma-separated allowlist. Never "*" outside a throwaway dev shell.
    cors_origins: str = "http://localhost:3000"

    # Redis DB 0 = cache (LRU, TTL-bound). DB 1 = Celery broker/results (noeviction).
    # Physically split into two services once the worker lands (B6/B7).
    redis_url: str = "redis://localhost:6379/0"
    redis_broker_url: str = "redis://localhost:6379/1"

    # Consumed from B2 (SQLAlchemy/Alembic). Declared now so .env is stable.
    database_url: str = "postgresql+asyncpg://infra:infra@localhost:5432/infra"

    # Consumed from B3 (Kafka). Declared now so .env is stable.
    kafka_bootstrap_servers: str = "localhost:9092"

    # Advisory-only local LLM (qwen2). Consumed by the Ollama adapter later.
    ollama_base_url: str = "http://localhost:11434"
    ollama_model_fast: str = "qwen2:1.5b"  # on-path summarisation/extraction
    ollama_model_deep: str = "qwen2:7b"  # offline-style analysis prompts
    # Cold model load on CPU can exceed 30s (verified live in H1); 120s gives
    # first-load/generation headroom while still bounding a wedged request.
    ollama_timeout_seconds: float = Field(default=120.0, gt=0, le=120)

    # Vendor driver transport: "unavailable" (fail loudly; live transports
    # bind in DOCKER-D) or "simulation" (canned-success simulator clients
    # for local/lab demos of the execute pipeline).
    vendor_transport: str = "unavailable"

    # Wi-Fi scanner: simulation clients (demo) vs real arp-scan subprocess.
    wifi_scanner_simulation: bool = False

    readiness_timeout_seconds: float = Field(default=0.5, gt=0, le=5)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


def load_settings() -> Settings:
    """Single construction point for Settings outside COMPOSITION (factory/tests)."""
    return Settings()
