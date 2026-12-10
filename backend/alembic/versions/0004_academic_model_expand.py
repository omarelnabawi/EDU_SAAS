"""002 expand: approved academic model, enrollment history, transfers, admin.

Additive only (002 T006): new tables, and new NULLABLE columns on existing
tables. Nothing existing is dropped or tightened here; the backfill is 0005 and
the switch (NOT NULL, partial unique indexes, slug scope) is 0006.

RLS: same stance as 001 T004 (RLS off, no policies; FastAPI authorizes every
request; the Data API does not expose `public`). See 002 T060.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def _fk(target: str) -> sa.ForeignKey:
    return sa.ForeignKey(target, ondelete="RESTRICT")


def upgrade() -> None:
    # --- reference / structure tables -----------------------------------------
    op.create_table(
        "countries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("name_ar", sa.String(length=120), nullable=False),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("code", name="uq_countries_code"),
    )
    op.create_table(
        "curricula",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("country_id", sa.Uuid(), _fk("countries.id"), nullable=False),
        sa.Column("name_ar", sa.String(length=160), nullable=False),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("country_id", "name_ar", name="uq_curricula_country_name"),
    )
    op.create_index("ix_curricula_country_id", "curricula", ["country_id"])

    with op.batch_alter_table("curriculum_versions") as batch:
        batch.add_column(sa.Column("curriculum_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_curriculum_versions_curriculum_id",
            "curricula",
            ["curriculum_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.add_column(
            sa.Column("status", sa.String(length=20), server_default="draft", nullable=False)
        )
        batch.add_column(sa.Column("copied_from_version_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_curriculum_versions_copied_from_version_id",
            "curriculum_versions",
            ["copied_from_version_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.add_column(sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_unique_constraint(
            "uq_curriculum_version_label", ["curriculum_id", "version_label"]
        )
        batch.create_check_constraint(
            "ck_curriculum_version_status", "status IN ('draft', 'active', 'archived')"
        )
        batch.create_index("ix_curriculum_versions_curriculum_id", ["curriculum_id"])

    op.create_table(
        "academic_offerings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("academic_year_id", sa.Uuid(), _fk("academic_years.id"), nullable=False),
        sa.Column("grade_id", sa.Uuid(), _fk("grades.id"), nullable=False),
        sa.Column(
            "curriculum_version_id", sa.Uuid(), _fk("curriculum_versions.id"), nullable=False
        ),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.false(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint(
            "academic_year_id",
            "grade_id",
            "curriculum_version_id",
            name="uq_offering_year_grade_version",
        ),
    )
    op.create_index(
        "ix_academic_offerings_curriculum_version_id",
        "academic_offerings",
        ["curriculum_version_id"],
    )
    op.create_table(
        "offering_terms",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("offering_id", sa.Uuid(), _fk("academic_offerings.id"), nullable=False),
        sa.Column("label_ar", sa.String(length=80), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("legacy_term_id", sa.Uuid(), _fk("terms.id"), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("offering_id", "sequence", name="uq_offering_term_sequence"),
        sa.CheckConstraint("ends_on > starts_on", name="ck_offering_term_dates"),
    )
    op.create_index("ix_offering_terms_offering_id", "offering_terms", ["offering_id"])

    with op.batch_alter_table("subjects") as batch:
        batch.add_column(sa.Column("code", sa.String(length=40), nullable=True))
        batch.create_unique_constraint("uq_subjects_code", ["code"])

    op.create_table(
        "offering_subjects",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("offering_term_id", sa.Uuid(), _fk("offering_terms.id"), nullable=False),
        sa.Column("subject_id", sa.Uuid(), _fk("subjects.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("offering_term_id", "subject_id", name="uq_offering_subject"),
    )
    op.create_index(
        "ix_offering_subjects_offering_term_id", "offering_subjects", ["offering_term_id"]
    )
    op.create_table(
        "units",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("offering_subject_id", sa.Uuid(), _fk("offering_subjects.id"), nullable=False),
        sa.Column("title_ar", sa.String(length=200), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("offering_subject_id", "sequence", name="uq_unit_sequence"),
    )
    op.create_index("ix_units_offering_subject_id", "units", ["offering_subject_id"])

    with op.batch_alter_table("lessons") as batch:
        batch.add_column(sa.Column("unit_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_lessons_unit_id", "units", ["unit_id"], ["id"], ondelete="RESTRICT"
        )
        batch.add_column(sa.Column("curriculum_version_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_lessons_curriculum_version_id",
            "curriculum_versions",
            ["curriculum_version_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.add_column(sa.Column("sequence", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("copied_from_lesson_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_lessons_copied_from_lesson_id",
            "lessons",
            ["copied_from_lesson_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_unique_constraint("uq_lesson_unit_sequence", ["unit_id", "sequence"])
        batch.create_index("ix_lessons_unit_id", ["unit_id"])
        batch.create_index("ix_lessons_curriculum_version_id", ["curriculum_version_id"])

    op.create_table(
        "lesson_prerequisites",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("lesson_id", sa.Uuid(), _fk("lessons.id"), nullable=False),
        sa.Column("prerequisite_lesson_id", sa.Uuid(), _fk("lessons.id"), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column(
            "curriculum_version_id", sa.Uuid(), _fk("curriculum_versions.id"), nullable=False
        ),
        *_timestamps(),
        sa.CheckConstraint("lesson_id <> prerequisite_lesson_id", name="ck_prerequisite_not_self"),
        sa.CheckConstraint(
            "kind IN ('required', 'recommended', 'related')", name="ck_prerequisite_kind"
        ),
        sa.UniqueConstraint("lesson_id", "prerequisite_lesson_id", name="uq_lesson_prerequisite"),
    )
    op.create_index("ix_lesson_prerequisites_lesson_id", "lesson_prerequisites", ["lesson_id"])
    op.create_index(
        "ix_lesson_prerequisites_prerequisite_lesson_id",
        "lesson_prerequisites",
        ["prerequisite_lesson_id"],
    )

    # --- enrollment -----------------------------------------------------------
    with op.batch_alter_table("enrollments") as batch:
        batch.add_column(sa.Column("offering_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_enrollments_offering_id",
            "academic_offerings",
            ["offering_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.add_column(sa.Column("active_offering_term_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_enrollments_active_offering_term_id",
            "offering_terms",
            ["active_offering_term_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.add_column(sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_index("ix_enrollments_offering_id", ["offering_id"])

    op.create_table(
        "transfer_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_enrollment_id", sa.Uuid(), _fk("enrollments.id"), nullable=False),
        sa.Column(
            "target_curriculum_version_id",
            sa.Uuid(),
            _fk("curriculum_versions.id"),
            nullable=False,
        ),
        sa.Column("target_offering_id", sa.Uuid(), _fk("academic_offerings.id"), nullable=True),
        sa.Column("target_offering_term_id", sa.Uuid(), _fk("offering_terms.id"), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("submitted_by", sa.Uuid(), nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("target_enrollment_id", sa.Uuid(), _fk("enrollments.id"), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="ck_transfer_status"
        ),
        sa.CheckConstraint(
            "decided_by IS NULL OR decided_by <> submitted_by", name="ck_transfer_four_eyes"
        ),
    )
    op.create_index(
        "ix_transfer_requests_source_enrollment_id", "transfer_requests", ["source_enrollment_id"]
    )
    op.create_index(
        "uq_transfer_one_pending",
        "transfer_requests",
        ["source_enrollment_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_table(
        "enrollment_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("enrollment_id", sa.Uuid(), _fk("enrollments.id"), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("from_status", sa.String(length=20), nullable=True),
        sa.Column("to_status", sa.String(length=20), nullable=True),
        sa.Column("from_offering_term_id", sa.Uuid(), _fk("offering_terms.id"), nullable=True),
        sa.Column("to_offering_term_id", sa.Uuid(), _fk("offering_terms.id"), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("transfer_request_id", sa.Uuid(), _fk("transfer_requests.id"), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "action IN ('created', 'suspended', 'reactivated', 'closed', 'term_changed', "
            "'transferred_out', 'transferred_in', 'migrated')",
            name="ck_enrollment_history_action",
        ),
    )
    op.create_index("ix_enrollment_history_enrollment_id", "enrollment_history", ["enrollment_id"])

    # --- admin ----------------------------------------------------------------
    op.create_table(
        "admin_users",
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("granted_by", sa.Uuid(), nullable=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_by", sa.Uuid(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )
    op.create_table(
        "admin_audit_log",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("changes", JSON_TYPE, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_admin_audit_entity", "admin_audit_log", ["entity_type", "entity_id"])
    op.create_index("ix_admin_audit_actor", "admin_audit_log", ["actor_user_id"])


def downgrade() -> None:
    op.drop_index("ix_admin_audit_actor", table_name="admin_audit_log")
    op.drop_index("ix_admin_audit_entity", table_name="admin_audit_log")
    op.drop_table("admin_audit_log")
    op.drop_table("admin_users")

    op.drop_index("ix_enrollment_history_enrollment_id", table_name="enrollment_history")
    op.drop_table("enrollment_history")
    op.drop_index("uq_transfer_one_pending", table_name="transfer_requests")
    op.drop_index("ix_transfer_requests_source_enrollment_id", table_name="transfer_requests")
    op.drop_table("transfer_requests")
    with op.batch_alter_table("enrollments") as batch:
        batch.drop_index("ix_enrollments_offering_id")
        batch.drop_constraint("fk_enrollments_active_offering_term_id", type_="foreignkey")
        batch.drop_constraint("fk_enrollments_offering_id", type_="foreignkey")
        batch.drop_column("closed_at")
        batch.drop_column("active_offering_term_id")
        batch.drop_column("offering_id")

    op.drop_index(
        "ix_lesson_prerequisites_prerequisite_lesson_id", table_name="lesson_prerequisites"
    )
    op.drop_index("ix_lesson_prerequisites_lesson_id", table_name="lesson_prerequisites")
    op.drop_table("lesson_prerequisites")
    with op.batch_alter_table("lessons") as batch:
        batch.drop_index("ix_lessons_curriculum_version_id")
        batch.drop_index("ix_lessons_unit_id")
        batch.drop_constraint("uq_lesson_unit_sequence", type_="unique")
        batch.drop_constraint("fk_lessons_copied_from_lesson_id", type_="foreignkey")
        batch.drop_constraint("fk_lessons_curriculum_version_id", type_="foreignkey")
        batch.drop_constraint("fk_lessons_unit_id", type_="foreignkey")
        batch.drop_column("copied_from_lesson_id")
        batch.drop_column("sequence")
        batch.drop_column("curriculum_version_id")
        batch.drop_column("unit_id")

    op.drop_index("ix_units_offering_subject_id", table_name="units")
    op.drop_table("units")
    op.drop_index("ix_offering_subjects_offering_term_id", table_name="offering_subjects")
    op.drop_table("offering_subjects")
    with op.batch_alter_table("subjects") as batch:
        batch.drop_constraint("uq_subjects_code", type_="unique")
        batch.drop_column("code")

    op.drop_index("ix_offering_terms_offering_id", table_name="offering_terms")
    op.drop_table("offering_terms")
    op.drop_index("ix_academic_offerings_curriculum_version_id", table_name="academic_offerings")
    op.drop_table("academic_offerings")
    with op.batch_alter_table("curriculum_versions") as batch:
        batch.drop_index("ix_curriculum_versions_curriculum_id")
        batch.drop_constraint("ck_curriculum_version_status", type_="check")
        batch.drop_constraint("uq_curriculum_version_label", type_="unique")
        batch.drop_constraint("fk_curriculum_versions_copied_from_version_id", type_="foreignkey")
        batch.drop_constraint("fk_curriculum_versions_curriculum_id", type_="foreignkey")
        batch.drop_column("archived_at")
        batch.drop_column("activated_at")
        batch.drop_column("copied_from_version_id")
        batch.drop_column("status")
        batch.drop_column("curriculum_id")

    op.drop_index("ix_curricula_country_id", table_name="curricula")
    op.drop_table("curricula")
    op.drop_table("countries")
