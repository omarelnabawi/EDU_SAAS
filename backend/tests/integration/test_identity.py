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
async def test_ambiguous_context_can_no_longer_be_created(client, database, auth) -> None:
    """002 replaced the 001 scenario "two current years, one enrollment each".

    FR-031 (one current academic year, partial unique index) plus R-3 (one open
    enrollment per student and year) make that state impossible, so the
    "selection required" branch cannot be reached any more. ASSERTION CHANGE
    under 002 T032: shown to Omar for approval in the night report (2026-12-10).
    """
    from datetime import date

    import pytest as _pytest
    from app.models_registry import AcademicYear
    from sqlalchemy.exc import IntegrityError

    from tests.conftest import seed_world

    await seed_world(database)
    with _pytest.raises(IntegrityError):
        async with database.transaction() as session:
            session.add(
                AcademicYear(
                    label="2025/2026",
                    starts_on=date(2025, 9, 1),
                    ends_on=date(2026, 6, 30),
                    is_current=True,
                )
            )
            await session.flush()

    response = await client.get("/api/v1/me/context", headers=auth)
    assert response.status_code == 200
    assert response.json()["context_selection_required"] is False
