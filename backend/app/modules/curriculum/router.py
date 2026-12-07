"""Lesson HTTP surface."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_student
from app.modules.curriculum.service import get_published_lesson, list_published_lessons
from app.modules.identity.models import Student
from app.modules.identity.service import context_for_request

router = APIRouter(prefix="/lessons", tags=["curriculum"])


class LessonSummary(BaseModel):
    lesson_id: str
    title: str
    subject_label: str
    lesson_version_id: str
    version_number: int
    published_at: datetime | None


class LessonDetail(LessonSummary):
    content: str
    academic_context: dict


@router.get("", response_model=list[LessonSummary])
async def list_lessons(
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> list[LessonSummary]:
    context = await context_for_request(session, student, request.app.state.settings)
    lessons = await list_published_lessons(session, context)
    return [
        LessonSummary(
            lesson_id=str(item.lesson.id),
            title=item.lesson.title,
            subject_label=item.subject_label,
            lesson_version_id=str(item.version.id),
            version_number=item.version.version_number,
            published_at=item.version.published_at,
        )
        for item in lessons
    ]


@router.get("/{lesson_id}", response_model=LessonDetail)
async def read_lesson(
    lesson_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> LessonDetail:
    context = await context_for_request(session, student, request.app.state.settings)
    item = await get_published_lesson(session, context, lesson_id)
    return LessonDetail(
        lesson_id=str(item.lesson.id),
        title=item.lesson.title,
        subject_label=item.subject_label,
        lesson_version_id=str(item.version.id),
        version_number=item.version.version_number,
        published_at=item.version.published_at,
        content=item.version.content,
        academic_context=context.as_snapshot(),
    )
