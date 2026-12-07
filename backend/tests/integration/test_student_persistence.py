"""First-time students must be persisted even by read-only routes."""

import pytest
from app.models_registry import Student
from sqlalchemy import select


@pytest.mark.asyncio
async def test_new_student_row_is_committed_by_a_read_only_route(client, database, auth) -> None:
    # No seed: the caller has a valid token but no students row yet.
    response = await client.get("/api/v1/me/context", headers=auth)
    assert response.status_code == 404  # no enrollment, expected

    async with database.session() as session:
        rows = (await session.execute(select(Student))).scalars().all()
    assert len(rows) == 1
    assert rows[0].email == "student@example.com"


@pytest.mark.asyncio
async def test_repeated_requests_do_not_duplicate_the_student(client, database, auth) -> None:
    for _ in range(3):
        await client.get("/api/v1/me/context", headers=auth)
    async with database.session() as session:
        rows = (await session.execute(select(Student))).scalars().all()
    assert len(rows) == 1
