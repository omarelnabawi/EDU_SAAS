"""Governed enrollment lifecycle (002 US3, T043; FR-015..FR-019).

Every change writes exactly one `enrollment_history` row and one audit row in
the same transaction. Transitions follow data-model.md:

    (new) -> active;  active <-> suspended;  active|suspended -> closed
    closed / transferred are terminal (transfer is only via an approved request).
"""

from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import utcnow
from app.core.errors import (
    ApiError,
    Conflict,
    admin_not_found,
    enrollment_conflict,
    unprocessable,
)
from app.modules.admin.audit import record_audit
from app.modules.curriculum.admin_reference import save
from app.modules.curriculum.enums import VersionStatus
from app.modules.curriculum.models import (
    AcademicOffering,
    Country,
    Curriculum,
    CurriculumVersion,
    OfferingTerm,
)
from app.modules.enrollment.enums import OPEN_STATUSES, EnrollmentStatus, HistoryAction
from app.modules.enrollment.models import Enrollment, EnrollmentHistory
from app.modules.identity.models import Student


def invalid_transition() -> ApiError:
    return Conflict("invalid_enrollment_transition", "هذا التغيير غير مسموح لحالة التسجيل الحالية.")


def _require_reason(reason: str | None) -> str:
    if not reason or not reason.strip():
        raise unprocessable("reason_required", "اكتب سبب هذا الإجراء.")
    return reason.strip()


async def _history(
    session: AsyncSession,
    enrollment: Enrollment,
    actor: uuid.UUID,
    action: HistoryAction,
    *,
    from_status: str | None,
    from_term: uuid.UUID | None,
    reason: str | None,
    transfer_request_id: uuid.UUID | None = None,
) -> None:
    session.add(
        EnrollmentHistory(
            enrollment_id=enrollment.id,
            action=action.value,
            from_status=from_status,
            to_status=enrollment.status,
            from_offering_term_id=from_term,
            to_offering_term_id=enrollment.active_offering_term_id,
            actor_user_id=actor,
            reason=reason,
            transfer_request_id=transfer_request_id,
        )
    )
    await record_audit(
        session,
        actor_user_id=actor,
        action=f"enrollment.{action.value}",
        entity_type="enrollment",
        entity_id=enrollment.id,
        changes={"from_status": from_status, "to_status": enrollment.status, "reason": reason},
    )


async def _locked(session: AsyncSession, enrollment_id: uuid.UUID) -> Enrollment:
    row = (
        await session.execute(
            select(Enrollment).where(Enrollment.id == enrollment_id).with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise admin_not_found()
    return row


async def _term_in_offering(
    session: AsyncSession, term_id: uuid.UUID, offering_id: uuid.UUID
) -> OfferingTerm:
    term = await session.get(OfferingTerm, term_id)
    if term is None or term.offering_id != offering_id:
        raise unprocessable("term_not_in_offering", "الفصل الدراسي لا يتبع هذا العرض الدراسي.")
    return term


async def enroll(
    session: AsyncSession,
    actor: uuid.UUID,
    *,
    student_id: uuid.UUID,
    offering_id: uuid.UUID,
    active_offering_term_id: uuid.UUID,
) -> Enrollment:
    if await session.get(Student, student_id) is None:
        raise admin_not_found()
    offering = await session.get(AcademicOffering, offering_id)
    if offering is None:
        raise admin_not_found()
    version = await session.get(CurriculumVersion, offering.curriculum_version_id)
    if version is None or version.status != VersionStatus.ACTIVE:
        raise unprocessable("version_not_active", "لا يمكن التسجيل في نسخة منهج غير مفعّلة.")
    curriculum = await session.get(Curriculum, version.curriculum_id)
    country = await session.get(Country, curriculum.country_id) if curriculum else None
    if (
        offering.is_archived
        or (curriculum and curriculum.is_archived)
        or (country and country.is_archived)
    ):
        # FR-013: archived items are kept for history but closed to new enrollments.
        raise unprocessable("archived_target", "لا يمكن التسجيل في عنصر مؤرشف.")
    await _term_in_offering(session, active_offering_term_id, offering_id)
    row = Enrollment(
        student_id=student_id,
        academic_year_id=offering.academic_year_id,
        offering_id=offering_id,
        active_offering_term_id=active_offering_term_id,
        status=EnrollmentStatus.ACTIVE.value,
    )
    session.add(row)
    await save(session)  # partial unique index -> 409 enrollment_conflict
    await _history(
        session, row, actor, HistoryAction.CREATED, from_status=None, from_term=None, reason=None
    )
    return row


async def suspend(
    session: AsyncSession, actor: uuid.UUID, enrollment_id: uuid.UUID, reason: str | None
) -> Enrollment:
    text = _require_reason(reason)
    row = await _locked(session, enrollment_id)
    if row.status != EnrollmentStatus.ACTIVE:
        raise invalid_transition()
    before = row.status
    row.status = EnrollmentStatus.SUSPENDED.value
    await _history(
        session,
        row,
        actor,
        HistoryAction.SUSPENDED,
        from_status=before,
        from_term=row.active_offering_term_id,
        reason=text,
    )
    return row


async def reactivate(
    session: AsyncSession, actor: uuid.UUID, enrollment_id: uuid.UUID, reason: str | None
) -> Enrollment:
    row = await _locked(session, enrollment_id)
    if row.status != EnrollmentStatus.SUSPENDED:
        raise invalid_transition()
    other = (
        await session.execute(
            select(Enrollment.id).where(
                Enrollment.student_id == row.student_id,
                Enrollment.academic_year_id == row.academic_year_id,
                Enrollment.id != row.id,
                Enrollment.status.in_([s.value for s in OPEN_STATUSES]),
            )
        )
    ).first()
    if other is not None:
        raise enrollment_conflict()
    row.status = EnrollmentStatus.ACTIVE.value
    await _history(
        session,
        row,
        actor,
        HistoryAction.REACTIVATED,
        from_status="suspended",
        from_term=row.active_offering_term_id,
        reason=(reason or "").strip() or None,
    )
    return row


async def close(
    session: AsyncSession, actor: uuid.UUID, enrollment_id: uuid.UUID, reason: str | None
) -> Enrollment:
    text = _require_reason(reason)
    row = await _locked(session, enrollment_id)
    if row.status not in {s.value for s in OPEN_STATUSES}:
        raise invalid_transition()
    before = row.status
    row.status = EnrollmentStatus.CLOSED.value
    row.closed_at = utcnow()
    await _history(
        session,
        row,
        actor,
        HistoryAction.CLOSED,
        from_status=before,
        from_term=row.active_offering_term_id,
        reason=text,
    )
    return row


async def change_term(
    session: AsyncSession,
    actor: uuid.UUID,
    enrollment_id: uuid.UUID,
    offering_term_id: uuid.UUID,
    reason: str | None,
) -> Enrollment:
    text = _require_reason(reason)
    row = await _locked(session, enrollment_id)
    if row.status not in {s.value for s in OPEN_STATUSES}:
        raise invalid_transition()
    await _term_in_offering(session, offering_term_id, row.offering_id)
    before = row.active_offering_term_id
    row.active_offering_term_id = offering_term_id
    await _history(
        session,
        row,
        actor,
        HistoryAction.TERM_CHANGED,
        from_status=row.status,
        from_term=before,
        reason=text,
    )
    return row


async def search_students(session: AsyncSession, query: str, limit: int) -> list[Student]:
    statement = select(Student).order_by(Student.email).limit(limit)
    if query.strip():
        like = f"%{query.strip().lower()}%"
        statement = statement.where(
            or_(Student.email.ilike(like), Student.display_name.ilike(like))
        )
    return list((await session.execute(statement)).scalars())


async def student_enrollments(session: AsyncSession, student_id: uuid.UUID) -> list[Enrollment]:
    if await session.get(Student, student_id) is None:
        raise admin_not_found()
    return list(
        (
            await session.execute(
                select(Enrollment)
                .where(Enrollment.student_id == student_id)
                .order_by(Enrollment.created_at.desc())
            )
        ).scalars()
    )


async def history(session: AsyncSession, enrollment_id: uuid.UUID) -> list[EnrollmentHistory]:
    if await session.get(Enrollment, enrollment_id) is None:
        raise admin_not_found()
    return list(
        (
            await session.execute(
                select(EnrollmentHistory)
                .where(EnrollmentHistory.enrollment_id == enrollment_id)
                .order_by(EnrollmentHistory.created_at, EnrollmentHistory.id)
            )
        ).scalars()
    )
