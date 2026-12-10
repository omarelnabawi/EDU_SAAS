"""PostgreSQL-only tests (002 T004). Skipped unless TEST_POSTGRES_URL is set.

    docker compose -f docker-compose.test.yml up -d --wait
    TEST_POSTGRES_URL=postgresql+psycopg://edu_test:edu_test@localhost:55432/edu_test uv run pytest
"""

from __future__ import annotations

import os

import pytest

TEST_POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL", "").strip()


def pytest_collection_modifyitems(config, items) -> None:
    if TEST_POSTGRES_URL:
        return
    skip = pytest.mark.skip(reason="TEST_POSTGRES_URL is not set")
    for item in items:
        if "postgres" in item.keywords:
            item.add_marker(skip)
