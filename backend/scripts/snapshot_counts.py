"""Counts + conversation hashes before/after the 002 migration (T024).

    uv run python -m scripts.snapshot_counts      # prints JSON for DATABASE_URL

Used by tests/integration/test_migration_backfill.py to prove that moving to the
approved model loses nothing and rewrites no conversation context (FR-026/027).
"""

from __future__ import annotations

import hashlib
import json

import sqlalchemy as sa
from sqlalchemy.engine import Connection

TABLES = (
    "enrollments",
    "lessons",
    "lesson_versions",
    "conversations",
    "messages",
    "rolling_summaries",
    "learning_profiles",
)


def snapshot(connection: Connection) -> dict:
    counts = {
        table: connection.execute(sa.text(f"SELECT COUNT(*) FROM {table}")).scalar_one()  # noqa: S608
        for table in TABLES
    }
    hashes = {}
    rows = connection.execute(
        sa.text(
            "SELECT id, lesson_version_id, academic_context_snapshot FROM conversations ORDER BY id"
        )
    )
    for conversation_id, version_id, context in rows:
        if isinstance(context, str):
            context = json.loads(context)
        payload = json.dumps([str(version_id), context], sort_keys=True, ensure_ascii=False)
        hashes[str(conversation_id)] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return {"counts": counts, "conversation_hashes": hashes}


def main() -> int:
    from app.core.settings import get_settings

    url = get_settings().database_url.replace("+aiosqlite", "").replace("+asyncpg", "")
    engine = sa.create_engine(url)
    with engine.connect() as connection:
        print(json.dumps(snapshot(connection), indent=2, ensure_ascii=False))
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
