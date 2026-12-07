# Wi-Fi client join/leave simulator (DOCKER-D2) — PowerShell wrapper.
# Publishes infra.wifi.client_joined/left events to Kafka via the backend
# venv's Python (confluent-kafka). Watch http://localhost:3000/wifi-clients
# update live while this runs.
#
# Usage:
#   .\docker\lab\simulate_wifi_client.ps1 [-Cycles 3] [-IntervalSeconds 5]
#       [-KafkaBootstrap localhost:9092] [-ApId <uuid>]
param(
    [string]$KafkaBootstrap = "localhost:9092",
    [string]$ApId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    [int]$Cycles = 3,
    [double]$IntervalSeconds = 5
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$python = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "No backend venv python at $python — run: pip install -e backend[dev] (from repo root, venv active)"
}

& $python (Join-Path $PSScriptRoot "simulate_wifi_client.py") `
    --bootstrap $KafkaBootstrap `
    --ap-id $ApId `
    --cycles $Cycles `
    --interval $IntervalSeconds

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
