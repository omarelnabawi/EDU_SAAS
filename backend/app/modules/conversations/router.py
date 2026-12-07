"""Conversation HTTP surface."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_student
from app.core.errors import rate_limited
from app.core.ratelimit import hit
from app.modules.conversations import service
from app.modules.curriculum.service import get_published_lesson
from app.modules.identity.models import Student
from app.modules.identity.service import context_for_request

lesson_router = APIRouter(prefix="/lessons", tags=["conversations"])
conversation_router = APIRouter(prefix="/conversations", tags=["conversations"])


class NewMessage(BaseModel):
    # Length is validated in the service so the contract's 413 code is returned
    # instead of a generic 422 validation error.
    content: str = Field(min_length=1)


@lesson_router.get("/{lesson_id}/conversations")
async def list_conversations(
    lesson_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> list[dict]:
    # Access is derived from the lesson itself; conversations are then filtered
    # to the caller only (FR-008/FR-009).
    context = await context_for_request(session, student, request.app.state.settings)
    await get_published_lesson(session, context, lesson_id)
    conversations = await service.list_for_lesson(
        session, student=student, lesson_id=lesson_id
    )
    return [
        {
            "conversation_id": str(item.id),
            "lesson_version_id": str(item.lesson_version_id),
            "status": item.status,
            "exchange_count": item.exchange_count,
            "started_at": item.started_at,
            "last_activity_at": item.last_activity_at,
        }
        for item in conversations
    ]


@lesson_router.post("/{lesson_id}/conversations", status_code=201)
async def start_conversation(
    lesson_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> dict:
    context = await context_for_request(session, student, request.app.state.settings)
    item = await get_published_lesson(session, context, lesson_id)
    conversation = await service.create_conversation(
        session, student=student, context=context, item=item
    )
    await session.commit()
    return {
        "conversation_id": str(conversation.id),
        "lesson_version_id": str(conversation.lesson_version_id),
        "academic_context_snapshot": conversation.academic_context_snapshot,
        "started_at": conversation.started_at,
    }


@conversation_router.get("/{conversation_id}")
async def resume_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> dict:
    conversation = await service.get_owned(
        session, student=student, conversation_id=conversation_id
    )
    return await service.resume_payload(
        session, conversation=conversation, settings=request.app.state.settings
    )


@conversation_router.get("/{conversation_id}/messages")
async def list_messages(
    conversation_id: uuid.UUID,
    after_sequence: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> dict:
    conversation = await service.get_owned(
        session, student=student, conversation_id=conversation_id
    )
    rows, next_sequence = await service.page_messages(
        session,
        conversation=conversation,
        after_sequence=after_sequence,
        limit=limit,
    )
    return {
        "messages": [
            {
                "sequence": row.sequence,
                "role": row.role,
                "content": row.content,
                "grounding": row.grounding,
                "created_at": row.created_at,
            }
            for row in rows
        ],
        "next_sequence": next_sequence,
    }


@conversation_router.post("/{conversation_id}/messages")
async def send_message(
    conversation_id: uuid.UUID,
    payload: NewMessage,
    request: Request,
    session: AsyncSession = Depends(get_db),
    student: Student = Depends(get_student),
) -> dict:
    retry_after = hit(f"msg:{student.id}")
    if retry_after is not None:
        raise rate_limited(retry_after)
    conversation = await service.get_owned(
        session, student=student, conversation_id=conversation_id
    )
    return await service.post_message(
        session,
        conversation=conversation,
        student=student,
        settings=request.app.state.settings,
        provider=request.app.state.provider,
        question=payload.content,
    )
