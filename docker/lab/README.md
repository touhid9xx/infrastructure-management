# DOCKER-D — Simulation lab (demo stage)

Single-machine demo: Containerlab FRR topology + SNMP simulators for device
inventory, containerized NFS (userspace Ganesha) + iSCSI (tgt) targets, all
feeding the prod stack (`docker-compose.prod.yml`).

## Prerequisites

- Docker Desktop with WSL2 backend.
- Containerlab, installed **inside a WSL2 Ubuntu distro** (Containerlab is a
  Linux binary; run it where the Docker engine socket is available):
  ```bash
  # in WSL2 Ubuntu, Docker engine reachable (Docker Desktop WSL integration):
  curl -fsSL https://get.containerlab.dev | sudo bash
  containerlab version
  ```
- Ports 8000/3001/5432/9090/9092/6379 free — stop the dev stack first
  (`docker compose stop` in repo root; data volumes are kept).

## Bring-up order

```powershell
# 1) Prod stack (PowerShell, repo root)
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml ps

# 2) Migrate + seed lab nodes
alembic -c backend/alembic.ini upgrade head   # (venv active; .env -> prod PG via compose port 5432)
Get-Content docker\lab\seed-nodes.sql | docker compose -f docker-compose.prod.yml exec -T postgres psql -U infra -d infra
Invoke-RestMethod -Uri http://localhost:8000/api/v1/inventory -Method Get   # lab nodes listed

# 3) SNMP simulators (switch / SAN / router walks)
docker compose -f docker/lab/snmp-compose.yml up -d

# 4) Containerlab topology (WSL2 Ubuntu shell, repo mounted under /mnt/d/...)
docker build -t infra-lab-host:latest docker/lab/host
containerlab deploy -t docker/lab/infra-demo.clab.yml
containerlab inspect --name infra-demo
```

## Demo triggers

```powershell
# Execute a provisioning request end-to-end (simulation transport in prod compose):
$body = @{ tenant_id="t1"; requester="alice@example.com"; capability="net"; vendor="cisco_ios"; action="create_vlan"; intent=@{ vlan_id=42 }; idempotency_key="demo-0001" } | ConvertTo-Json -Depth 5
$created = Invoke-RestMethod -Uri http://localhost:8000/api/v1/requests -Method Post -Body $body -ContentType "application/json"
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/requests/$($created.request_id)/approve" -Method Post -Body (@{ approver="bob@example.com" } | ConvertTo-Json) -ContentType "application/json"
# poll GET /api/v1/requests/{id} until COMPLETED; watch worker logs:
docker compose -f docker-compose.prod.yml logs worker --tail 20

# Live metrics feed (SNMP poller frames land on Redis Pub/Sub -> SSE):
curl.exe -N "http://localhost:8000/api/v1/stream/metrics?capability=net"

# Link degradation in the lab (WSL2 shell):
containerlab tools netem set --node sw1 --interface eth1 --delay 1000ms
```

Grafana: http://localhost:3001 (admin/admin) — folder **Infrastructure** →
*Infrastructure Platform Overview* (provisioning rate/duration, drift,
Kafka emitted, Celery depth, API latency). Prometheus: http://localhost:9090.

## Teardown

```bash
containerlab destroy -t docker/lab/infra-demo.clab.yml --cleanup
```
```powershell
docker compose -f docker/lab/snmp-compose.yml down
docker compose -f docker-compose.prod.yml down
```

## D2 — Wi-Fi client simulator

Two ways to drive join/leave events into the live UI:

```powershell
# PowerShell wrapper (backend venv python + confluent-kafka), repo root:
.\docker\lab\simulate_wifi_client.ps1 -Cycles 3 -IntervalSeconds 5
# Watch http://localhost:3000/wifi-clients update live (prepend/remove + toasts).
```

```powershell
# Containerised, periodic (profile-gated in the root/prod compose):
docker compose --profile wifi-lab up -d wifi-client-sim
docker compose logs -f wifi-client-sim
docker compose --profile wifi-lab down   # stop simulator (profile services stop with it)
```

Both publish the exact B8 payload shape to `infra.wifi.client_joined` /
`client_left` on Kafka; the F10 page consumes them via
`GET /api/v1/wifi/stream` (and `GET /api/v1/wifi/clients` for the initial list).

Kafka networking note (learned live in D2): the broker advertises a single
listener (`PLAINTEXT kafka:9092`) with RF=1 offsets/transaction topics —
dual-advertised listeners and RF=3 defaults both silently break consumer
groups on a single broker. Host-side clients (native simulator, native
uvicorn in dev mode) resolve `kafka` via a one-time hosts entry in an
admin PowerShell:

```powershell
Add-Content C:\Windows\System32\drivers\etc\hosts "`n127.0.0.1 kafka"
```

Container clients (api, worker, simulator) need no hosts entry.

## Honest limitations

- Vendor transports are **simulation** clients in prod compose
  (`VENDOR_TRANSPORT=simulation` default) until SSH/libvirt/ONTAP clients
  bind to the lab devices — execute still flows the full pipeline.
- SNMP enumerator returns raw sysDescr/sysUptime fields; mapping those to
  inventory `model`/`status` (and thus automatic drift) lands with lab
  device profiles — reconcile logic itself is unit-proven.
- NFS uses userspace Ganesha (no kernel nfsd in containers); iSCSI uses tgt.
