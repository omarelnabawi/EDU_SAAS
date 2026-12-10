"""Alembic head == SQLAlchemy models on real PostgreSQL (002 T059)."""

from __future__ import annotations

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from app.core import settings as settings_module
from app.models_registry import Base
from sqlalchemy import create_engine, inspect, text

from tests.postgres.conftest import TEST_POSTGRES_URL

pytestmark = pytest.mark.postgres

PARTIAL_INDEXES = {
    "transfer_requests": {"uq_transfer_one_pending": "status"},
}


def _alembic(monkeypatch: pytest.MonkeyPatch) -> Config:
    monkeypatch.setenv("DATABASE_URL", TEST_POSTGRES_URL)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", TEST_POSTGRES_URL)
    settings_module.get_settings.cache_clear()
    return Config("alembic.ini")


def test_migrations_match_models(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = create_engine(TEST_POSTGRES_URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    config = _alembic(monkeypatch)
    try:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
            assert diff == [], diff
            inspector = inspect(connection)
            for table, indexes in PARTIAL_INDEXES.items():
                found = {ix["name"]: ix for ix in inspector.get_indexes(table)}
                for name, column in indexes.items():
                    assert found[name]["unique"]
                    where = found[name].get("dialect_options", {}).get("postgresql_where", "")
                    assert column in str(where), (name, where)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    finally:
        command.downgrade(config, "base")
        settings_module.get_settings.cache_clear()
        engine.dispose()
