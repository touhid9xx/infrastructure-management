# B1 quality gate — run from anywhere:  .\check.ps1
# Order is fixed: ruff (fix, unsafe-fixes) -> ruff format -> mypy -> pytest.
# Stops at the first failing step and exits with that step's exit code.
$ErrorActionPreference = "Stop"

# Always operate from the repo root (the folder containing this script),
# never from whatever directory the terminal happened to open in.
Set-Location $PSScriptRoot

if (Test-Path ".\.venv\Scripts\Activate.ps1") {
    . .\.venv\Scripts\Activate.ps1
} else {
    throw "No .venv found at $PSScriptRoot. Create it first: py -3.12 -m venv .venv; pip install -e `"backend[dev]`""
}

function Invoke-GateStep {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][scriptblock]$Command
    )
    Write-Host ""
    Write-Host "=== $Name ===" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FAILED: $Name (exit $LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

# 1. Ruff lint with auto-fixes (including unsafe ones — mypy+pytest below catch breakage)
Invoke-GateStep "ruff check backend --fix --unsafe-fixes" { ruff check backend --fix --unsafe-fixes }

# 2. Ruff format
Invoke-GateStep "ruff format backend" { ruff format backend }

# 3. Mypy (bare `mypy backend` uses the root mypy.ini package-base shim;
#    CI additionally runs: mypy --config-file backend/pyproject.toml backend)
Invoke-GateStep "mypy backend" { mypy backend }

# 4. Pytest — run from backend/ so backend/pyproject.toml [tool.pytest] applies
#    (testpaths/pythonpath/asyncio). Bare `pytest -q` from the repo root would
#    not load that config.
Push-Location backend
try {
    Invoke-GateStep "pytest -q" { pytest -q }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "ALL GATE STEPS PASSED" -ForegroundColor Green
