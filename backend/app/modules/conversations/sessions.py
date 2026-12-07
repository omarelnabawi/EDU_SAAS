"""Conversation session lifecycle (FR-021, FR-022)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import aware, utcnow
from app.modules.conversations.models import (
    Conversation,
    ConversationSession,
    LearningProfile,
)


def session_deadline(session_row: ConversationSession, timeout_minutes: int) -> datetime:
    return aware(session_row.last_activity_at) + timedelta(minutes=timeout_minutes)


async def latest_session(
    session: AsyncSession, conversation_id
) -> ConversationSession | None:
    return (
        await session.execute(
            select(ConversationSession)
            .where(ConversationSession.conversation_id == conversation_id)
            .order_by(ConversationSession.started_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def write_learning_profile(
    session: AsyncSession,
    *,
    conversation: Conversation,
    session_row: ConversationSession,
    lesson_title: str,
    student_id,
) -> bool:
    """Write the profile exactly once per ended session (FR-021)."""
    if session_row.profile_written:
        return False

    profile = await session.get(LearningProfile, student_id)
    payload = dict(profile.profile_json) if profile and profile.profile_json else {}
    payload["sessions_completed"] = int(payload.get("sessions_completed", 0)) + 1
    payload["last_lesson_title"] = lesson_title
    payload["total_exchanges"] = conversation.exchange_count
    payload["last_session_at"] = utcnow().isoformat()

    if profile is None:
        profile = LearningProfile(
            student_id=student_id,
            profile_json=payload,
            last_session_id=session_row.id,
            last_updated_at=utcnow(),
        )
        session.add(profile)
    else:
        profile.profile_json = payload
        profile.last_session_id = session_row.id
        profile.last_updated_at = utcnow()

    session_row.profile_written = True
    return True


async def close_session(
    session: AsyncSession,
    *,
    session_row: ConversationSession,
    reason: str,
    conversation: Conversation,
    lesson_title: str,
) -> None:
    session_row.ended_at = utcnow()
    session_row.end_reason = reason
    await write_learning_profile(
        session,
        conversation=conversation,
        session_row=session_row,
        lesson_title=lesson_title,
        student_id=conversation.student_id,
    )


async def ensure_session(
    session: AsyncSession,
    *,
    conversation: Conversation,
    timeout_minutes: int,
    lesson_title: str,
) -> tuple[ConversationSession, bool]:
    """Return (active session, expired_flag).

    If the previous session timed out, it is closed, the profile is written
    exactly once, and a fresh session is created. The caller must surface a
    `session_expired` conflict so the client reloads resume context.
    """
    current = await latest_session(session, conversation.id)
    now = utcnow()

    if current is not None and current.ended_at is None:
        if now <= session_deadline(current, timeout_minutes):
            return current, False
        await close_session(
            session,
            session_row=current,
            reason="inactivity",
            conversation=conversation,
            lesson_title=lesson_title,
        )
        fresh = ConversationSession(
            conversation_id=conversation.id,
            started_at=now,
            last_activity_at=now,
        )
        session.add(fresh)
        return fresh, True

    fresh = ConversationSession(
        conversation_id=conversation.id,
        started_at=now,
        last_activity_at=now,
    )
    session.add(fresh)
    await session.flush()
    return fresh, False
