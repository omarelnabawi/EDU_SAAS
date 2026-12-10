"""Enrollment module models (002): enrollments, append-only history, transfers."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.modules.identity.models import Student


class Enrollment(Base, TimestampMixin):
    __tablename__ = "enrollments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False
    )
    grade_id: Mapped[uuid.UUID | None] = mapped_column(  # deprecated (002 R-1)
        Uuid, ForeignKey("grades.id", ondelete="RESTRICT"), nullable=True
    )
    term_id: Mapped[uuid.UUID | None] = mapped_column(  # deprecated (002 R-1)
        Uuid, ForeignKey("terms.id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    offering_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("academic_offerings.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    active_offering_term_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("offering_terms.id", ondelete="RESTRICT"), nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    student: Mapped[Student] = relationship(back_populates="enrollments")

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'suspended', 'closed', 'transferred')",
            name="ck_enrollments_status",
        ),
        # One OPEN enrollment per student and year (002 R-3); closed/transferred ones
        # do not count, so a transfer can close the source and open the target.
        Index(
            "uq_one_open_enrollment_per_student_year",
            "student_id",
            "academic_year_id",
            unique=True,
            postgresql_where=text("status IN ('active', 'suspended')"),
            sqlite_where=text("status IN ('active', 'suspended')"),
        ),
    )


class TransferRequest(Base, TimestampMixin):
    __tablename__ = "transfer_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_enrollment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("enrollments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    target_curriculum_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("curriculum_versions.id", ondelete="RESTRICT"), nullable=False
    )
    target_offering_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("academic_offerings.id", ondelete="RESTRICT"), nullable=True
    )
    target_offering_term_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("offering_terms.id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    submitted_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    target_enrollment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("enrollments.id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="ck_transfer_status"
        ),
        CheckConstraint(
            "decided_by IS NULL OR decided_by <> submitted_by", name="ck_transfer_four_eyes"
        ),
        Index(
            "uq_transfer_one_pending",
            "source_enrollment_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )


class EnrollmentHistory(Base, TimestampMixin):
    """Append-only: one row per enrollment change, written in the same transaction."""

    __tablename__ = "enrollment_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("enrollments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    from_offering_term_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("offering_terms.id", ondelete="RESTRICT"), nullable=True
    )
    to_offering_term_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("offering_terms.id", ondelete="RESTRICT"), nullable=True
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    transfer_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("transfer_requests.id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "action IN ('created', 'suspended', 'reactivated', 'closed', 'term_changed', "
            "'transferred_out', 'transferred_in', 'migrated')",
            name="ck_enrollment_history_action",
        ),
    )
