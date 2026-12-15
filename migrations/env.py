"""Alembic muhiti: async SQLite, modellar barça feature'lardan yiğiladi."""

import asyncio
from logging.config import fileConfig
from typing import Literal

from alembic import context
from alembic.autogenerate.api import AutogenContext
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

import app.llm
import app.quizzes
import app.students
from app.core.config import DatabaseSettings
from app.core.db import Base, UtcDateTime

# Modellar metadata'ga tuşişi uçun import qilingan
_MODEL_PACKAGES = (app.llm, app.quizzes, app.students)

config = context.config

# Ilova içidan çaqirilganda (run_migrations) ilovaning log sozlamasini buzmaslik uçun
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", DatabaseSettings().database_url)

target_metadata = Base.metadata


def _render_item(type_: str, obj: object, _autogen_context: AutogenContext) -> str | Literal[False]:
    # UtcDateTime bazada oddiy DATETIME — migratsiyada ilova kodiga boğlanmaslik uçun
    if type_ == "type" and isinstance(obj, UtcDateTime):
        return "sa.DateTime()"
    return False


def run_migrations_offline() -> None:
    """SQL skript yaratiş (bazaga ulanmasdan)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        render_item=_render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Ulanişda migratsiyalarni bajaradi (SQLite uçun batch rejimi)."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        render_item=_render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Async engine bilan migratsiya."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Bazaga ulanib migratsiya qiliş."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
