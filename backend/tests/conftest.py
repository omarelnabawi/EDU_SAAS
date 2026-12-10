from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta

import httpx
import pytest
import pytest_asyncio
from app.core.base import utcnow
from app.core.db import Database
from app.core.security import create_dev_token
from app.core.settings import Settings
from app.main import create_app
from app.models_registry import (
    AcademicOffering,
    AcademicYear,
    Base,
    Country,
    Curriculum,
    CurriculumVersion,
    Enrollment,
    Grade,
    Lesson,
    LessonVersion,
    OfferingSubject,
    OfferingTerm,
    SourceDocument,
    Student,
    Subject,
    Unit,
)
from app.modules.tutor.provider import build_provider
from sqlalchemy import select

STUDENT_EMAIL = "student@example.com"

# Set TEST_POSTGRES_URL to run the whole suite against real PostgreSQL
# (see docker-compose.test.yml). Default: a throwaway SQLite file per test.
TEST_POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL", "").strip()
OTHER_EMAIL = "other@example.com"


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    from app.core.ratelimit import _events

    _events.clear()
    yield
    _events.clear()


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="dev",
        auth_mode="dev",
        database_url=TEST_POSTGRES_URL or f"sqlite+aiosqlite:///{tmp_path}/test.db",
        ai_provider="mock",
        dev_jwt_secret="test-secret",
        session_inactivity_minutes=15,
        rolling_summary_interval=5,
    )


@pytest_asyncio.fixture
async def database(settings: Settings) -> AsyncIterator[Database]:
    db = Database(settings)
    async with db.engine.begin() as connection:
        if TEST_POSTGRES_URL:
            # Shared server: start every test from an empty schema.
            await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield db
    if TEST_POSTGRES_URL:
        async with db.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
    await db.dispose()


@pytest_asyncio.fixture
async def app(settings: Settings, database: Database):
    application = create_app(settings)
    application.state.db = database
    application.state.provider = build_provider(settings)
    return application


@pytest_asyncio.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


def token_for(email: str, settings: Settings) -> str:
    subject = uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{email.lower()}")
    return create_dev_token(subject=subject, email=email, settings=settings)


@pytest.fixture
def auth(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(STUDENT_EMAIL, settings)}"}


@pytest.fixture
def other_auth(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(OTHER_EMAIL, settings)}"}


async def seed_world(
    database: Database,
    *,
    email: str = STUDENT_EMAIL,
    enrollment_status: str = "active",
    published: bool = True,
) -> dict:
    """Seed one academic year, grade, term, subject, lesson version, student."""
    async with database.transaction() as session:
        year = AcademicYear(
            label="2026/2027", starts_on=date(2026, 9, 1), ends_on=date(2027, 6, 30),
            is_current=True,
        )
        grade = Grade(label="الصف الثالث الإعدادي", stage="preparatory", sort_order=9)
        session.add_all([year, grade])
        await session.flush()

        # 002 approved model: country -> curriculum -> active version -> offering
        # -> offering term -> offering subject -> unit -> lesson.
        country = Country(code="EG", name_ar="مصر")
        session.add(country)
        await session.flush()
        curriculum = Curriculum(country_id=country.id, name_ar="منهج وزارة التربية والتعليم")
        session.add(curriculum)
        await session.flush()
        version = CurriculumVersion(
            curriculum_id=curriculum.id, version_label="2026/2027", status="active"
        )
        session.add(version)
        await session.flush()
        offering = AcademicOffering(
            academic_year_id=year.id, grade_id=grade.id, curriculum_version_id=version.id
        )
        session.add(offering)
        await session.flush()
        term = OfferingTerm(
            offering_id=offering.id,
            label_ar="الفصل الدراسي الأول",
            sequence=1,
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 1, 31),
        )
        subject = Subject(label="الدراسات الاجتماعية", code="social-studies")
        session.add_all([term, subject])
        await session.flush()
        link = OfferingSubject(offering_term_id=term.id, subject_id=subject.id, sequence=1)
        session.add(link)
        await session.flush()
        unit = Unit(offering_subject_id=link.id, title_ar="الوحدة الأولى", sequence=1)
        session.add(unit)
        await session.flush()

        document = SourceDocument(
            title="المصدر المعتمد", status="approved", approved_by="test", approved_at=utcnow()
        )
        session.add(document)
        await session.flush()

        lesson = Lesson(
            unit_id=unit.id,
            curriculum_version_id=version.id,
            sequence=1,
            slug="october-1973",
            title="حرب أكتوبر 1973",
        )
        session.add(lesson)
        await session.flush()

        lesson_version = LessonVersion(
            lesson_id=lesson.id,
            version_number=1,
            status="published" if published else "draft",
            content=(
                "في السادس من أكتوبر عام 1973 عبرت القوات المصرية قناة السويس. "
                "أصدر مجلس الأمن القرار 338 في الثاني والعشرين من أكتوبر عام 1973. "
                "عُقدت اتفاقيات فض الاشتباك في سيناء عام 1974."
            ),
            source_document_id=document.id,
            approved_by="test",
            approved_at=utcnow(),
            published_at=utcnow() if published else None,
        )
        session.add(lesson_version)
        await session.flush()

        student_id = uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{email.lower()}")
        student = Student(id=student_id, email=email, display_name="طالب", status="active")
        session.add(student)
        await session.flush()

        enrollment = Enrollment(
            student_id=student_id,
            academic_year_id=year.id,
            offering_id=offering.id,
            active_offering_term_id=term.id,
            status=enrollment_status,
        )
        session.add(enrollment)
        await session.flush()

        return {
            "year_id": year.id,
            "grade_id": grade.id,
            "term_id": term.id,
            "curriculum_version_id": version.id,
            "subject_id": subject.id,
            "offering_id": offering.id,
            "unit_id": unit.id,
            "lesson_id": lesson.id,
            "lesson_version_id": lesson_version.id,
            "student_id": student_id,
            "enrollment_id": enrollment.id,
        }


async def publish_new_version(database: Database, lesson_id, number: int = 2) -> uuid.UUID:
    async with database.transaction() as session:
        version = LessonVersion(
            lesson_id=lesson_id,
            version_number=number,
            status="published",
            content="نسخة محدثة من الدرس.",
            approved_by="test",
            approved_at=utcnow(),
            published_at=utcnow(),
        )
        session.add(version)
        await session.flush()
        return version.id


async def expire_session(database: Database, conversation_id) -> None:
    """Push the active session far into the past to simulate inactivity."""
    from app.modules.conversations.models import ConversationSession

    conversation_id = uuid.UUID(str(conversation_id))

    async with database.transaction() as session:
        row = (
            await session.execute(
                select(ConversationSession)
                .where(ConversationSession.conversation_id == conversation_id)
                .order_by(ConversationSession.started_at.desc())
                .limit(1)
            )
        ).scalar_one()
        row.last_activity_at = utcnow() - timedelta(hours=2)
