"""Migratsiyalar modellarga mos (yangi model qöşilib, migratsiya unutilmagan)."""

from pathlib import Path

from alembic import command

from app.core.db import alembic_config, run_migrations


def test_migrations_match_models(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{tmp_path.as_posix()}/nested/migrate.db"

    run_migrations(url)

    # Farq bölsa: `uv run alembic revision --autogenerate -m "..."`
    command.check(alembic_config(url))
    assert (tmp_path / "nested" / "migrate.db").exists()
