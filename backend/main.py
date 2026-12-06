"""Uvicorn entry point: `uvicorn backend.main:app --reload --port 8000`
(run from the repository root). All construction lives in composition/."""

from __future__ import annotations

import uvicorn

from backend.composition.app_factory import create_app
from backend.core.config import load_settings

settings = load_settings()
app = create_app(settings)

if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port)
