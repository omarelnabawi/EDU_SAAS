"""Students and enrollments (002 T044, contracts/api.md §Students & enrollments).

Student search returns id, email, display_name and status only (FR-005: no
conversation data anywhere in the admin API).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from app.core.deps import admin_write_session, get_db, require_admin
from app.modules.admin.models import AdminUser
from app.modules.curriculum.models import (
    AcademicOffering,
    AcademicYear,
    CurriculumVersion,
    Grade,
    OfferingTerm,
)
from app.modules.enrollment import service
from app.modules.enrollment.models import Enrollment, EnrollmentHistory
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["admin-enrollment"])
Admin = Depends(require_admin)
Write = Depends(admin_write_session)


class StudentOut(BaseModel):
    id: uuid.UUID
    email: str | None
    display_name: str | None
    status: str


class EnrollIn(BaseModel):
    student_id: uuid.UUID
    offering_id: uuid.UUID
    active_offering_term_id: uuid.UUID


class ReasonIn(BaseModel):
    reason: str | None = None


class ChangeTermIn(BaseModel):
    offering_term_id: uuid.UUID
    reason: str


class HistoryOut(BaseModel):
    id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str | None
    from_offering_term_id: uuid.UUID | None
    to_offering_term_id: uuid.UUID | None
    actor_user_id: uuid.UUID
    reason: str | None
    transfer_request_id: uuid.UUID | None
    created_at: datetime


class EnrollmentOut(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    academic_year_id: uuid.UUID
    offering_id: uuid.UUID
    active_offering_term_id: uuid.UUID
    status: str
    closed_at: datetime | None
    created_at: datetime
    # Display labels (additive, read-only).
    academic_year_label: str | None = None
    grade_label: str | None = None
    version_label: str | None = None
    curriculum_version_id: uuid.UUID | None = None
    term_label: str | None = None
    history: list[HistoryOut] | None = None


def _history(row: EnrollmentHistory) -> HistoryOut:
    return HistoryOut(
        id=row.id,
        action=row.action,
        from_status=row.from_status,
        to_status=row.to_status,
        from_offering_term_id=row.from_offering_term_id,
        to_offering_term_id=row.to_offering_term_id,
        actor_user_id=row.actor_user_id,
        reason=row.reason,
        transfer_request_id=row.transfer_request_id,
        created_at=row.created_at,
    )


async def _out(
    session: AsyncSession, row: Enrollment, *, with_history: bool = False
) -> EnrollmentOut:
    labels = (
        await session.execute(
            select(
                AcademicYear.label,
                Grade.label,
                CurriculumVersion.version_label,
                CurriculumVersion.id,
            )
            .select_from(AcademicOffering)
            .join(AcademicYear, AcademicYear.id == AcademicOffering.academic_year_id)
            .join(Grade, Grade.id == AcademicOffering.grade_id)
            .join(CurriculumVersion, CurriculumVersion.id == AcademicOffering.curriculum_version_id)
            .where(AcademicOffering.id == row.offering_id)
        )
    ).first()
    term = await session.get(OfferingTerm, row.active_offering_term_id)
    return EnrollmentOut(
        id=row.id,
        student_id=row.student_id,
        academic_year_id=row.academic_year_id,
        offering_id=row.offering_id,
        active_offering_term_id=row.active_offering_term_id,
        status=row.status,
        closed_at=row.closed_at,
        created_at=row.created_at,
        academic_year_label=labels[0] if labels else None,
        grade_label=labels[1] if labels else None,
        version_label=labels[2] if labels else None,
        curriculum_version_id=labels[3] if labels else None,
        term_label=term.label_ar if term else None,
        history=[_history(h) for h in await service.history(session, row.id)]
        if with_history
        else None,
    )


@router.get("/students")
async def students(
    q: str = "",
    limit: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rows = await service.search_students(session, q, limit)
    return {
        "items": [
            StudentOut(id=r.id, email=r.email, display_name=r.display_name, status=r.status)
            for r in rows
        ],
        "next_cursor": None,
    }


@router.get("/students/{student_id}/enrollments")
async def student_enrollments(
    student_id: uuid.UUID, session: AsyncSession = Depends(get_db)
) -> dict:
    rows = await service.student_enrollments(session, student_id)
    return {"items": [await _out(session, r, with_history=True) for r in rows], "next_cursor": None}


@router.post("/enrollments", status_code=201, response_model=EnrollmentOut)
async def enroll(
    payload: EnrollIn, admin: AdminUser = Admin, session: AsyncSession = Write
) -> EnrollmentOut:
    row = await service.enroll(
        session,
        admin.user_id,
        student_id=payload.student_id,
        offering_id=payload.offering_id,
        active_offering_term_id=payload.active_offering_term_id,
    )
    await session.flush()
    return await _out(session, row)


@router.post("/enrollments/{enrollment_id}/suspend", response_model=EnrollmentOut)
async def suspend(
    enrollment_id: uuid.UUID,
    payload: ReasonIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> EnrollmentOut:
    row = await service.suspend(session, admin.user_id, enrollment_id, payload.reason)
    await session.flush()
    return await _out(session, row)


@router.post("/enrollments/{enrollment_id}/reactivate", response_model=EnrollmentOut)
async def reactivate(
    enrollment_id: uuid.UUID,
    payload: ReasonIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> EnrollmentOut:
    row = await service.reactivate(session, admin.user_id, enrollment_id, payload.reason)
    await session.flush()
    return await _out(session, row)


@router.post("/enrollments/{enrollment_id}/close", response_model=EnrollmentOut)
async def close(
    enrollment_id: uuid.UUID,
    payload: ReasonIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> EnrollmentOut:
    row = await service.close(session, admin.user_id, enrollment_id, payload.reason)
    await session.flush()
    return await _out(session, row)


@router.post("/enrollments/{enrollment_id}/change-term", response_model=EnrollmentOut)
async def change_term(
    enrollment_id: uuid.UUID,
    payload: ChangeTermIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> EnrollmentOut:
    row = await service.change_term(
        session, admin.user_id, enrollment_id, payload.offering_term_id, payload.reason
    )
    await session.flush()
    return await _out(session, row)


@router.get("/enrollments/{enrollment_id}/history")
async def enrollment_history(
    enrollment_id: uuid.UUID, session: AsyncSession = Depends(get_db)
) -> dict:
    return {
        "items": [_history(h) for h in await service.history(session, enrollment_id)],
        "next_cursor": None,
    }
