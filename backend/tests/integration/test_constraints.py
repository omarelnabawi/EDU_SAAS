"""Database invariants that the spec calls out explicitly (T015/T028/T036)."""

import uuid

import pytest
from app.models_registry import Conversation, Enrollment, LessonVersion, Message
from sqlalchemy.exc import IntegrityError

from tests.conftest import seed_world


@pytest.mark.asyncio
async def test_duplicate_enrollment_in_same_year_is_rejected(database) -> None:
    seeded = await seed_world(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as session:
            session.add(
                Enrollment(
                    student_id=seeded["student_id"],
                    academic_year_id=seeded["year_id"],
                    grade_id=seeded["grade_id"],
                    term_id=seeded["term_id"],
                    status="active",
                )
            )


@pytest.mark.asyncio
async def test_duplicate_lesson_version_number_is_rejected(database) -> None:
    seeded = await seed_world(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as session:
            session.add(
                LessonVersion(
                    lesson_id=seeded["lesson_id"],
                    version_number=1,
                    status="published",
                    content="نسخة مكررة",
                )
            )


@pytest.mark.asyncio
async def test_duplicate_message_sequence_is_rejected(database) -> None:
    seeded = await seed_world(database)
    async with database.transaction() as session:
        conversation = Conversation(
            student_id=seeded["student_id"],
            lesson_version_id=seeded["lesson_version_id"],
            academic_context_snapshot={},
            status="open",
            exchange_count=0,
        )
        session.add(conversation)
        await session.flush()
        conversation_id = conversation.id
        session.add(
            Message(
                conversation_id=conversation_id,
                sequence=1,
                role="student",
                content="أول رسالة",
            )
        )

    with pytest.raises(IntegrityError):
        async with database.transaction() as session:
            session.add(
                Message(
                    conversation_id=conversation_id,
                    sequence=1,
                    role="tutor",
                    content="رسالة بنفس الرقم",
                )
            )


@pytest.mark.asyncio
async def test_unknown_message_role_is_rejected(database) -> None:
    seeded = await seed_world(database)
    async with database.transaction() as session:
        conversation = Conversation(
            student_id=seeded["student_id"],
            lesson_version_id=seeded["lesson_version_id"],
            academic_context_snapshot={},
            status="open",
            exchange_count=0,
        )
        session.add(conversation)
        await session.flush()
        conversation_id = conversation.id

    with pytest.raises(IntegrityError):
        async with database.transaction() as session:
            session.add(
                Message(
                    conversation_id=conversation_id,
                    sequence=1,
                    role="system",
                    content="دور غير مسموح",
                )
            )


@pytest.mark.asyncio
async def test_delete_restrict_keeps_lesson_history(database) -> None:
    """A lesson with a version cannot be deleted (no cascade of history)."""
    from app.models_registry import Lesson

    seeded = await seed_world(database)
    with pytest.raises(IntegrityError):
        async with database.transaction() as session:
            lesson = await session.get(Lesson, seeded["lesson_id"])
            assert lesson is not None
            await session.delete(lesson)


def test_uuid_helper_is_stable() -> None:
    assert uuid.uuid5(uuid.NAMESPACE_URL, "edu-saas:student@example.com") == uuid.UUID(
        "71d3af3a-5e09-580a-85d4-b299d9d2cd08"
    )
