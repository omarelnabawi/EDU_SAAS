"""Curriculum module: academic structure and immutable lesson versions."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin


class AcademicYear(Base, TimestampMixin):
    __tablename__ = "academic_years"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("ends_on > starts_on", name="ck_academic_year_dates"),
        # At most one current year (002 FR-031); partial so only `true` rows count.
        Index(
            "uq_single_current_academic_year",
            "is_current",
            unique=True,
            postgresql_where=text("is_current"),
            sqlite_where=text("is_current"),
        ),
    )


class Grade(Base, TimestampMixin):
    __tablename__ = "grades"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="preparatory")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Term(Base, TimestampMixin):
    __tablename__ = "terms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    grade_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("grades.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "academic_year_id", "grade_id", "label", name="uq_term_year_grade_label"
        ),
        CheckConstraint("ends_on > starts_on", name="ck_term_dates"),
    )


class Country(Base, TimestampMixin):
    __tablename__ = "countries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(8), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(120), nullable=False)
    is_archived: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())

    __table_args__ = (UniqueConstraint("code", name="uq_countries_code"),)


class Curriculum(Base, TimestampMixin):
    __tablename__ = "curricula"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    country_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("countries.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name_ar: Mapped[str] = mapped_column(String(160), nullable=False)
    is_archived: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())

    __table_args__ = (
        UniqueConstraint("country_id", "name_ar", name="uq_curricula_country_name"),
    )


class CurriculumVersion(Base, TimestampMixin):
    __tablename__ = "curriculum_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    country: Mapped[str | None] = mapped_column(  # deprecated (002 R-1)
        String(80), nullable=True, default="EG"
    )
    curriculum_name: Mapped[str | None] = mapped_column(  # deprecated (002 R-1)
        String(160), nullable=True
    )
    version_label: Mapped[str] = mapped_column(String(80), nullable=False)
    academic_year_id: Mapped[uuid.UUID | None] = mapped_column(  # deprecated (002 R-1)
        Uuid, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    curriculum_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curricula.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft"
    )
    copied_from_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("curriculum_versions.id", ondelete="RESTRICT"), nullable=True
    )
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "country",
            "curriculum_name",
            "version_label",
            "academic_year_id",
            name="uq_curriculum_version",
        ),
        UniqueConstraint("curriculum_id", "version_label", name="uq_curriculum_version_label"),
        CheckConstraint(
            "status IN ('draft', 'active', 'archived')", name="ck_curriculum_version_status"
        ),
    )


class AcademicOffering(Base, TimestampMixin):
    """Academic year + grade + curriculum version (brief §4.2)."""

    __tablename__ = "academic_offerings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False
    )
    grade_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("grades.id", ondelete="RESTRICT"), nullable=False
    )
    curriculum_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_versions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    is_archived: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())

    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "grade_id",
            "curriculum_version_id",
            name="uq_offering_year_grade_version",
        ),
    )


class OfferingTerm(Base, TimestampMixin):
    __tablename__ = "offering_terms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    offering_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("academic_offerings.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    label_ar: Mapped[str] = mapped_column(String(80), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    legacy_term_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("terms.id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("offering_id", "sequence", name="uq_offering_term_sequence"),
        CheckConstraint("ends_on > starts_on", name="ck_offering_term_dates"),
    )


class Subject(Base, TimestampMixin):
    __tablename__ = "subjects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Subjects are global since 002; these two are deprecated (002 R-1).
    grade_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("grades.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    curriculum_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("curriculum_versions.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str | None] = mapped_column(String(40), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "grade_id", "curriculum_version_id", "label", name="uq_subject_context"
        ),
        UniqueConstraint("code", name="uq_subjects_code"),
    )


class OfferingSubject(Base, TimestampMixin):
    __tablename__ = "offering_subjects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    offering_term_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("offering_terms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("offering_term_id", "subject_id", name="uq_offering_subject"),
    )


class Unit(Base, TimestampMixin):
    __tablename__ = "units"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    offering_subject_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("offering_subjects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    title_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("offering_subject_id", "sequence", name="uq_unit_sequence"),
    )


class SourceDocument(Base, TimestampMixin):
    __tablename__ = "source_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    approved_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'archived')", name="ck_source_document_status"
        ),
    )


class Lesson(Base, TimestampMixin):
    __tablename__ = "lessons"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(  # deprecated (002 R-1)
        Uuid, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("units.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    # Denormalized for version-scoped rules (002 R-6); must equal the unit's version.
    curriculum_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_versions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    copied_from_lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("lessons.id", ondelete="RESTRICT"), nullable=True
    )

    versions: Mapped[list[LessonVersion]] = relationship(back_populates="lesson")

    __table_args__ = (
        UniqueConstraint("unit_id", "sequence", name="uq_lesson_unit_sequence"),
        UniqueConstraint("curriculum_version_id", "slug", name="uq_lesson_version_slug"),
    )


class LessonPrerequisite(Base, TimestampMixin):
    __tablename__ = "lesson_prerequisites"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lessons.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    prerequisite_lesson_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lessons.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="required")
    curriculum_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_versions.id", ondelete="RESTRICT"), nullable=False
    )

    __table_args__ = (
        CheckConstraint("lesson_id <> prerequisite_lesson_id", name="ck_prerequisite_not_self"),
        CheckConstraint(
            "kind IN ('required', 'recommended', 'related')", name="ck_prerequisite_kind"
        ),
        UniqueConstraint("lesson_id", "prerequisite_lesson_id", name="uq_lesson_prerequisite"),
    )


class LessonVersion(Base, TimestampMixin):
    """Immutable once approved/published. New content = new version row."""

    __tablename__ = "lesson_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lessons.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("source_documents.id", ondelete="RESTRICT"), nullable=True
    )
    approved_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lesson: Mapped[Lesson] = relationship(back_populates="versions")

    __table_args__ = (
        UniqueConstraint("lesson_id", "version_number", name="uq_lesson_version_number"),
        CheckConstraint(
            "status IN ('draft', 'approved', 'published', 'archived')",
            name="ck_lesson_version_status",
        ),
        CheckConstraint("version_number > 0", name="ck_lesson_version_positive"),
    )
