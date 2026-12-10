"""Identity module: students (enrollments live in `modules/enrollment` since 002)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin

if TYPE_CHECKING:
    # Enrollment moved to the enrollment module in 002 (T010).
    from app.modules.enrollment.models import Enrollment


class Student(Base, TimestampMixin):
    __tablename__ = "students"

    # Equals the Supabase Auth user id; never accepted from the client body.
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")

    enrollments: Mapped[list[Enrollment]] = relationship(back_populates="student")

    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended', 'disabled')", name="ck_students_status"),
    )
