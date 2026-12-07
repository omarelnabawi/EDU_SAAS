import pytest


@pytest.mark.asyncio
async def test_health_is_public(client) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_requests_without_token_are_rejected(client) -> None:
    response = await client.get("/api/v1/me/context")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


@pytest.mark.asyncio
async def test_context_resolves_single_enrollment(client, database, auth) -> None:
    from tests.conftest import seed_world

    seeded = await seed_world(database)
    response = await client.get("/api/v1/me/context", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["context_selection_required"] is False
    assert body["enrollment_status"] == "active"
    assert body["academic_context"]["grade_id"] == str(seeded["grade_id"])
    assert body["academic_context"]["subject_ids"] == [str(seeded["subject_id"])]


@pytest.mark.asyncio
async def test_no_eligible_enrollment_returns_404(client, database, auth) -> None:
    from tests.conftest import seed_world

    await seed_world(database, enrollment_status="closed")
    response = await client.get("/api/v1/me/context", headers=auth)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_eligible_enrollment"


@pytest.mark.asyncio
async def test_suspended_enrollment_still_resolves_context(client, database, auth) -> None:
    from tests.conftest import seed_world

    seeded = await seed_world(database, enrollment_status="suspended")
    response = await client.get("/api/v1/me/context", headers=auth)
    assert response.status_code == 200
    assert response.json()["enrollment_status"] == "suspended"
    assert response.json()["academic_context"]["term_id"] == str(seeded["term_id"])


@pytest.mark.asyncio
async def test_unexpected_multiple_contexts_require_explicit_selection(
    client, database, auth
) -> None:
    from datetime import date

    from app.models_registry import AcademicYear, Enrollment

    from tests.conftest import seed_world

    seeded = await seed_world(database)
    async with database.transaction() as session:
        second_year = AcademicYear(
            label="2025/2026", starts_on=date(2025, 9, 1), ends_on=date(2026, 6, 30),
            is_current=True,
        )
        session.add(second_year)
        await session.flush()
        session.add(
            Enrollment(
                student_id=seeded["student_id"],
                academic_year_id=second_year.id,
                grade_id=seeded["grade_id"],
                term_id=seeded["term_id"],
                status="active",
            )
        )

    response = await client.get("/api/v1/me/context", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["context_selection_required"] is True
    assert len(body["candidates"]) == 2

    chosen = body["candidates"][0]["enrollment_id"]
    selected = await client.post(
        "/api/v1/me/context/select", headers=auth, json={"enrollment_id": chosen}
    )
    assert selected.status_code == 200
    assert selected.json()["context_selection_required"] is False
    assert selected.json()["academic_context"]["grade_id"] == str(seeded["grade_id"])
