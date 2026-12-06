"""Structured JSON logging. Fields: timestamp, level, service, logger, message,
request_id. Later stages add request_idempotency_key / node_id / capability /
latency_ms via `extra={}` on the log call. NEVER log credentials or raw vendor
payloads.

Implemented with the stdlib formatter (stable across python-json-logger major
versions, which churn their public API); the dependency stays pinned for the
day we need its filters.
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

# Set by interfaces/middleware/request_id.py for the lifetime of a request.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "service": "infrastructure-management",
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        for field in ("request_idempotency_key", "node_id", "capability", "latency_ms"):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info is not None:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Idempotent: safe to call from the app factory on every boot/test client."""
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
