# IT Infrastructure Management Platform

Capability-based management of network, OS, virtualization, and storage
resources: provisioning requests through an approval gate, executed by vendor
adapters, with Kafka-backed events, SSE streaming to the UI, drift detection,
and an advisory-only local LLM (Ollama qwen2).

## Architecture (onion + SPE)

Dependencies point inward only. `composition/` is the single point of entry —
the only place concrete adapters are instantiated and the only place
`FastAPI()` is constructed.

```
domain <- application <- infrastructure
                      <- interfaces
             ^
        composition (SPE: app_factory / container / lifespan / worker)
```

- `backend/domain/` pure entities/capabilities/value objects/exceptions
- `backend/application/` use cases + ports (typing.Protocol)
- `backend/infrastructure/` repositories / vendor drivers / external adapters
- `backend/interfaces/` FastAPI routers, schemas, DI (reads `app.state.container`)
- `backend/composition/` app factory, container, lifespan, worker entry
- `backend/core/` pydantic-settings config + structured JSON logging

Enforced by `backend/tests/unit/test_architecture.py` (AST import scan).

## Backend (B1 state)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1   # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -e "backend[dev]"
Copy-Item .env.example .env
docker compose up -d postgres redis kafka prometheus grafana
uvicorn backend.main:app --reload --port 8000   # tab 1
```

```powershell
curl.exe -sS http://localhost:8000/healthz   # {"status":"ok"}
curl.exe -sS http://localhost:8000/readyz    # component flags (redis/kafka/drivers/ollama)
curl.exe -sS http://localhost:8000/metrics   # http_requests_total, ...
pytest backend/tests -q --cov=backend --cov-fail-under=80
ruff check backend
mypy --config-file backend/pyproject.toml backend
```

Grafana: http://localhost:3001 (admin/admin, Prometheus datasource pre-wired).
Prometheus: http://localhost:9090. API docs: http://localhost:8000/docs.
