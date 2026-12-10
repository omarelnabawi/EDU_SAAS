"""Conversation use-cases: create, list, resume, read, and exchange."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import aware, utcnow
from app.core.errors import (
    ApiError,
    BadRequest,
    conversation_not_found,
    message_too_large,
    not_conversation_owner,
    session_expired,
)
from app.core.settings import Settings
from app.modules.conversations import memory, sessions
from app.modules.conversations.models import Conversation, ConversationSession, Message
from app.modules.curriculum.models import Lesson, LessonVersion
from app.modules.curriculum.service import PublishedLesson
from app.modules.identity.models import Student
from app.modules.identity.service import ResolvedContext
from app.modules.tutor.prompts import build_resume_context, build_system_prompt
from app.modules.tutor.provider import TutorProvider

MAX_MESSAGE_CHARS = 2000
DEFAULT_PAGE_SIZE = 50


@dataclass
class LessonInfo:
    lesson: Lesson
    version: LessonVersion


async def _lesson_info(session: AsyncSession, conversation: Conversation) -> LessonInfo:
    version = await session.get(LessonVersion, conversation.lesson_version_id)
    if version is None:  # pragma: no cover - integrity
        raise conversation_not_found()
    lesson = await session.get(Lesson, version.lesson_id)
    if lesson is None:  # pragma: no cover - integrity
        raise conversation_not_found()
    return LessonInfo(lesson=lesson, version=version)


async def create_conversation(
    session: AsyncSession,
    *,
    student: Student,
    context: ResolvedContext,
    item: PublishedLesson,
) -> Conversation:
    conversation = Conversation(
        student_id=student.id,
        lesson_version_id=item.version.id,
        academic_context_snapshot=context.as_snapshot(),
        status="open",
        exchange_count=0,
    )
    session.add(conversation)
    await session.flush()
    now = utcnow()
    session.add(
        ConversationSession(
            conversation_id=conversation.id, started_at=now, last_activity_at=now
        )
    )
    await session.flush()
    return conversation


async def list_for_lesson(
    session: AsyncSession, *, student: Student, lesson_id: uuid.UUID
) -> list[Conversation]:
    return list(
        (
            await session.execute(
                select(Conversation)
                .join(LessonVersion, LessonVersion.id == Conversation.lesson_version_id)
                .where(Conversation.student_id == student.id, LessonVersion.lesson_id == lesson_id)
                .order_by(desc(Conversation.last_activity_at))
            )
        )
        .scalars()
        .all()
    )


async def get_owned(
    session: AsyncSession, *, student: Student, conversation_id: uuid.UUID
) -> Conversation:
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        raise conversation_not_found()
    if conversation.student_id != student.id:
        raise not_conversation_owner()
    return conversation


async def resume_payload(
    session: AsyncSession, *, conversation: Conversation, settings: Settings
) -> dict:
    info = await _lesson_info(session, conversation)
    summary = await memory.get_summary(session, conversation.id)
    window = await memory.recent_window(
        session,
        conversation.id,
        minimum=settings.recent_message_window_min,
        maximum=settings.recent_message_window_max,
    )
    current = await sessions.latest_session(session, conversation.id)
    now = utcnow()
    active = current is not None and current.ended_at is None
    expires_at = None
    if active and current is not None:
        expires_at = sessions.session_deadline(current, settings.session_inactivity_minutes)

    return {
        "conversation_id": str(conversation.id),
        "lesson": {
            "lesson_id": str(info.lesson.id),
            "title": info.lesson.title,
            "lesson_version_id": str(info.version.id),
            "version_number": info.version.version_number,
        },
        "academic_context_snapshot": conversation.academic_context_snapshot,
        "rolling_summary": (
            {
                "text": summary.summary_text,
                "covered_through_sequence": summary.covered_through_sequence,
            }
            if summary
            else None
        ),
        "recent_messages": [
            {
                "sequence": message.sequence,
                "role": message.role,
                "content": message.content,
                "grounding": message.grounding,
            }
            for message in window
        ],
        "session": {
            "active": bool(active and expires_at and aware(expires_at) > now),
            "expires_at": expires_at.isoformat() if expires_at else None,
        },
    }


async def page_messages(
    session: AsyncSession,
    *,
    conversation: Conversation,
    after_sequence: int = 0,
    limit: int = DEFAULT_PAGE_SIZE,
) -> tuple[list[Message], int | None]:
    rows = list(
        (
            await session.execute(
                select(Message)
                .where(
                    Message.conversation_id == conversation.id,
                    Message.sequence > after_sequence,
                )
                .order_by(Message.sequence)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    next_sequence = None
    if rows and len(rows) == limit:
        count_after = (
            await session.execute(
                select(func.count(Message.id)).where(
                    Message.conversation_id == conversation.id,
                    Message.sequence > rows[-1].sequence,
                )
            )
        ).scalar_one()
        if count_after:
            next_sequence = rows[-1].sequence
    return rows, next_sequence


async def post_message(
    session: AsyncSession,
    *,
    conversation: Conversation,
    student: Student,
    settings: Settings,
    provider: TutorProvider,
    question: str,
) -> dict:
    cleaned = question.strip()
    if not cleaned:
        raise BadRequest("empty_message", "لا يمكن إرسال رسالة فارغة.")
    if len(cleaned) > MAX_MESSAGE_CHARS:
        raise message_too_large()

    info = await _lesson_info(session, conversation)
    session_row, expired = await sessions.ensure_session(
        session,
        conversation=conversation,
        timeout_minutes=settings.session_inactivity_minutes,
        lesson_title=info.lesson.title,
    )
    if expired:
        await session.commit()
        raise session_expired()

    summary = await memory.get_summary(session, conversation.id)
    window = await memory.unsummarized_window(
        session,
        conversation.id,
        covered_through=summary.covered_through_sequence if summary else 0,
        keep_at_least=settings.recent_message_window_min,
    )
    provider_messages = build_resume_context(
        summary=summary.summary_text if summary else None,
        recent_messages=[{"role": m.role, "content": m.content} for m in window],
        question=cleaned,
    )

    try:
        reply = await provider.reply(
            system_prompt=build_system_prompt(
                lesson_title=info.lesson.title, lesson_content=info.version.content
            ),
            messages=provider_messages,
            lesson_content=info.version.content,
            lesson_title=info.lesson.title,
            question=cleaned,
        )
    except Exception as exc:  # noqa: BLE001 - provider failure must not persist partial data
        raise ApiError(502, "tutor_unavailable", "تعذّر الحصول على رد الآن. أعد المحاولة.") from exc

    last_sequence = (
        await session.execute(
            select(func.coalesce(func.max(Message.sequence), 0)).where(
                Message.conversation_id == conversation.id
            )
        )
    ).scalar_one()

    student_message = Message(
        conversation_id=conversation.id,
        sequence=last_sequence + 1,
        role="student",
        content=cleaned,
    )
    tutor_message = Message(
        conversation_id=conversation.id,
        sequence=last_sequence + 2,
        role="tutor",
        content=reply.text,
        grounding=reply.grounding,
    )
    session.add_all([student_message, tutor_message])

    conversation.exchange_count += 1
    conversation.last_activity_at = utcnow()
    conversation.status = "open"
    session_row.last_activity_at = utcnow()

    await session.flush()

    summary_refreshed = await memory.refresh_summary_if_due(
        session,
        conversation=conversation,
        provider=provider,
        lesson_title=info.lesson.title,
        interval=settings.rolling_summary_interval,
    )
    await session.commit()

    return {
        "student_message": {
            "sequence": student_message.sequence,
            "role": "student",
            "content": student_message.content,
            "grounding": None,
        },
        "tutor_message": {
            "sequence": tutor_message.sequence,
            "role": "tutor",
            "content": tutor_message.content,
            "grounding": tutor_message.grounding,
        },
        "exchange_count": conversation.exchange_count,
        "summary_refreshed": summary_refreshed,
    }
