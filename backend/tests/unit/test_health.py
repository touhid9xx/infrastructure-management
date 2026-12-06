"""B1 smoke: /healthz, /readyz, /metrics (+ envelope + request-id header)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_healthz_returns_ok(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_echoes_request_id_header(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-Id": "probe-123"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "probe-123"


def test_healthz_mints_request_id_when_absent(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.headers["x-request-id"]  # non-empty uuid


def test_readyz_returns_component_flags(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ready", "degraded"}
    assert set(body["components"]) == {"redis", "kafka", "drivers", "ollama"}
    assert body["components"]["drivers"] is True


def test_metrics_exposes_http_requests_total(client: TestClient) -> None:
    client.get("/healthz")  # generate at least one instrumented request
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/no-such-route")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "http_error"
    assert error["request_id"]


def test_openapi_advertises_health_routes(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/healthz" in paths
    assert "/readyz" in paths
