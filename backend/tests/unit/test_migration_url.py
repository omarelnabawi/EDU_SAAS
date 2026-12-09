"""MIGRATION_DATABASE_URL: Alembic may use a DDL role; the runtime never does (T003)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.core.settings import Settings, get_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_migration_url_falls_back_to_database_url() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+psycopg://runtime@host/db",
    )
    assert settings.effective_migration_database_url == (
        "postgresql+psycopg://runtime@host/db"
    )


def test_migration_url_overrides_only_for_migrations() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+psycopg://app_backend@host/db",
        migration_database_url="postgresql+psycopg://app_migrator@host/db",
    )
    assert settings.effective_migration_database_url == (
        "postgresql+psycopg://app_migrator@host/db"
    )
    # The runtime engine reads database_url; it must stay the DML-only role.
    assert settings.database_url == "postgresql+psycopg://app_backend@host/db"


def test_alembic_uses_migration_url_not_runtime_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime_db = tmp_path / "runtime.db"
    # "%" in the path checks the configparser escaping in alembic/env.py.
    migration_db = tmp_path / "migr%20ator.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{runtime_db}")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", f"sqlite+aiosqlite:///{migration_db}")
    monkeypatch.chdir(BACKEND_DIR)
    get_settings.cache_clear()
    try:
        command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    finally:
        get_settings.cache_clear()

    assert not runtime_db.exists()
    with sqlite3.connect(migration_db) as conn:
        tables = {row[0] for row in conn.execute("select name from sqlite_master")}
    assert "alembic_version" in tables
    assert "lessons" in tables
