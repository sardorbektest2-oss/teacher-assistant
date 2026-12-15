"""DB: SQLAlchemy async engine, session factory, umumiy tiplar va migratsiyalar."""

import enum
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from alembic import command
from alembic.config import Config
from fastapi import Depends, Request
from sqlalchemy import DateTime, Dialect, Enum, event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SessionFactory = async_sessionmaker[AsyncSession]


class Base(DeclarativeBase):
    """Barça modellar uçun asos."""


class UtcDateTime(TypeDecorator[datetime]):
    """SQLite timezone saqlamaydi: bazaga naive UTC yoziladi, öqilganda UTC qaytadi."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime is not allowed; use app.core.clock.utcnow()")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


def enum_column[E: enum.Enum](enum_cls: type[E]) -> Enum:
    """Enum'ni qiymati (`"active"`) bilan VARCHAR sifatida saqlaydigan tip."""
    return Enum(
        enum_cls,
        native_enum=False,
        length=16,
        values_callable=lambda members: [member.value for member in members],
    )


def create_engine(database_url: str) -> AsyncEngine:
    """Engine yaratadi; SQLite uçun papka va PRAGMA'larni sozlaydi."""
    ensure_sqlite_dir(database_url)
    engine = create_async_engine(database_url)
    if engine.dialect.name == "sqlite":
        event.listen(engine.sync_engine, "connect", _sqlite_pragmas)
    return engine


def _sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
    # WAL — öquvçi yozayotganda dashboard öqiy oladi; busy_timeout — qisqa navbat kutadi
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def ensure_sqlite_dir(database_url: str) -> None:
    """SQLite fayli uçun papkani yaratadi (`data/`)."""
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)


def create_session_factory(engine: AsyncEngine) -> SessionFactory:
    """Session factory: commit'dan keyin obyektlar öqiş uçun yaroqli qoladi."""
    return async_sessionmaker(engine, expire_on_commit=False)


def alembic_config(database_url: str) -> Config:
    """Loyiha ildizidagi `alembic.ini` asosida config (har qanday papkadan işlaydi)."""
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    config.attributes["configure_logger"] = False
    return config


def run_migrations(database_url: str) -> None:
    """Barça migratsiyalarni qöllaydi. Event loop işlamayotganda çaqiriladi."""
    ensure_sqlite_dir(database_url)
    command.upgrade(alembic_config(database_url), "head")


def get_session_factory(request: Request) -> SessionFactory:
    """FastAPI dependency: lifespan'da yaratilgan session factory."""
    factory: SessionFactory = request.app.state.session_factory
    return factory


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: bitta sörov uçun DB session (yozuvlar aniq commit qilinadi)."""
    async with get_session_factory(request)() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_session)]
