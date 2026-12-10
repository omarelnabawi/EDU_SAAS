"""002 US3: governed, audited enrollment lifecycle (T045)."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from app.models_registry import (
    Conversation,
    Enrollment,
    EnrollmentHistory,
    Lesson,
    LessonVersion,
    OfferingSubject,
    OfferingTerm,
    Unit,
)
from app.modules.admin.service import bootstrap_first_admin
from sqlalchemy import func, select

from tests.conftest import seed_world, token_for

ADMIN = "admin@example.com"
BASE = "/api/v1/admin"


@pytest.fixture
async def admin(database, settings) -> dict[str, str]:
    async with database.transaction() as session:
        await bootstrap_first_admin(
            session, user_id=uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{ADMIN}"), email=ADMIN
        )
    return {"Authorization": f"Bearer {token_for(ADMIN, settings)}"}


async def _history_count(database, enrollment_id) -> int:
    async with database.session() as session:
        return (
            await session.execute(
                select(func.count())
                .select_from(EnrollmentHistory)
                .where(EnrollmentHistory.enrollment_id == uuid.UUID(str(enrollment_id)))
            )
        ).scalar_one()


async def _second_term_with_lesson(database, seeded) -> dict:
    """Term 2 of the seeded offering with its own unit and published lesson."""
    async with database.transaction() as session:
        term = OfferingTerm(
            offering_id=seeded["offering_id"],
            label_ar="الفصل الدراسي الثاني",
            sequence=2,
            starts_on=date(2027, 2, 1),
            ends_on=date(2027, 6, 15),
        )
        session.add(term)
        await session.flush()
        link = OfferingSubject(
            offering_term_id=term.id, subject_id=seeded["subject_id"], sequence=1
        )
        session.add(link)
        await session.flush()
        unit = Unit(offering_subject_id=link.id, title_ar="وحدة الفصل الثاني", sequence=1)
        session.add(unit)
        await session.flush()
        lesson = Lesson(
            unit_id=unit.id,
            curriculum_version_id=seeded["curriculum_version_id"],
            sequence=1,
            slug="term-two",
            title="درس الفصل الثاني",
        )
        session.add(lesson)
        await session.flush()
        session.add(
            LessonVersion(
                lesson_id=lesson.id,
                version_number=1,
                status="published",
                content="محتوى",
                published_at=date(2027, 2, 1),
            )
        )
        return {"term_id": term.id, "lesson_id": lesson.id}


@pytest.mark.asyncio
async def test_one_open_enrollment_and_lifecycle(client, database, admin) -> None:
    seeded = await seed_world(database)
    enrollment_id = str(seeded["enrollment_id"])
    payload = {
        "student_id": str(seeded["student_id"]),
        "offering_id": str(seeded["offering_id"]),
        "active_offering_term_id": str(seeded["term_id"]),
    }

    # A second OPEN enrollment in the same year is refused.
    dup = await client.post(f"{BASE}/enrollments", headers=admin, json=payload)
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "enrollment_conflict"

    # Reason is required to suspend; a suspended enrollment still holds the slot.
    no_reason = await client.post(
        f"{BASE}/enrollments/{enrollment_id}/suspend", headers=admin, json={}
    )
    assert no_reason.status_code == 422
    suspended = await client.post(
        f"{BASE}/enrollments/{enrollment_id}/suspend", headers=admin, json={"reason": "غياب طويل"}
    )
    assert suspended.json()["status"] == "suspended"
    assert (
        await client.post(f"{BASE}/enrollments", headers=admin, json=payload)
    ).status_code == 409

    reactivated = await client.post(
        f"{BASE}/enrollments/{enrollment_id}/reactivate", headers=admin, json={}
    )
    assert reactivated.json()["status"] == "active"

    closed = await client.post(
        f"{BASE}/enrollments/{enrollment_id}/close",
        headers=admin,
        json={"reason": "انتقل إلى مدرسة أخرى"},
    )
    assert closed.json()["status"] == "closed" and closed.json()["closed_at"]
    terminal = await client.post(
        f"{BASE}/enrollments/{enrollment_id}/reactivate", headers=admin, json={}
    )
    assert terminal.json()["error"]["code"] == "invalid_enrollment_transition"

    # Closed + a NEW enrollment in the same year is allowed.
    new = await client.post(f"{BASE}/enrollments", headers=admin, json=payload)
    assert new.status_code == 201, new.text
    assert new.json()["term_label"] == "الفصل الدراسي الأول"

    # History equals the number of operations (suspend, reactivate, close) + migrated/created 0.
    assert await _history_count(database, enrollment_id) == 3
    assert await _history_count(database, new.json()["id"]) == 1
    listed = await client.get(f"{BASE}/students/{seeded['student_id']}/enrollments", headers=admin)
    assert [len(item["history"]) for item in listed.json()["items"]] == [1, 3]


@pytest.mark.asyncio
async def test_change_term_moves_lessons_but_not_old_conversations(
    client, database, admin, auth
) -> None:
    seeded = await seed_world(database)
    second = await _second_term_with_lesson(database, seeded)
    started = await client.post(
        f"/api/v1/lessons/{seeded['lesson_id']}/conversations", headers=auth
    )
    conversation_id = uuid.UUID(started.json()["conversation_id"])
    async with database.session() as session:
        before = (await session.get(Conversation, conversation_id)).academic_context_snapshot

    moved = await client.post(
        f"{BASE}/enrollments/{seeded['enrollment_id']}/change-term",
        headers=admin,
        json={"offering_term_id": str(second["term_id"]), "reason": "بداية الفصل الثاني"},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["term_label"] == "الفصل الدراسي الثاني"

    lessons = await client.get("/api/v1/lessons", headers=auth)
    assert [row["lesson_id"] for row in lessons.json()] == [str(second["lesson_id"])]
    async with database.session() as session:
        after = (await session.get(Conversation, conversation_id)).academic_context_snapshot
    assert after == before


@pytest.mark.asyncio
async def test_term_from_another_offering_and_draft_version_are_refused(
    client, database, admin
) -> None:
    seeded = await seed_world(database)
    # Build another offering in a draft version through the API.
    country = (
        await client.post(
            f"{BASE}/countries", headers=admin, json={"code": "SA", "name_ar": "السعودية"}
        )
    ).json()
    curriculum = (
        await client.post(
            f"{BASE}/curricula",
            headers=admin,
            json={"country_id": country["id"], "name_ar": "منهج"},
        )
    ).json()
    version = (
        await client.post(
            f"{BASE}/curricula/{curriculum['id']}/versions",
            headers=admin,
            json={"version_label": "v1"},
        )
    ).json()
    offering = (
        await client.post(
            f"{BASE}/curriculum-versions/{version['id']}/offerings",
            headers=admin,
            json={"academic_year_id": str(seeded["year_id"]), "grade_id": str(seeded["grade_id"])},
        )
    ).json()
    term = (
        await client.post(
            f"{BASE}/offerings/{offering['id']}/terms",
            headers=admin,
            json={
                "label_ar": "أول",
                "sequence": 1,
                "starts_on": "2026-09-01",
                "ends_on": "2027-01-31",
            },
        )
    ).json()

    foreign = await client.post(
        f"{BASE}/enrollments/{seeded['enrollment_id']}/change-term",
        headers=admin,
        json={"offering_term_id": term["id"], "reason": "x"},
    )
    assert foreign.status_code == 422
    assert foreign.json()["error"]["code"] == "term_not_in_offering"

    draft = await client.post(
        f"{BASE}/enrollments",
        headers=admin,
        json={
            "student_id": str(seeded["student_id"]),
            "offering_id": offering["id"],
            "active_offering_term_id": term["id"],
        },
    )
    assert draft.status_code == 422 and draft.json()["error"]["code"] == "version_not_active"


@pytest.mark.asyncio
async def test_failure_after_history_insert_changes_nothing(
    client, database, admin, monkeypatch
) -> None:
    """FR-019: history and the enrollment change commit together or not at all."""
    seeded = await seed_world(database)
    from app.modules.enrollment import service

    async def broken_audit(*args, **kwargs):
        raise RuntimeError("audit store down")

    monkeypatch.setattr(service, "record_audit", broken_audit)
    with pytest.raises(RuntimeError):
        await client.post(
            f"{BASE}/enrollments/{seeded['enrollment_id']}/suspend",
            headers=admin,
            json={"reason": "اختبار"},
        )
    async with database.session() as session:
        row = await session.get(Enrollment, seeded["enrollment_id"])
        assert row.status == "active"
    assert await _history_count(database, seeded["enrollment_id"]) == 0


@pytest.mark.asyncio
async def test_student_search_exposes_no_learning_data(client, database, admin) -> None:
    await seed_world(database)
    found = await client.get(f"{BASE}/students?q=student", headers=admin)
    assert found.status_code == 200
    (row,) = found.json()["items"]
    assert set(row) == {"id", "email", "display_name", "status"}


@pytest.mark.asyncio
async def test_archived_curriculum_refuses_new_enrollments(client, database, admin) -> None:
    """FR-013 (002 T062): archived items are kept but closed to new enrollments."""
    seeded = await seed_world(database)
    await client.post(
        f"{BASE}/enrollments/{seeded['enrollment_id']}/close",
        headers=admin,
        json={"reason": "إغلاق للاختبار"},
    )
    curricula = (await client.get(f"{BASE}/curricula", headers=admin)).json()["items"]
    await client.post(f"{BASE}/curricula/{curricula[0]['id']}/archive", headers=admin)
    refused = await client.post(
        f"{BASE}/enrollments",
        headers=admin,
        json={
            "student_id": str(seeded["student_id"]),
            "offering_id": str(seeded["offering_id"]),
            "active_offering_term_id": str(seeded["term_id"]),
        },
    )
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "archived_target"
