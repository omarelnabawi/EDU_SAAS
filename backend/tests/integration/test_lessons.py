import uuid
from datetime import date

import pytest

from tests.conftest import seed_world


@pytest.mark.asyncio
async def test_list_returns_only_published_lessons_in_context(client, database, auth) -> None:
    seeded = await seed_world(database)
    response = await client.get("/api/v1/lessons", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["lesson_id"] == str(seeded["lesson_id"])
    assert body[0]["lesson_version_id"] == str(seeded["lesson_version_id"])


@pytest.mark.asyncio
async def test_draft_lesson_is_not_listed(client, database, auth) -> None:
    await seed_world(database, published=False)
    response = await client.get("/api/v1/lessons", headers=auth)
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_lesson_detail_returns_published_content(client, database, auth) -> None:
    seeded = await seed_world(database)
    response = await client.get(f"/api/v1/lessons/{seeded['lesson_id']}", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert "قناة السويس" in body["content"]
    assert body["version_number"] == 1
    assert body["academic_context"]["grade_label"] == "الصف الثالث الإعدادي"


@pytest.mark.asyncio
async def test_unpublished_lesson_returns_404_without_content(client, database, auth) -> None:
    seeded = await seed_world(database, published=False)
    response = await client.get(f"/api/v1/lessons/{seeded['lesson_id']}", headers=auth)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "lesson_not_found"
    assert "content" not in response.text


@pytest.mark.asyncio
async def test_out_of_context_lesson_returns_403(client, database, auth) -> None:

    from app.models_registry import (
        AcademicOffering,
        Grade,
        Lesson,
        OfferingSubject,
        OfferingTerm,
        Unit,
    )

    seeded = await seed_world(database)
    async with database.transaction() as session:
        # 002: another grade's offering in the same version (setup only; T032).
        other_grade = Grade(label="الصف الأول الإعدادي", stage="preparatory", sort_order=7)
        session.add(other_grade)
        await session.flush()
        other_offering = AcademicOffering(
            academic_year_id=seeded["year_id"],
            grade_id=other_grade.id,
            curriculum_version_id=seeded["curriculum_version_id"],
        )
        session.add(other_offering)
        await session.flush()
        other_term = OfferingTerm(
            offering_id=other_offering.id,
            label_ar="الفصل الدراسي الأول",
            sequence=1,
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 1, 31),
        )
        session.add(other_term)
        await session.flush()
        other_link = OfferingSubject(
            offering_term_id=other_term.id, subject_id=seeded["subject_id"], sequence=1
        )
        session.add(other_link)
        await session.flush()
        other_unit = Unit(offering_subject_id=other_link.id, title_ar="وحدة", sequence=1)
        session.add(other_unit)
        await session.flush()
        foreign_lesson = Lesson(
            unit_id=other_unit.id,
            curriculum_version_id=seeded["curriculum_version_id"],
            sequence=1,
            slug="other-lesson",
            title="درس آخر",
        )
        session.add(foreign_lesson)
        await session.flush()
        foreign_lesson_id = foreign_lesson.id

    response = await client.get(f"/api/v1/lessons/{foreign_lesson_id}", headers=auth)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "out_of_academic_context"


@pytest.mark.asyncio
async def test_unknown_lesson_returns_404(client, database, auth) -> None:
    await seed_world(database)
    response = await client.get(f"/api/v1/lessons/{uuid.uuid4()}", headers=auth)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "lesson_not_found"
