"""StrEnums must equal the CHECK sets declared in migrations and models (002 T007)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from app.models_registry import Base
from app.modules.curriculum.enums import PrerequisiteKind, VersionStatus
from app.modules.enrollment.enums import HistoryAction, TransferStatus

VERSIONS = Path(__file__).resolve().parents[2] / "alembic" / "versions"


def _values(check_sql: str) -> set[str]:
    return set(re.findall(r"'([a-z_]+)'", check_sql))


def _migration_check(name: str) -> set[str]:
    """Values of the last CHECK named `name` across migrations (later ones may widen it)."""
    text = "\n".join(path.read_text(encoding="utf-8") for path in sorted(VERSIONS.glob("*.py")))
    strings = r'((?:"[^"]*"\s*)+)'
    patterns = [
        r"CheckConstraint\(\s*" + strings + r',\s*name="' + name + '"',  # create_table
        r'create_check_constraint\(\s*"' + name + r'",\s*' + strings + r"\)",  # batch
    ]
    found = [m for pattern in patterns for m in re.finditer(pattern, text)]
    assert found, f"CHECK {name} not found in migrations"
    last = max(found, key=lambda m: m.start())
    return _values("".join(re.findall(r'"([^"]*)"', last.group(1))))


def _model_check(table: str, name: str) -> set[str]:
    for constraint in Base.metadata.tables[table].constraints:
        if constraint.name == name:
            return _values(str(constraint.sqltext))  # type: ignore[attr-defined]
    raise AssertionError(f"{table}.{name} missing")


@pytest.mark.parametrize(
    ("enum", "table", "check"),
    [
        (VersionStatus, "curriculum_versions", "ck_curriculum_version_status"),
        (PrerequisiteKind, "lesson_prerequisites", "ck_prerequisite_kind"),
        (HistoryAction, "enrollment_history", "ck_enrollment_history_action"),
        (TransferStatus, "transfer_requests", "ck_transfer_status"),
    ],
)
def test_enum_matches_check(enum, table: str, check: str) -> None:
    expected = {member.value for member in enum}
    assert _model_check(table, check) == expected
    assert _migration_check(check) == expected
