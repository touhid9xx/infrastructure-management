"""Custom Prometheus metrics helpers (rule 15): counters/gauge/histogram wiring."""

from __future__ import annotations

from prometheus_client import REGISTRY

from backend.core.metrics import (
    record_drift_findings,
    record_kafka_event,
    record_provisioning_request,
    set_celery_queue_depth,
)


def _sample(name: str, labels: dict[str, str] | None = None) -> float:
    value = REGISTRY.get_sample_value(name, labels or {})
    return float(value or 0.0)


def test_record_provisioning_request_increments_by_state() -> None:
    before = _sample("provisioning_requests_total", {"state": "PENDING_APPROVAL"})
    record_provisioning_request("PENDING_APPROVAL")
    assert _sample("provisioning_requests_total", {"state": "PENDING_APPROVAL"}) == before + 1


def test_record_drift_findings_counts() -> None:
    before = _sample("drift_findings_total", {"severity": "warn"})
    record_drift_findings("warn", count=3)
    assert _sample("drift_findings_total", {"severity": "warn"}) == before + 3
    record_drift_findings("warn", count=0)
    assert _sample("drift_findings_total", {"severity": "warn"}) == before + 3


def test_record_kafka_event_by_topic() -> None:
    before = _sample("kafka_events_emitted_total", {"topic": "infra.request.created"})
    record_kafka_event("infra.request.created")
    assert _sample("kafka_events_emitted_total", {"topic": "infra.request.created"}) == before + 1


def test_set_celery_queue_depth_gauge() -> None:
    set_celery_queue_depth(7)
    assert _sample("celery_queue_depth") == 7
    set_celery_queue_depth(0)
