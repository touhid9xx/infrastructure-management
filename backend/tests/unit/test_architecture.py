"""Architecture gate (mandatory, rule 28): onion dependency rule + SPE.

Parses every backend source file with `ast` and asserts import discipline:

  - domain imports no framework/I/O/vendor modules and nothing above it
  - application imports domain only (no FastAPI/redis/celery/kafka/langchain/
    sqlalchemy/vendor SDKs, no infrastructure/interfaces/composition)
  - infrastructure never imports interfaces
  - interfaces never imports infrastructure or composition
  - ONLY composition (besides infrastructure itself) may import infrastructure
  - FastAPI() is constructed only in composition/app_factory.py (the SPE)
  - backend/main.py (the uvicorn entry) imports composition/core only

Fails CI on any violation. This test is the stage gate, not decoration.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
LAYERS = ("domain", "application", "infrastructure", "interfaces", "composition", "core")


def _source_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "tests" not in p.parts)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            prefix = "." * node.level + node.module if node.level else node.module
            found.add(prefix)
    return found


def _hits(imports: set[str], forbidden: Iterable[str]) -> list[str]:
    bad: list[str] = []
    for imp in imports:
        for banned in forbidden:
            if imp == banned or imp.startswith(banned + "."):
                bad.append(imp)
                break
    return sorted(bad)


def _layer_files(layer: str) -> list[Path]:
    return _source_files(BACKEND_DIR / layer)


def test_domain_imports_no_forbidden_modules() -> None:
    forbidden = {
        "fastapi",
        "starlette",
        "uvicorn",
        "pydantic",
        "pydantic_settings",
        "redis",
        "celery",
        "kafka",
        "confluent_kafka",
        "langchain",
        "langchain_ollama",
        "sqlalchemy",
        "alembic",
        "httpx",
        "backend.application",
        "backend.infrastructure",
        "backend.interfaces",
        "backend.composition",
        "backend.core",
    }
    for path in _layer_files("domain"):
        bad = _hits(_imports(path), forbidden)
        assert bad == [], f"{path.relative_to(BACKEND_DIR)} imports forbidden: {bad}"


def test_application_imports_domain_only() -> None:
    forbidden = {
        "fastapi",
        "starlette",
        "uvicorn",
        "redis",
        "celery",
        "kafka",
        "confluent_kafka",
        "langchain",
        "langchain_ollama",
        "sqlalchemy",
        "alembic",
        "backend.infrastructure",
        "backend.interfaces",
        "backend.composition",
    }
    for path in _layer_files("application"):
        bad = _hits(_imports(path), forbidden)
        assert bad == [], f"{path.relative_to(BACKEND_DIR)} imports forbidden: {bad}"


def test_infrastructure_never_imports_interfaces() -> None:
    for path in _layer_files("infrastructure"):
        bad = _hits(_imports(path), {"backend.interfaces", "fastapi", "starlette"})
        assert bad == [], f"{path.relative_to(BACKEND_DIR)} imports forbidden: {bad}"


def test_interfaces_never_imports_infrastructure_or_composition() -> None:
    for path in _layer_files("interfaces"):
        bad = _hits(_imports(path), {"backend.infrastructure", "backend.composition"})
        assert bad == [], f"{path.relative_to(BACKEND_DIR)} imports forbidden: {bad}"


def test_only_composition_imports_infrastructure() -> None:
    for layer in ("domain", "application", "interfaces", "core"):
        for path in _layer_files(layer):
            bad = _hits(_imports(path), {"backend.infrastructure"})
            assert bad == [], f"{path.relative_to(BACKEND_DIR)} imports infrastructure: {bad}"
    main_py = BACKEND_DIR / "main.py"
    bad = _hits(_imports(main_py), {"backend.infrastructure", "backend.interfaces"})
    assert bad == [], f"main.py imports forbidden layers: {bad}"


def test_fastapi_constructed_only_in_app_factory() -> None:
    allowed = (BACKEND_DIR / "composition" / "app_factory.py").resolve()
    for path in _source_files(BACKEND_DIR):
        if path.resolve() == allowed:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
                assert name != "FastAPI", (
                    f"{path.relative_to(BACKEND_DIR)} constructs FastAPI(); "
                    "only composition/app_factory.py may (SPE)"
                )


def test_spe_files_exist() -> None:
    # The single-point-of-entry files the whole wiring contract rests on.
    for rel in (
        "composition/app_factory.py",
        "composition/container.py",
        "composition/lifespan.py",
        "composition/worker.py",
        "interfaces/deps.py",
        "interfaces/errors.py",
        "interfaces/middleware/request_id.py",
        "core/config.py",
        "core/logging.py",
        "main.py",
    ):
        assert (BACKEND_DIR / rel).is_file(), f"missing SPE file: backend/{rel}"
