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


async def unsummarized_window(
    session: AsyncSession, conversation_id, *, covered_through: int, keep_at_least: int
) -> list[Message]:
    """Messages the AI must see next to the rolling summary (FR-019, amended 2026-12-10).

    Every message after the last summary is sent, so nothing falls into a gap
    between the summary and the recent messages. Because the summary is rebuilt
    every `ROLLING_SUMMARY_INTERVAL` exchanges, this stays bounded by that interval
    (FR-023: never the whole transcript). Right after a refresh, the last
    `keep_at_least` messages are still sent so a short follow-up such as «نعم»
    keeps its immediate context.
    """
    rows = list(
        (
            await session.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .where(Message.sequence > covered_through)
                .order_by(Message.sequence)
            )
        )
        .scalars()
        .all()
    )
    if len(rows) >= keep_at_least:
        return rows
    return await recent_window(
        session, conversation_id, minimum=keep_at_least, maximum=keep_at_least
    )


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

    existing = await get_summary(session, conversation.id)
    # The new summary = old summary + every message it does not cover yet.
    covered = existing.covered_through_sequence if existing else 0
    slice_rows = list(
        (
            await session.execute(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .where(Message.sequence > covered)
                .order_by(Message.sequence)
            )
        )
        .scalars()
        .all()
    )
    if not slice_rows:  # pragma: no cover - defensive
        return False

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
