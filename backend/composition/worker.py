"""Worker entry (SPE): builds the SAME Container as the API.

B1: placeholder only. The Celery app + tasks land in B6 and run inside
Docker (prefork is unreliable on native Windows); this entry point is what
Dockerfile.worker invokes. Until then it exits loudly instead of silently
doing nothing."""

from __future__ import annotations

from backend.composition.container import Container, build_container
from backend.core.config import Settings, load_settings


def build_worker_container(settings: Settings | None = None) -> Container:
    return build_container(settings or load_settings())


def main() -> None:
    raise SystemExit(
        "Celery worker is wired in BACKEND-B6 (Dockerfile.worker). "
        "B1 intentionally has no tasks to run."
    )


if __name__ == "__main__":
    main()
