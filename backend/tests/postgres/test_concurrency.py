"""Concurrency guarantees on real PostgreSQL (002 T046, T051)."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from app.models_registry import Enrollment
from sqlalchemy import func, select

from tests.conftest import seed_world
from tests.integration.test_admin_transfers import _submit, admins, build_targets  # noqa: F401

pytestmark = pytest.mark.postgres
BASE = "/api/v1/admin"


@pytest.mark.asyncio
async def test_fifty_concurrent_enrollments_one_wins(client, database, admins) -> None:  # noqa: F811
    seeded = await seed_world(database)
    async with database.transaction() as session:
        row = await session.get(Enrollment, seeded["enrollment_id"])
        row.status = "closed"  # free the slot so 50 requests race for it
    payload = {
        "student_id": str(seeded["student_id"]),
        "offering_id": str(seeded["offering_id"]),
        "active_offering_term_id": str(seeded["term_id"]),
    }
    responses = await asyncio.gather(
        *[client.post(f"{BASE}/enrollments", headers=admins[0], json=payload) for _ in range(50)]
    )
    codes = sorted(r.status_code for r in responses)
    assert codes.count(201) == 1
    assert codes.count(409) == 49
    assert {r.json()["error"]["code"] for r in responses if r.status_code == 409} == {
        "enrollment_conflict"
    }


@pytest.mark.asyncio
async def test_two_admins_approve_concurrently_one_wins(client, database, admins) -> None:  # noqa: F811
    seeded = await seed_world(database)
    targets = await build_targets(database, seeded)
    request_id = (await _submit(client, admins[0], seeded, targets["b"])).json()["id"]
    body = {"target_offering_term_id": str(targets["term_b"])}
    results = await asyncio.gather(
        client.post(f"{BASE}/transfer-requests/{request_id}/approve", headers=admins[1], json=body),
        client.post(f"{BASE}/transfer-requests/{request_id}/approve", headers=admins[2], json=body),
    )
    assert sorted(r.status_code for r in results) == [200, 409]
    loser = next(r for r in results if r.status_code == 409)
    assert loser.json()["error"]["code"] == "request_not_pending"
    async with database.session() as session:
        active = (
            await session.execute(
                select(func.count()).select_from(Enrollment).where(Enrollment.status == "active")
            )
        ).scalar_one()
    assert active == 1
    assert uuid.UUID(request_id)
