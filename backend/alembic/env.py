"""Alembic async environment. URL resolution order:
$DATABASE_URL env var -> Settings (DATABASE_URL / .env) -> ini fallback.
Target metadata is the shared infrastructure Base with BOTH repository
model modules imported so every table is registered."""

from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import backend.infrastructure.repositories.sqlalchemy_drift as _drift_models  # noqa: F401
import backend.infrastructure.repositories.sqlalchemy_request as _request_models  # noqa: F401
from alembic import context
from backend.core.config import load_settings
from backend.infrastructure.repositories.sqlalchemy_inventory import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    return os.environ.get("DATABASE_URL") or load_settings().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online_async() -> None:
    engine = create_async_engine(get_url())
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_migrations_online_async())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
