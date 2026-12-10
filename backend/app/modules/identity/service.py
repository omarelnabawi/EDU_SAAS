"""Identity & academic-context resolution (FR-001, FR-002, FR-024)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BadRequest, no_eligible_enrollment
from app.core.security import AuthenticatedUser
from app.core.settings import Settings
from app.modules.curriculum.models import (
    AcademicOffering,
    AcademicYear,
    Country,
    Curriculum,
    CurriculumVersion,
    Grade,
    OfferingSubject,
    OfferingTerm,
    Subject,
    Unit,
)
from app.modules.enrollment.models import Enrollment
from app.modules.identity.models import Student


@dataclass
class ResolvedContext:
    """Enrollment -> offering -> version + active offering term -> subjects -> units (R-10)."""

    enrollment: Enrollment
    academic_year: AcademicYear
    grade: Grade
    term: OfferingTerm
    curriculum_version: CurriculumVersion | None
    offering: AcademicOffering | None = None
    curriculum: Curriculum | None = None
    country: Country | None = None
    subjects: list[Subject] = field(default_factory=list)
    unit_ids: list[uuid.UUID] = field(default_factory=list)

    @property
    def subject_ids(self) -> list[uuid.UUID]:
        return [subject.id for subject in self.subjects]

    def as_payload(self) -> dict:
        return {
            "academic_year_id": str(self.academic_year.id),
            "curriculum_version_id": (
                str(self.curriculum_version.id) if self.curriculum_version else None
            ),
            "grade_id": str(self.grade.id),
            "term_id": str(self.term.id),
            "subject_id": str(self.subjects[0].id) if len(self.subjects) == 1 else None,
            "subject_ids": [str(subject.id) for subject in self.subjects],
            # Additive in 002 (contracts/api.md, compatibility section).
            "offering_id": str(self.offering.id) if self.offering else None,
            "curriculum_id": str(self.curriculum.id) if self.curriculum else None,
            "country_code": self.country.code if self.country else None,
        }

    def as_snapshot(self) -> dict:
        payload = self.as_payload()
        payload["academic_year_label"] = self.academic_year.label
        payload["grade_label"] = self.grade.label
        payload["term_label"] = self.term.label_ar
        payload["offering_term_id"] = str(self.term.id)
        payload["subject_labels"] = [subject.label for subject in self.subjects]
        payload["enrollment_id"] = str(self.enrollment.id)
        return payload


@dataclass
class ContextOutcome:
    status: str  # "resolved" | "selection_required"
    context: ResolvedContext | None
    candidates: list[ResolvedContext] = field(default_factory=list)


async def get_or_create_student(session: AsyncSession, user: AuthenticatedUser) -> Student:
    student = await session.get(Student, user.user_id)
    if student is None:
        student = Student(id=user.user_id, email=user.email, display_name=None, status="active")
        session.add(student)
        # get_db sessions never auto-commit. Persist a first-time student now,
        # otherwise read-only routes would re-create the row on every request.
        await session.commit()
    else:
        if student.status == "disabled":
            from app.core.errors import Forbidden

            raise Forbidden("student_disabled", "الحساب موقوف.")
        if user.email and student.email != user.email:
            student.email = user.email
            await session.commit()
    return student


async def _current_years(session: AsyncSession, settings: Settings) -> list[AcademicYear]:
    """The admin marks the current year (002 FR-031); there is no settings fallback (R-10)."""
    rows = (
        await session.execute(
            select(AcademicYear).where(AcademicYear.is_current.is_(True)).order_by(
                AcademicYear.starts_on.desc()
            )
        )
    ).scalars().all()
    return list(rows)


async def _build_context(
    session: AsyncSession, enrollment: Enrollment
) -> ResolvedContext:
    offering = await session.get(AcademicOffering, enrollment.offering_id)
    term = await session.get(OfferingTerm, enrollment.active_offering_term_id)
    if offering is None or term is None or term.offering_id != offering.id:  # pragma: no cover
        raise no_eligible_enrollment()
    academic_year = await session.get(AcademicYear, offering.academic_year_id)
    grade = await session.get(Grade, offering.grade_id)
    version = await session.get(CurriculumVersion, offering.curriculum_version_id)
    if academic_year is None or grade is None or version is None:  # pragma: no cover
        raise no_eligible_enrollment()
    curriculum = await session.get(Curriculum, version.curriculum_id)
    country = await session.get(Country, curriculum.country_id) if curriculum else None

    subjects = list(
        (
            await session.execute(
                select(Subject)
                .join(OfferingSubject, OfferingSubject.subject_id == Subject.id)
                .where(OfferingSubject.offering_term_id == term.id)
                .order_by(OfferingSubject.sequence, Subject.label)
            )
        ).scalars().all()
    )
    unit_ids = list(
        (
            await session.execute(
                select(Unit.id)
                .join(OfferingSubject, OfferingSubject.id == Unit.offering_subject_id)
                .where(OfferingSubject.offering_term_id == term.id)
            )
        ).scalars().all()
    )

    return ResolvedContext(
        enrollment=enrollment,
        academic_year=academic_year,
        grade=grade,
        term=term,
        curriculum_version=version,
        offering=offering,
        curriculum=curriculum,
        country=country,
        subjects=subjects,
        unit_ids=unit_ids,
    )


async def resolve_context(
    session: AsyncSession,
    student: Student,
    settings: Settings,
    *,
    enrollment_id: uuid.UUID | None = None,
) -> ContextOutcome:
    years = await _current_years(session, settings)
    if not years:
        raise no_eligible_enrollment()

    year_ids = [year.id for year in years]
    enrollments = list(
        (
            await session.execute(
                select(Enrollment).where(
                    Enrollment.student_id == student.id,
                    Enrollment.academic_year_id.in_(year_ids),
                    Enrollment.status.in_(("active", "suspended")),
                )
            )
        ).scalars().all()
    )

    if enrollment_id is not None:
        selected = next((e for e in enrollments if e.id == enrollment_id), None)
        if selected is None:
            raise BadRequest(
                "invalid_context_selection", "التسجيل المختار غير متاح لهذا الطالب."
            )
        return ContextOutcome(status="resolved", context=await _build_context(session, selected))

    if not enrollments:
        raise no_eligible_enrollment()

    # One open enrollment per academic year is a hard invariant; more than one
    # is an unexpected data condition and must never be auto-resolved.
    if len(enrollments) > 1:
        candidates = [await _build_context(session, enrollment) for enrollment in enrollments]
        return ContextOutcome(status="selection_required", context=None, candidates=candidates)

    return ContextOutcome(status="resolved", context=await _build_context(session, enrollments[0]))


async def context_for_request(
    session: AsyncSession,
    student: Student,
    settings: Settings,
    *,
    enrollment_id: uuid.UUID | None = None,
) -> ResolvedContext:
    outcome = await resolve_context(session, student, settings, enrollment_id=enrollment_id)
    if outcome.status != "resolved" or outcome.context is None:
        raise BadRequest("context_selection_required", "اختر التسجيل الدراسي أولًا.")
    return outcome.context


def academic_year_for_now(settings: Settings) -> datetime:
    """Server-side clock helper; academic year resolution never uses the client clock."""
    return datetime.now(UTC)
