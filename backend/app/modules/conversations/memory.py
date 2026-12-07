"""Conversation memory: rolling summary and recent-message window (FR-019/020/023)."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.conversations.models import Conversation, Message, RollingSummary
from app.modules.tutor.provider import TutorProvider


async def get_summary(session: AsyncSession, conversation_id) -> RollingSummary | None:
    return (
        await session.execute(
            select(RollingSummary).where(RollingSummary.conversation_id == conversation_id)
        )
    ).scalar_one_or_none()


async def recent_window(
    session: AsyncSession, conversation_id, *, minimum: int, maximum: int
) -> list[Message]:
    limit = max(minimum, maximum)
    rows = list(
        (
            await session.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(desc(Message.sequence))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    rows.reverse()
    return rows


async def refresh_summary_if_due(
    session: AsyncSession,
    *,
    conversation: Conversation,
    provider: TutorProvider,
    lesson_title: str,
    interval: int,
) -> bool:
    """Regenerate the rolling summary every `interval` exchanges (FR-020)."""
    if interval <= 0 or conversation.exchange_count == 0:
        return False
    if conversation.exchange_count % interval != 0:
        return False

    slice_rows = list(
        (
            await session.execute(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(desc(Message.sequence))
                .limit(interval * 2)
            )
        )
        .scalars()
        .all()
    )
    slice_rows.reverse()
    if not slice_rows:  # pragma: no cover - defensive
        return False

    existing = await get_summary(session, conversation.id)
    summary_text = await provider.summarize(
        existing_summary=existing.summary_text if existing else None,
        transcript_slice=[
            {"role": row.role, "content": row.content} for row in slice_rows
        ],
        lesson_title=lesson_title,
    )
    last_sequence = slice_rows[-1].sequence

    if existing is None:
        session.add(
            RollingSummary(
                conversation_id=conversation.id,
                summary_text=summary_text,
                covered_through_sequence=last_sequence,
            )
        )
    else:
        existing.summary_text = summary_text
        existing.covered_through_sequence = last_sequence
    return True
