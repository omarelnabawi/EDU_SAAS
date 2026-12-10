"""Lesson read path, scoped to the caller's academic context."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import lesson_not_found, out_of_academic_context
from app.modules.curriculum.models import (
    Lesson,
    LessonVersion,
    OfferingSubject,
    Subject,
    Unit,
)
from app.modules.identity.service import ResolvedContext


@dataclass
class PublishedLesson:
    lesson: Lesson
    version: LessonVersion
    subject_label: str


def _latest_published_subquery():
    return (
        select(
            LessonVersion.lesson_id.label("lesson_id"),
            func.max(LessonVersion.version_number).label("version_number"),
        )
        .where(LessonVersion.status == "published")
        .group_by(LessonVersion.lesson_id)
        .subquery()
    )


def _published_stmt():
    latest = _latest_published_subquery()
    return (
        select(Lesson, LessonVersion, Subject.label)
        .join(LessonVersion, LessonVersion.lesson_id == Lesson.id)
        .join(
            latest,
            and_(
                latest.c.lesson_id == LessonVersion.lesson_id,
                latest.c.version_number == LessonVersion.version_number,
            ),
        )
        .join(Unit, Unit.id == Lesson.unit_id)
        .join(OfferingSubject, OfferingSubject.id == Unit.offering_subject_id)
        .join(Subject, Subject.id == OfferingSubject.subject_id)
    )


async def list_published_lessons(
    session: AsyncSession, context: ResolvedContext
) -> list[PublishedLesson]:
    if not context.unit_ids:
        return []
    rows = (
        await session.execute(
            _published_stmt()
            .where(
                Lesson.unit_id.in_(context.unit_ids),
                LessonVersion.status == "published",
            )
            # 002 T028: unit order, then lesson order inside the unit.
            .order_by(Unit.sequence, Lesson.sequence, Lesson.title)
        )
    ).all()
    return [
        PublishedLesson(lesson=lesson, version=version, subject_label=label)
        for lesson, version, label in rows
    ]


async def get_published_lesson(
    session: AsyncSession, context: ResolvedContext, lesson_id: uuid.UUID
) -> PublishedLesson:
    lesson = await session.get(Lesson, lesson_id)
    if lesson is None:
        raise lesson_not_found()
    if lesson.unit_id not in context.unit_ids:
        raise out_of_academic_context()

    row = (
        await session.execute(
            _published_stmt().where(
                Lesson.id == lesson_id, LessonVersion.status == "published"
            )
        )
    ).first()
    if row is None:
        raise lesson_not_found()
    lesson_row, version_row, label = row
    return PublishedLesson(lesson=lesson_row, version=version_row, subject_label=label)
