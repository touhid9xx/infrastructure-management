"""Custom Prometheus metrics (rule 15), recorded at the edges
(interfaces routes, worker composition helpers, Kafka/Celery adapters)
so application use cases stay free of observability imports.

Exposed automatically by the instrumentator /metrics endpoint.
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

PROVISIONING_REQUESTS_TOTAL = Counter(
    "provisioning_requests_total",
    "Provisioning requests by observed state",
    ["state"],
)
PROVISIONING_DURATION_SECONDS = Histogram(
    "provisioning_duration_seconds",
    "Provisioning execution duration in seconds",
    ["capability"],
)
DRIFT_FINDINGS_TOTAL = Counter(
    "drift_findings_total",
    "Drift findings created by reconciliation",
    ["severity"],
)
KAFKA_EVENTS_EMITTED_TOTAL = Counter(
    "kafka_events_emitted_total",
    "Domain events published to Kafka",
    ["topic"],
)
CELERY_QUEUE_DEPTH = Gauge(
    "celery_queue_depth",
    "Current depth of the Celery broker queue",
)


def record_provisioning_request(state: str) -> None:
    PROVISIONING_REQUESTS_TOTAL.labels(state=state).inc()


def observe_provisioning_duration(capability: str, seconds: float) -> None:
    PROVISIONING_DURATION_SECONDS.labels(capability=capability).observe(seconds)


def record_drift_findings(severity: str, count: int = 1) -> None:
    if count > 0:
        DRIFT_FINDINGS_TOTAL.labels(severity=severity).inc(count)


def record_kafka_event(topic: str) -> None:
    KAFKA_EVENTS_EMITTED_TOTAL.labels(topic=topic).inc()


def set_celery_queue_depth(depth: int) -> None:
    CELERY_QUEUE_DEPTH.set(depth)
