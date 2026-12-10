"""002 US5: 0003 demo data -> approved model, nothing lost (T031, FR-026/027, SC-007).

Builds a database at revision 0003 with 001-style demo rows (raw inserts, so the
test does not depend on today's ORM models), snapshots it, upgrades to head and
checks: same counts, same conversation context hashes, every enrollment mapped
with one `migrated` history row, and a clean downgrade -> upgrade round trip.
"""

from __future__ import annotations

import os
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from app.core import settings as settings_module
from scripts.snapshot_counts import snapshot

BACKEND = Path(__file__).resolve().parents[2]
TEST_POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL", "").strip()


def _insert(connection, table: str, **values) -> None:
    columns = []
    for name, value in values.items():
        if isinstance(value, uuid.UUID):
            columns.append(sa.column(name, sa.Uuid()))
        elif isinstance(value, datetime):
            columns.append(sa.column(name, sa.DateTime(timezone=True)))
        elif isinstance(value, date):
            columns.append(sa.column(name, sa.Date()))
        elif isinstance(value, dict):
            columns.append(sa.column(name, sa.JSON()))
        else:
            columns.append(sa.column(name))
    connection.execute(sa.table(table, *columns).insert().values(**values))


@pytest.fixture
def migrated_db(tmp_path, monkeypatch):
    if TEST_POSTGRES_URL:
        async_url = TEST_POSTGRES_URL
        sync_url = TEST_POSTGRES_URL
        engine = sa.create_engine(sync_url)
        with engine.begin() as connection:
            connection.execute(sa.text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    else:
        async_url = f"sqlite+aiosqlite:///{tmp_path}/backfill.db"
        sync_url = f"sqlite:///{tmp_path}/backfill.db"
        engine = sa.create_engine(sync_url)
    monkeypatch.setenv("DATABASE_URL", async_url)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", async_url)
    monkeypatch.chdir(BACKEND)
    settings_module.get_settings.cache_clear()
    config = Config("alembic.ini")
    yield config, engine
    if TEST_POSTGRES_URL:
        command.downgrade(config, "base")
    settings_module.get_settings.cache_clear()
    engine.dispose()


def _seed_demo(engine, *, second_version: bool = False) -> dict:
    ids = {name: uuid.uuid4() for name in (
        "year", "grade", "term", "version", "subject", "lesson", "lesson_version",
        "student", "enrollment", "conversation",
    )}
    now = datetime(2026, 12, 7, tzinfo=UTC)
    with engine.begin() as c:
        _insert(c, "academic_years", id=ids["year"], label="2026/2027",
                starts_on=date(2026, 9, 1), ends_on=date(2027, 6, 30), is_current=True)
        _insert(c, "grades", id=ids["grade"], label="الصف الثالث الإعدادي",
                stage="preparatory", sort_order=3)
        _insert(c, "terms", id=ids["term"], academic_year_id=ids["year"], grade_id=ids["grade"],
                label="الفصل الدراسي الأول", starts_on=date(2026, 9, 15),
                ends_on=date(2027, 1, 20))
        _insert(c, "curriculum_versions", id=ids["version"], country="EG",
                curriculum_name="المنهج المصري", version_label="2026",
                academic_year_id=ids["year"])
        if second_version:
            _insert(c, "curriculum_versions", id=uuid.uuid4(), country="EG",
                    curriculum_name="المنهج المصري", version_label="2026-b",
                    academic_year_id=ids["year"])
        _insert(c, "subjects", id=ids["subject"], grade_id=ids["grade"],
                curriculum_version_id=ids["version"], label="الدراسات الاجتماعية")
        _insert(c, "lessons", id=ids["lesson"], subject_id=ids["subject"],
                slug="october-1973", title="حرب أكتوبر 1973")
        _insert(c, "lesson_versions", id=ids["lesson_version"], lesson_id=ids["lesson"],
                version_number=1, status="published", content="نص الدرس", published_at=now)
        _insert(c, "students", id=ids["student"], email="student@example.com", status="active")
        _insert(c, "enrollments", id=ids["enrollment"], student_id=ids["student"],
                academic_year_id=ids["year"], grade_id=ids["grade"], term_id=ids["term"],
                status="active")
        _insert(c, "conversations", id=ids["conversation"], student_id=ids["student"],
                lesson_version_id=ids["lesson_version"],
                academic_context_snapshot={"term_id": str(ids["term"]), "grade_label": "3"},
                status="open", exchange_count=1, started_at=now, last_activity_at=now)
        for sequence, role in ((1, "student"), (2, "tutor")):
            _insert(c, "messages", id=uuid.uuid4(), conversation_id=ids["conversation"],
                    sequence=sequence, role=role, content="نص")
    return ids


def test_backfill_keeps_everything_and_maps_every_enrollment(migrated_db) -> None:
    config, engine = migrated_db
    command.upgrade(config, "0003")
    ids = _seed_demo(engine)
    with engine.connect() as c:
        before = snapshot(c)

    command.upgrade(config, "head")
    with engine.connect() as c:
        after = snapshot(c)
        assert after == before
        enrollment = c.execute(
            sa.text("SELECT offering_id, active_offering_term_id FROM enrollments")
        ).one()
        assert enrollment.offering_id is not None
        assert enrollment.active_offering_term_id is not None
        history = c.execute(
            sa.text("SELECT action, to_status FROM enrollment_history")
        ).all()
        assert [(h.action, h.to_status) for h in history] == [("migrated", "active")]
        lesson = c.execute(
            sa.text("SELECT unit_id, curriculum_version_id, sequence FROM lessons")
        ).one()
        assert lesson.unit_id is not None and lesson.sequence == 1
        version = c.execute(sa.text("SELECT status, curriculum_id FROM curriculum_versions")).one()
        assert version.status == "active" and version.curriculum_id is not None
        country = c.execute(sa.text("SELECT code, name_ar FROM countries")).one()
        assert (country.code, country.name_ar) == ("EG", "مصر")
        unit = c.execute(sa.text("SELECT title_ar FROM units")).one()
        assert unit.title_ar == "الوحدة الأولى"

    # Round trip: back to 0003 restores the demo shape, then forward again.
    command.downgrade(config, "0003")
    with engine.connect() as c:
        assert snapshot(c) == before
    command.upgrade(config, "head")
    with engine.connect() as c:
        assert snapshot(c) == before
        assert c.execute(sa.text("SELECT COUNT(*) FROM enrollment_history")).scalar_one() == 1
    assert ids["enrollment"]


def test_backfill_aborts_when_a_year_has_two_versions(migrated_db) -> None:
    config, engine = migrated_db
    command.upgrade(config, "0003")
    _seed_demo(engine, second_version=True)
    command.upgrade(config, "0004")
    with pytest.raises(RuntimeError, match="more than one curriculum version"):
        command.upgrade(config, "0005")


@pytest.mark.asyncio
async def test_new_conversation_snapshot_has_additive_keys(client, database, auth) -> None:
    """002 T029: new snapshots gain offering/curriculum/country keys; old keys stay."""
    from tests.conftest import seed_world

    seeded = await seed_world(database)
    started = await client.post(
        f"/api/v1/lessons/{seeded['lesson_id']}/conversations", headers=auth
    )
    assert started.status_code == 201
    async with database.session() as session:
        from app.models_registry import Conversation

        conversation = await session.get(
            Conversation, uuid.UUID(started.json()["conversation_id"])
        )
        snapshot_keys = set(conversation.academic_context_snapshot)
    assert {"offering_id", "offering_term_id", "curriculum_id", "country_code"} <= snapshot_keys
    assert {"academic_year_id", "grade_id", "term_id", "subject_ids"} <= snapshot_keys
