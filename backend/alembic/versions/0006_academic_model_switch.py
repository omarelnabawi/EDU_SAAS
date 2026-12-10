"""002 switch: tighten the approved model and retire the demo-only rules.

T026: NOT NULL on the new links, deprecated columns become nullable, one OPEN
enrollment per student and year (partial unique index, replaces the full
UNIQUE), `transferred` status, lesson slug unique per curriculum version,
and at most one current academic year.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OPEN = sa.text("status IN ('active', 'suspended')")
CURRENT = sa.text("is_current")
# SQLite reflects the 0002 `UNIQUE (slug)` without a name; give it one in batch mode.
SQLITE_NAMES = {"uq": "uq_%(table_name)s_%(column_0_name)s"}


def _global_slug_name() -> str:
    return "lessons_slug_key" if op.get_bind().dialect.name == "postgresql" else "uq_lessons_slug"


def upgrade() -> None:
    with op.batch_alter_table("curriculum_versions") as batch:
        batch.alter_column("curriculum_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("country", existing_type=sa.String(80), nullable=True)
        batch.alter_column("curriculum_name", existing_type=sa.String(160), nullable=True)
        batch.alter_column("academic_year_id", existing_type=sa.Uuid(), nullable=True)

    with op.batch_alter_table("subjects") as batch:
        batch.alter_column("grade_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("curriculum_version_id", existing_type=sa.Uuid(), nullable=True)

    with op.batch_alter_table("lessons", naming_convention=SQLITE_NAMES) as batch:
        batch.alter_column("unit_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("curriculum_version_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("subject_id", existing_type=sa.Uuid(), nullable=True)
        batch.drop_constraint(_global_slug_name(), type_="unique")
        batch.create_unique_constraint("uq_lesson_version_slug", ["curriculum_version_id", "slug"])

    with op.batch_alter_table("enrollments") as batch:
        batch.alter_column("offering_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("active_offering_term_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("grade_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("term_id", existing_type=sa.Uuid(), nullable=True)
        batch.drop_constraint("uq_enrollment_student_year", type_="unique")
        batch.drop_constraint("ck_enrollments_status", type_="check")
        batch.create_check_constraint(
            "ck_enrollments_status", "status IN ('active', 'suspended', 'closed', 'transferred')"
        )
    op.create_index(
        "uq_one_open_enrollment_per_student_year",
        "enrollments",
        ["student_id", "academic_year_id"],
        unique=True,
        postgresql_where=OPEN,
        sqlite_where=OPEN,
    )
    op.create_index(
        "uq_single_current_academic_year",
        "academic_years",
        ["is_current"],
        unique=True,
        postgresql_where=CURRENT,
        sqlite_where=CURRENT,
    )


def downgrade() -> None:
    op.drop_index("uq_single_current_academic_year", table_name="academic_years")
    op.drop_index("uq_one_open_enrollment_per_student_year", table_name="enrollments")
    with op.batch_alter_table("enrollments") as batch:
        batch.drop_constraint("ck_enrollments_status", type_="check")
        batch.create_check_constraint(
            "ck_enrollments_status", "status IN ('active', 'suspended', 'closed')"
        )
        batch.create_unique_constraint(
            "uq_enrollment_student_year", ["student_id", "academic_year_id"]
        )
        batch.alter_column("term_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("grade_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("active_offering_term_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("offering_id", existing_type=sa.Uuid(), nullable=True)

    with op.batch_alter_table("lessons") as batch:
        batch.drop_constraint("uq_lesson_version_slug", type_="unique")
        batch.create_unique_constraint(_global_slug_name(), ["slug"])
        batch.alter_column("subject_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("curriculum_version_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("unit_id", existing_type=sa.Uuid(), nullable=True)

    with op.batch_alter_table("subjects") as batch:
        batch.alter_column("curriculum_version_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("grade_id", existing_type=sa.Uuid(), nullable=False)

    with op.batch_alter_table("curriculum_versions") as batch:
        batch.alter_column("academic_year_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("curriculum_name", existing_type=sa.String(160), nullable=False)
        batch.alter_column("country", existing_type=sa.String(80), nullable=False)
        batch.alter_column("curriculum_id", existing_type=sa.Uuid(), nullable=True)
