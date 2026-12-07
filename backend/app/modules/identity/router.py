"""Identity HTTP surface: academic context resolution."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_student
from app.core.errors import BadRequest
from app.core.security import AuthenticatedUser, current_user
from app.modules.identity.models import Student
from app.modules.identity.service import resolve_context

router = APIRouter(prefix="/me", tags=["identity"])


class ContextSelection(BaseModel):
    enrollment_id: uuid.UUID


class EnrollmentCandidate(BaseModel):
    enrollment_id: str
    academic_context: dict


class ContextResponse(BaseModel):
    student_id: str
    academic_context: dict | None = None
    enrollment_status: str | None = None
    context_selection_required: bool = False
    candidates: list[EnrollmentCandidate] = []


@router.get("/context", response_model=ContextResponse)
async def get_context(
    request: Request,
    enrollment_id: uuid.UUID | None = None,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
    user: AuthenticatedUser = Depends(current_user),
) -> ContextResponse:
    settings = request.app.state.settings
    outcome = await resolve_context(
        session, student, settings, enrollment_id=enrollment_id
    )
    if outcome.status == "selection_required":
        return ContextResponse(
            student_id=str(student.id),
            context_selection_required=True,
            candidates=[
                EnrollmentCandidate(
                    enrollment_id=str(candidate.enrollment.id),
                    academic_context=candidate.as_payload(),
                )
                for candidate in outcome.candidates
            ],
        )
    context = outcome.context
    assert context is not None
    return ContextResponse(
        student_id=str(student.id),
        academic_context=context.as_payload(),
        enrollment_status=context.enrollment.status,
        context_selection_required=False,
    )


@router.post("/context/select", response_model=ContextResponse)
async def select_context(
    payload: ContextSelection,
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> ContextResponse:
    settings = request.app.state.settings
    outcome = await resolve_context(
        session, student, settings, enrollment_id=payload.enrollment_id
    )
    if outcome.status != "resolved" or outcome.context is None:  # pragma: no cover - guarded
        raise BadRequest("invalid_context_selection", "التسجيل المختار غير صالح.")
    context = outcome.context
    return ContextResponse(
        student_id=str(student.id),
        academic_context=context.as_payload(),
        enrollment_status=context.enrollment.status,
        context_selection_required=False,
    )
