# IT Infrastructure Management Platform

A capability-based platform for managing **network, operating systems,
virtualization, block storage, file storage, and Wi-Fi** resources from a
single machine — with approval-gated provisioning, vendor driver adapters,
Kafka-backed event streaming, drift detection, and an advisory local LLM.

Everything runs locally: Docker provides the infrastructure and a
Containerlab/SNMP simulation lab stands in for physical hardware. No
enterprise hardware, cloud account, or external network service is required.

---

## 1. Project summary

Operators submit provisioning requests (create a VLAN, spin up a VM, allocate
a SAN volume…) that flow through a deterministic pipeline:

```
submit ──► PENDING_APPROVAL ──► APPROVING ──► PROVISIONING ──► COMPLETED / FAILED
                  │ reject            │
                  └──────► REJECTED   └── executed by a Celery worker
                                          via a vendor driver adapter
```

Every state transition publishes a domain event to **Kafka**; the UI consumes
metrics and events live over **SSE**. A periodic **reconciler** compares
enumerated reality against the inventory record and raises **drift findings**.
A local **Ollama (qwen2)** assistant can *propose* intents — advisory only —
which a human then sends through the same approval pipeline. Nothing executes
directly from the LLM.

## 2. Objectives & achievements

**Objective:** manage network, OS, virtualization, SAN/NAS storage (and later
Wi-Fi) on one machine, with strictly enforced architecture and full
code-agent verifiability (every stage gated by tests/builds/headless checks).

**Achieved**

- **Capability-based inventory** — nodes carry any subset of
  `{net, compute, san, nas, os, wifi}` simultaneously (e.g. a NAS that also
  hosts VMs, an access point that is also a network switch). No fat "Device"
  aggregate; vendor payloads never leak into the domain.
- **Approval-gated provisioning** — submit → approve (approver ≠ requester)
  → enqueue → driver execution, with idempotency keys, persisted steps, and
  terminal failure recording.
- **Vendor drivers behind ports** — Cisco IOS, libvirt, and NetApp ONTAP
  adapters translate intents to vendor operations; live transports bind to
  the lab, simulation transports demo honestly by default.
- **Real-time drift detection** — SNMP enumeration reconciled against
  inventory on a Celery beat; findings stream to the UI with
  accept-actual / enforce-desired resolution (enforce opens a normal
  provisioning request).
- **Wi-Fi discovery** — access points scan associated clients; joins/leaves
  diff against cached state, emit Kafka events, and update the UI live.
- **Simulation lab** — Containerlab FRR topology, Ganesha NFS + tgt iSCSI
  targets, three SNMP simulators impersonating switch/SAN/router, and a
  periodic Wi-Fi client simulator — all demonstrable on one workstation.
- **Machine-checkable quality** — 204 backend tests (≥80% coverage gate,
  ruff + mypy strict), 27 Playwright browserless UI tests, AST architecture
  test enforcing layer rules in CI.

## 3. Architecture overview

### Onion + SPE (Single Point of Entry)

Dependencies point **inward only**. `composition/` is the single point of
entry: the only place concrete adapters are constructed and the only place
`FastAPI()` is built. The rule set is enforced by
`backend/tests/unit/test_architecture.py` (AST import scan, CI-blocking).

```
        ┌──────────────────────────────────────────────────┐
        │               composition/  (SPE)                │
        │    app_factory · container · lifespan · worker   │
        └──────────┬───────────────────────┬───────────────┘
                   │ wires                 │ wires
        ┌──────────▼───────────┐ ┌─────────▼──────────────────┐
        │     interfaces/      │ │      infrastructure/       │
        │ routers · schemas    │ │ repositories · drivers ·   │
        │ SSE endpoints · DI   │ │ external adapters          │
        │ (depends on ports)   │ │ (Kafka, Celery, SNMP, LLM) │
        └──────────┬───────────┘ └─────────┬──────────────────┘
                   │  application ports    │ implements ports
                   └──────────┬────────────┘
        ┌─────────────────────▼─────────────────────┐
        │                application/               │
        │ use cases + ports (typing.Protocol)       │
        └─────────────────────┬─────────────────────┘
                              │ uses
        ┌─────────────────────▼─────────────────────┐
        │                  domain/                  │
        │ entities · capabilities · value objects   │
        │ exceptions (pure Python, zero I/O)        │
        └───────────────────────────────────────────┘
```

**Dependency rules**

| Layer | May import | Must never import |
|---|---|---|
| `domain/` | nothing | FastAPI, Kafka, Redis, Celery, SQLAlchemy, pydantic, any I/O |
| `application/` | `domain/` (+ stdlib) | FastAPI, vendor SDKs, infrastructure, interfaces |
| `infrastructure/` | `domain/`, `application/` | `interfaces/` |
| `interfaces/` | `application/` ports & use cases, `domain/` exceptions | `infrastructure/` (only via ports from the container) |
| `composition/` | everything | — (the only wiring point) |

### Capability model

Capabilities are composable traits, not a device hierarchy:

| Capability | Persists as | Structural protocol | Example node |
|---|---|---|---|
| Network | `net` | `NetworkCapable` (.vlans) | core switch |
| Compute | `compute` | `ComputeCapable` (.vms) | hypervisor |
| Block storage | `san` | `BlockStorageCapable` (.block_volumes) | SAN array |
| File storage | `nas` | `FileStorageCapable` (.file_shares) | NAS + VM host |
| OS | `os` | `OsCapable` (.services, .packages) | Windows/Linux server |
| Wi-Fi | `wifi` | `WiFiCapable` (.list_connected_clients()) | access point |

Drivers are registered by `(capability, vendor)` in a `DriverRegistry`;
execution resolves through it — adding a vendor means adding one adapter
package and one registry line.

### Event backbone

Kafka topics: `infra.request.created`, `infra.request.approved`,
`infra.request.rejected`, `infra.request.provisioning`,
`infra.request.completed`, `infra.request.failed`, `infra.drift.detected`,
`infra.wifi.client_joined`, `infra.wifi.client_left` (+ `<topic>.dlq`).
Redis serves two physically separate roles in the full stack: cache
(LRU, DB 0) and Celery broker/results (noeviction/AOF, DB 1).

## 4. Tech stack

**Backend** — Python 3.12 · FastAPI · Pydantic v2 + pydantic-settings ·
SQLAlchemy 2 (async) + Alembic · PostgreSQL · Redis · Celery 5.6 (worker in
Docker) · Apache Kafka (confluent-kafka) · Prometheus (instrumentator +
custom counters) · Ollama (qwen2:1.5b on-path, qwen2:7b deep prompts,
advisory only) · pytest + fakeredis + httpx · ruff · mypy strict

**Frontend** — Next.js 16 (App Router, TypeScript strict, Turbopack) ·
pnpm only · Tailwind CSS v4 + shadcn/ui tokens · TanStack Query v5 ·
Zustand (UI state only) · react-hook-form + Zod (mirroring backend schemas) ·
Chart.js · Framer Motion · Sonner · next-themes · Lucide · Playwright
(headless `data-testid` gates)

**Infrastructure** — Docker Compose v2 (full stack) · Containerlab (FRR
switches/routers, Ubuntu hosts) · snmpsim device impersonators ·
NFS-Ganesha + tgt iSCSI targets · GitHub Actions CI mirroring local gates

## 5. Installation & setup (Windows PowerShell)

Prerequisites: Python 3.12 (`py -3.12`), Node 24 + pnpm (`npm install -g pnpm`
or `corepack enable`), Docker Desktop (WSL2 backend).

```powershell
cd D:\Projects\infrastructure-management

# --- Backend environment (one-time) ---
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
# If execution policy blocks activation (one-time, this session only):
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -e "backend[dev]"
Copy-Item .env.example .env

# --- Full stack (recommended) ---
docker compose up -d
docker compose ps
docker compose exec -T api python -m alembic -c backend/alembic.ini upgrade head
Get-Content docker\lab\seed-nodes.sql | docker compose exec -T postgres psql -U infra -d infra

# --- Frontend (native, both modes) ---
cd frontend
pnpm install
Copy-Item .env.example .env.local
pnpm dev            # http://localhost:3000
```

Optional profiles: `--profile llm` (Ollama, then
`docker compose exec ollama ollama pull qwen2:1.5b`) and
`--profile wifi-lab` (periodic Wi-Fi join/leave simulator).

**Dev mode alternative:** run infrastructure only
(`docker compose up -d postgres redis-cache redis-queue kafka prometheus grafana`),
the worker container on the compose network (see `docker/lab/README.md`),
`uvicorn backend.main:app --reload --port 8000` natively, and `pnpm dev` for
the UI. Note: host-native Kafka clients need a one-time hosts entry
(`127.0.0.1 kafka`, admin PowerShell) because the broker advertises
`kafka:9092` — see the lab README troubleshooting section.

Key URLs: UI http://localhost:3000 · API http://localhost:8000/docs ·
Prometheus http://localhost:9090 · Grafana http://localhost:3001
(admin/admin; folder *Infrastructure* → *Infrastructure Platform Overview*).

## 6. Running the simulation lab

```powershell
# SNMP simulators (also included as snmp-sw/san/rtr in the root compose):
docker compose -f docker/lab/snmp-compose.yml up -d
```

In a WSL2 Ubuntu shell with Docker + Containerlab (install:
`curl -fsSL https://get.containerlab.dev | sudo bash`):

```bash
docker build -t infra-lab-host:latest docker/lab/host
containerlab deploy -t docker/lab/infra-demo.clab.yml
containerlab inspect --name infra-demo
# degrade a link and watch metrics react:
containerlab tools netem set --node sw1 --interface eth1 --delay 1000ms
```

Wi-Fi demo: `.\docker\lab\simulate_wifi_client.ps1 -Cycles 3 -IntervalSeconds 5`
(or the `wifi-lab` profile above) — joins/leaves appear live on
http://localhost:3000/wifi-clients with toasts. Full runbook, teardown, and
honest limitations: [`docker/lab/README.md`](docker/lab/README.md).

## 7. Testing instructions

Backend (repo root, venv active):

```powershell
.\check.ps1        # ruff (--fix --unsafe-fixes) + ruff format + mypy + pytest -q
mypy --config-file backend/pyproject.toml backend        # strict
pytest backend/tests -q --cov=backend --cov-report=term-missing --cov-fail-under=80
```

Frontend (from `frontend/`):

```powershell
pnpm run typecheck
pnpm run build
pnpm exec playwright install chromium   # once
pnpm exec playwright test --reporter=line
```

Current counts: **204 backend tests** (≥80% coverage gate; unit tests use
fake ports, integration tests use fakeredis + SQLite + TestClient) and
**27 Playwright tests** (inventory live query, requests lifecycle, node
capability tabs, SSE metrics/drift, Wi-Fi live cache updates, full journey,
mobile viewport, error/not-found surfaces). CI
(`.github/workflows/ci.yml`) runs the same commands.

## 8. API reference

Interactive OpenAPI at **http://localhost:8000/docs** (tags: health,
inventory, requests, drift, stream, assistant, wifi). Highlights:

- `GET /healthz` · `/readyz` · `/metrics`
- `GET /api/v1/inventory?tenant_id=&capability=` · `GET /api/v1/nodes/{id}` (+`/relationships`)
- `POST /api/v1/requests` (202, idempotent) · `POST …/approve` · `POST …/reject` · `GET …/{id}` · `GET /api/v1/requests`
- `GET /api/v1/drift?node_id=&severity=` · `POST /api/v1/drift/{id}/resolve`
- `GET /api/v1/stream/metrics` · `GET /api/v1/stream/events?request_id=` (SSE)
- `POST /api/v1/assistant/query` (advisory proposal; 503 envelope when Ollama is down)
- `GET /api/v1/wifi/clients?ap_id=` · `GET /api/v1/wifi/stream` (SSE join/left)

All errors use one envelope: `{ "error": { "code", "message", "request_id" } }`.

---

*Built stage-by-stage (B1–B10 · F1–F10 · DOCKER-D/D2) with machine-checkable
gates at every step: pytest + ruff + mypy for backend, build + headless
Playwright for frontend, `docker compose ps` health for infrastructure.*
