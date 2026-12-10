"""Transfers between curriculum versions with four-eyes approval (002 US4, T048).

submit -> pending; approve (a DIFFERENT admin) closes the source as
`transferred` and opens the target in one transaction; reject changes no
enrollment. A request is decided once (conditional UPDATE on status='pending').
"""

from __future__ import annotations

import uuid
from typing import cast

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import utcnow
from app.core.errors import (
    Conflict,
    admin_not_found,
    four_eyes_violation,
    unprocessable,
)
from app.modules.admin.audit import record_audit
from app.modules.curriculum.admin_reference import save
from app.modules.curriculum.enums import VersionStatus
from app.modules.curriculum.models import AcademicOffering, CurriculumVersion, OfferingTerm
from app.modules.enrollment.enums import (
    OPEN_STATUSES,
    EnrollmentStatus,
    HistoryAction,
    TransferStatus,
)
from app.modules.enrollment.models import Enrollment, EnrollmentHistory, TransferRequest


def _target_invalid() -> Exception:
    return unprocessable(
        "transfer_target_invalid",
        "نسخة المنهج المستهدفة غير مفعّلة أو ليس لها عرض دراسي لنفس العام والصف.",
    )


async def _target_offering(
    session: AsyncSession, source: Enrollment, version_id: uuid.UUID
) -> AcademicOffering:
    version = await session.get(CurriculumVersion, version_id)
    source_offering = await session.get(AcademicOffering, source.offering_id)
    if version is None or source_offering is None or version.status != VersionStatus.ACTIVE:
        raise _target_invalid()
    if version.id == source_offering.curriculum_version_id:
        raise _target_invalid()
    target = (
        await session.execute(
            select(AcademicOffering).where(
                AcademicOffering.curriculum_version_id == version_id,
                AcademicOffering.academic_year_id == source_offering.academic_year_id,
                AcademicOffering.grade_id == source_offering.grade_id,
            )
        )
    ).scalar_one_or_none()
    if target is None:
        raise _target_invalid()
    return target


async def submit(
    session: AsyncSession,
    actor: uuid.UUID,
    *,
    source_enrollment_id: uuid.UUID,
    target_curriculum_version_id: uuid.UUID,
    reason: str,
) -> TransferRequest:
    if not reason or not reason.strip():
        raise unprocessable("reason_required", "اكتب سبب طلب النقل.")
    source = await session.get(Enrollment, source_enrollment_id)
    if source is None:
        raise admin_not_found()
    if source.status not in {s.value for s in OPEN_STATUSES}:
        raise Conflict("invalid_enrollment_transition", "لا يمكن نقل تسجيل مغلق.")
    await _target_offering(session, source, target_curriculum_version_id)
    pending = (
        await session.execute(
            select(TransferRequest.id).where(
                TransferRequest.source_enrollment_id == source.id,
                TransferRequest.status == TransferStatus.PENDING,
            )
        )
    ).first()
    if pending is not None:
        raise Conflict("transfer_pending_exists", "يوجد طلب نقل معلّق لهذا التسجيل بالفعل.")
    row = TransferRequest(
        source_enrollment_id=source.id,
        target_curriculum_version_id=target_curriculum_version_id,
        status=TransferStatus.PENDING.value,
        submitted_by=actor,
        reason=reason.strip(),
    )
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="transfer.submit",
        entity_type="transfer_request",
        entity_id=row.id,
        changes={
            "source_enrollment_id": source.id,
            "target_curriculum_version_id": target_curriculum_version_id,
        },
    )
    return row


async def _claim(
    session: AsyncSession,
    request_id: uuid.UUID,
    decider: uuid.UUID,
    status: TransferStatus,
    decision_reason: str | None,
) -> TransferRequest:
    row = await session.get(TransferRequest, request_id)
    if row is None:
        raise admin_not_found()
    if row.submitted_by == decider:
        raise four_eyes_violation()
    claimed = await session.execute(
        update(TransferRequest)
        .where(TransferRequest.id == request_id, TransferRequest.status == TransferStatus.PENDING)
        .values(
            status=status.value,
            decided_by=decider,
            decided_at=utcnow(),
            decision_reason=decision_reason,
        )
        .execution_options(synchronize_session=False)
    )
    if cast(CursorResult, claimed).rowcount != 1:
        raise Conflict("request_not_pending", "تم البت في هذا الطلب من قبل.")
    await session.refresh(row)
    return row


async def approve(
    session: AsyncSession,
    decider: uuid.UUID,
    request_id: uuid.UUID,
    *,
    target_offering_term_id: uuid.UUID,
    decision_reason: str | None,
) -> tuple[TransferRequest, Enrollment, Enrollment]:
    # Lock the request first so a second approver waits, then sees it decided.
    request = (
        await session.execute(
            select(TransferRequest).where(TransferRequest.id == request_id).with_for_update()
        )
    ).scalar_one_or_none()
    if request is None:
        raise admin_not_found()
    if request.submitted_by == decider:
        raise four_eyes_violation()
    if request.status != TransferStatus.PENDING:
        raise Conflict("request_not_pending", "تم البت في هذا الطلب من قبل.")
    source = (
        await session.execute(
            select(Enrollment)
            .where(Enrollment.id == request.source_enrollment_id)
            .with_for_update()
        )
    ).scalar_one()
    if source.status not in {s.value for s in OPEN_STATUSES}:
        raise Conflict("invalid_enrollment_transition", "التسجيل الأصلي لم يعد مفتوحًا.")
    target_offering = await _target_offering(session, source, request.target_curriculum_version_id)
    term = await session.get(OfferingTerm, target_offering_term_id)
    if term is None or term.offering_id != target_offering.id:
        raise unprocessable("term_not_in_offering", "الفصل الدراسي لا يتبع العرض الدراسي المستهدف.")

    request = await _claim(
        session,
        request_id,
        decider,
        TransferStatus.APPROVED,
        (decision_reason or "").strip() or None,
    )

    before_status, before_term = source.status, source.active_offering_term_id
    source.status = EnrollmentStatus.TRANSFERRED.value
    source.closed_at = utcnow()
    await save(session)  # the partial unique index frees the slot before the target opens
    target = Enrollment(
        student_id=source.student_id,
        academic_year_id=source.academic_year_id,
        offering_id=target_offering.id,
        active_offering_term_id=term.id,
        status=EnrollmentStatus.ACTIVE.value,
    )
    session.add(target)
    await save(session)
    session.add_all(
        [
            EnrollmentHistory(
                enrollment_id=source.id,
                action=HistoryAction.TRANSFERRED_OUT.value,
                from_status=before_status,
                to_status=source.status,
                from_offering_term_id=before_term,
                to_offering_term_id=before_term,
                actor_user_id=decider,
                reason=request.reason,
                transfer_request_id=request.id,
            ),
            EnrollmentHistory(
                enrollment_id=target.id,
                action=HistoryAction.TRANSFERRED_IN.value,
                from_status=None,
                to_status=target.status,
                to_offering_term_id=term.id,
                actor_user_id=decider,
                reason=request.reason,
                transfer_request_id=request.id,
            ),
        ]
    )
    request.target_offering_id = target_offering.id
    request.target_offering_term_id = term.id
    request.target_enrollment_id = target.id
    await save(session)
    await record_audit(
        session,
        actor_user_id=decider,
        action="transfer.approve",
        entity_type="transfer_request",
        entity_id=request.id,
        changes={"source_enrollment_id": source.id, "target_enrollment_id": target.id},
    )
    return request, source, target


async def reject(
    session: AsyncSession, decider: uuid.UUID, request_id: uuid.UUID, decision_reason: str
) -> TransferRequest:
    if not decision_reason or not decision_reason.strip():
        raise unprocessable("reason_required", "اكتب سبب الرفض.")
    row = await _claim(
        session, request_id, decider, TransferStatus.REJECTED, decision_reason.strip()
    )
    await record_audit(
        session,
        actor_user_id=decider,
        action="transfer.reject",
        entity_type="transfer_request",
        entity_id=row.id,
        changes={"decision_reason": row.decision_reason},
    )
    return row


async def list_requests(session: AsyncSession, status: str | None) -> list[TransferRequest]:
    query = select(TransferRequest).order_by(TransferRequest.created_at.desc())
    if status:
        query = query.where(TransferRequest.status == status)
    return list((await session.execute(query)).scalars())
