# IT Infrastructure Management Platform

Capability-based management of **network**, **OS**, **virtualization**, and
**storage** resources. Operators submit provisioning requests that flow through
an approval gate, then execute via vendor adapters. Real-time metrics and
drift detection stream to the UI via SSE. An optional local LLM (Ollama
qwen2) provides advisory summaries and proposed intents — execution always
re-enters the deterministic request pipeline.

## Architecture — onion + SPE

Dependencies point **inward only**. `composition/` is the single point of
entry (SPE): the only place adapters are instantiated and the only place
`FastAPI()` is constructed. Enforced by an AST architecture test in CI.

```
        ┌────────────────────────────────────────────────┐
        │                composition/ (SPE)              │
        │   app_factory · container · lifespan · worker  │
        └───────┬──────────────────┬─────────────────────┘
                │ wires            │ wires
        ┌───────▼───────┐  ┌───────▼────────────────────┐
        │ interfaces/   │  │ infrastructure/            │
        │ routers, DI,  │  │ repositories · drivers ·   │
        │ SSE, schemas  │  │ external (Kafka/Celery/    │
        └───────┬───────┘  │ SNMP/Ollama adapters)      │
                │ ports    └───────┬────────────────────┘
                └────────┬─────────┘
        ┌───────────────▼────────────────────┐
        │            application/            │
        │   use cases + ports (Protocols)    │
        └───────────────┬────────────────────┘
                    uses│
        ┌───────────────▼────────────────────┐
        │              domain/               │
        │ entities · capabilities · values   │
        └────────────────────────────────────┘
```

### Module map

```
backend/
  domain/          entities.py capabilities.py value_objects.py exceptions.py
  application/     ports.py use_cases/{submit,approve,reject,execute}_request.py
                   use_cases/{query_inventory,stream_events,reconcile_node,resolve_drift}.py
  infrastructure/
    repositories/  sqlalchemy_{inventory,request,drift}.py redis_cache.py
    drivers/       registry.py net_cisco_ios/ compute_libvirt/ san_netapp_ontap/
                   (+ net_juniper/ compute_vsphere/ nas_nfs/ os_linux_ssh/ os_windows_winrm/)
    external/      kafka_producer.py kafka_consumer.py celery_queue.py
                   snmp_poller.py redis_metrics.py ollama_llm.py (assistant stage)
  interfaces/      api/v1/{routes_health,routes_inventory,routes_requests,
                   routes_drift,routes_stream}.py schemas/ deps.py errors.py
                   middleware/request_id.py
  composition/     app_factory.py container.py lifespan.py worker.py
  core/            config.py logging.py metrics.py
  alembic/         env.py versions/0001_initial.py 0002_drift_finding.py
docker/lab/        Containerlab topology + FRR configs + lab host + SNMP walks + seed SQL
frontend/          Next.js 16 app (see frontend/README.md)
```

Domain speaks in `ManagedNode`, `ProvisioningRequest`, `Vlan`, `Vm`,
`BlockVolume`, `FileShare` — never in vendor shapes. Vendor payloads live in
adapter DTOs only. Every request state transition publishes a Kafka event;
the log is the audit source of truth.

## Running it

### Full stack (one command, canonical from B7)

```powershell
cd D:\Projects\infrastructure-management
docker compose up -d
docker compose ps
```

Services: `api` (:8000), `worker` (Celery, in Docker), `postgres`,
`redis-cache` (LRU), `redis-queue` (noeviction/AOF), `kafka`, `prometheus`
(:9090), `grafana` (:3001, dashboard *Infrastructure Platform Overview*
pre-provisioned), `snmp-sw/san/rtr` simulators (:16161–16163/udp), optional
`ollama` (`--profile llm`, :11434). API/worker use **simulation** vendor
transports by default (`VENDOR_TRANSPORT=simulation`) so the execute
pipeline completes end-to-end before lab devices bind.

```powershell
docker compose exec -T api python -m alembic -c backend/alembic.ini upgrade head
Get-Content docker\lab\seed-nodes.sql | docker compose exec -T postgres psql -U infra -d infra
```

### Dev mode (native API + Docker worker)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1   # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -e "backend[dev]"
Copy-Item .env.example .env
docker compose up -d postgres redis kafka prometheus grafana   # dev infra (single Redis, DB 0/1)
docker build -f backend/docker/Dockerfile.worker -t infra-worker backend/
docker run -d --name infra-worker-dev --network infrastructure-management_infra-net `
  -e DATABASE_URL=postgresql+asyncpg://infra:infra@postgres:5432/infra `
  -e REDIS_BROKER_URL=redis://redis:6379/1 -e REDIS_URL=redis://redis:6379/0 `
  -e KAFKA_BOOTSTRAP_SERVERS=kafka:9092 -e VENDOR_TRANSPORT=simulation `
  infra-worker celery -A backend.composition.worker:celery_app worker -B --loglevel=info
uvicorn backend.main:app --reload --port 8000        # tab 1
cd frontend; pnpm install; pnpm dev                  # tab 2 (:3000)
```

> Frontend note: pnpm only. Playwright runs via `pnpm exec playwright test`
> (the `pnpm dlx` form cannot coexist with a locally pinned
> `@playwright/test` — see `frontend/README.md`).

## Lab (DOCKER-D)

Containerlab topology (FRR `sw1`/`rtr1`, Ubuntu `host1`, Ganesha NFS `nfs1`,
tgt iSCSI `iscsi1`) + SNMP simulators. Full runbook: `docker/lab/README.md`.

```bash
# in WSL2 Ubuntu with Docker + containerlab:
docker build -t infra-lab-host:latest docker/lab/host
containerlab deploy -t docker/lab/infra-demo.clab.yml
containerlab tools netem set --node sw1 --interface eth1 --delay 1000ms   # demo trigger
```

## API surface (v1, uniform error envelope)

| Endpoint | Purpose |
|---|---|
| `GET /healthz` · `/readyz` · `/metrics` | probes + Prometheus |
| `GET /api/v1/inventory?tenant_id=&capability=` | node list (F3 contract) |
| `GET /api/v1/nodes/{id}` (+`/relationships`) | node detail |
| `POST /api/v1/requests` (202) | submit (idempotent) |
| `POST /api/v1/requests/{id}/approve` · `/reject` (202) | approval gate (actor ≠ requester) |
| `GET /api/v1/requests/{id}` · `GET /api/v1/requests` | polling / list |
| `GET /api/v1/drift?node_id=&severity=` | drift findings |
| `POST /api/v1/drift/{id}/resolve` | accept actual / enforce desired |
| `GET /api/v1/stream/metrics?capability=` | SSE metric frames (Redis Pub/Sub) |
| `GET /api/v1/stream/events?request_id=` (alias `task_id`) | SSE domain events (Kafka) |

Errors: `{ "error": { "code", "message", "request_id" } }` — never stack traces.
OpenAPI with tags at http://localhost:8000/docs.

## Quality gates

```powershell
.\check.ps1    # ruff --fix --unsafe-fixes -> ruff format -> mypy -> pytest -q
mypy --config-file backend/pyproject.toml backend          # strict
pytest backend/tests -q --cov=backend --cov-fail-under=80  # >=80% enforced
```

CI (`.github/workflows/ci.yml`) mirrors these exactly: ruff, mypy strict,
pytest + coverage gate, `docker compose config`. Frontend gate per stage:
`pnpm run build` + `pnpm exec playwright test` (headless DOM assertions via
`data-testid`). Architecture test (`tests/unit/test_architecture.py`) fails
CI on any onion/SPE import violation.

## Configuration (Twelve-Factor)

All config via env (`.env.example`): `DATABASE_URL`, `REDIS_URL`
(cache, DB 0), `REDIS_BROKER_URL` (queue, DB 1), `KAFKA_BOOTSTRAP_SERVERS`,
`CORS_ORIGINS` (allowlist, never `*`), `OLLAMA_BASE_URL`,
`VENDOR_TRANSPORT` (`unavailable`|`simulation`), `NEXT_PUBLIC_API_BASE_URL`
(frontend). Validated at startup by pydantic-settings; secrets live only in
`.env` (gitignored).

## Stage map

B1 skeleton/SPE/CI → F1 Next.js shell · B2 domain/ports/repos → F2 mock
inventory · B3 Kafka/approve → F3 live inventory · B4 routes/SSE → F4
requests UI · B5 drivers/registry → F5 node detail · B6 Celery/SNMP/
reconcile + drift API → F6 real-time UI · DOCKER-D lab → **B7 full compose
+ reject endpoint + docs (this state)** → F7 AI assistant drawer → F8
error-boundary/responsive polish.
