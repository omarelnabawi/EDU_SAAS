"""Bootstrap CLI helpers (002 T016)."""

from __future__ import annotations

import uuid

from scripts.bootstrap_admin import describe, dev_user_id


def test_dev_user_id_matches_dev_login() -> None:
    assert dev_user_id("Admin@Example.com") == uuid.uuid5(
        uuid.NAMESPACE_URL, "edu-saas:admin@example.com"
    )


def test_describe_hides_credentials() -> None:
    shown = describe("postgresql+psycopg://app_backend.ref:s3cret@pooler.example.com:5432/postgres")
    assert "s3cret" not in shown and "app_backend" not in shown
    assert shown.endswith("@pooler.example.com:5432/postgres")
