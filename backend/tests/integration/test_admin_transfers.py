"""002 US4: four-eyes transfers between curriculum versions (T050)."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from app.models_registry import (
    AcademicOffering,
    Conversation,
    CurriculumVersion,
    Enrollment,
    EnrollmentHistory,
    Grade,
    OfferingTerm,
    TransferRequest,
)
from app.modules.admin.service import bootstrap_first_admin, grant_admin
from sqlalchemy import func, select

from tests.conftest import seed_world, token_for

BASE = "/api/v1/admin"
ADMINS = ["admin@example.com", "second@example.com", "third@example.com"]


def dev_id(email: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{email}")


@pytest.fixture
async def admins(database, settings) -> list[dict[str, str]]:
    async with database.transaction() as session:
        await bootstrap_first_admin(session, user_id=dev_id(ADMINS[0]), email=ADMINS[0])
        for email in ADMINS[1:]:
            await grant_admin(session, actor=dev_id(ADMINS[0]), user_id=dev_id(email), email=email)
    return [{"Authorization": f"Bearer {token_for(e, settings)}"} for e in ADMINS]


async def build_targets(database, seeded) -> dict:
    """Version B (same year + grade, active) and version C (other grade only)."""
    async with database.transaction() as session:
        source_version = await session.get(CurriculumVersion, seeded["curriculum_version_id"])
        b = CurriculumVersion(
            curriculum_id=source_version.curriculum_id, version_label="B", status="active"
        )
        c = CurriculumVersion(
            curriculum_id=source_version.curriculum_id, version_label="C", status="active"
        )
        other_grade = Grade(label="الصف الأول الإعدادي", stage="preparatory", sort_order=7)
        session.add_all([b, c, other_grade])
        await session.flush()
        offering_b = AcademicOffering(
            academic_year_id=seeded["year_id"],
            grade_id=seeded["grade_id"],
            curriculum_version_id=b.id,
        )
        offering_c = AcademicOffering(
            academic_year_id=seeded["year_id"], grade_id=other_grade.id, curriculum_version_id=c.id
        )
        session.add_all([offering_b, offering_c])
        await session.flush()
        term_b = OfferingTerm(
            offering_id=offering_b.id,
            label_ar="الأول",
            sequence=1,
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 1, 31),
        )
        session.add(term_b)
        await session.flush()
        return {"b": b.id, "c": c.id, "term_b": term_b.id, "offering_b": offering_b.id}


async def _submit(client, admin, seeded, version_id, reason="انتقال لمنهج آخر"):
    return await client.post(
        f"{BASE}/transfer-requests",
        headers=admin,
        json={
            "source_enrollment_id": str(seeded["enrollment_id"]),
            "target_curriculum_version_id": str(version_id),
            "reason": reason,
        },
    )


@pytest.mark.asyncio
async def test_four_eyes_atomic_transfer(client, database, admins, auth) -> None:
    first, second, _ = admins
    seeded = await seed_world(database)
    targets = await build_targets(database, seeded)
    started = await client.post(
        f"/api/v1/lessons/{seeded['lesson_id']}/conversations", headers=auth
    )
    conversation_id = uuid.UUID(started.json()["conversation_id"])
    async with database.session() as session:
        before = await session.get(Conversation, conversation_id)
        before_snapshot, before_version = before.academic_context_snapshot, before.lesson_version_id

    invalid = await _submit(client, first, seeded, targets["c"])
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "transfer_target_invalid"

    submitted = await _submit(client, first, seeded, targets["b"])
    assert submitted.status_code == 201, submitted.text
    request_id = submitted.json()["id"]
    again = await _submit(client, first, seeded, targets["b"])
    assert again.json()["error"]["code"] == "transfer_pending_exists"

    self_approve = await client.post(
        f"{BASE}/transfer-requests/{request_id}/approve",
        headers=first,
        json={"target_offering_term_id": str(targets["term_b"])},
    )
    assert self_approve.status_code == 403
    assert self_approve.json()["error"]["code"] == "four_eyes_violation"

    approved = await client.post(
        f"{BASE}/transfer-requests/{request_id}/approve",
        headers=second,
        json={"target_offering_term_id": str(targets["term_b"])},
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["request"]["status"] == "approved"
    assert body["source_enrollment"]["status"] == "transferred"
    assert body["target_enrollment"]["status"] == "active"
    assert body["target_enrollment"]["offering_id"] == str(targets["offering_b"])

    twice = await client.post(
        f"{BASE}/transfer-requests/{request_id}/approve",
        headers=admins[2],
        json={"target_offering_term_id": str(targets["term_b"])},
    )
    assert twice.json()["error"]["code"] == "request_not_pending"

    async with database.session() as session:
        actions = sorted(
            row.action
            for row in (
                await session.execute(
                    select(EnrollmentHistory).where(
                        EnrollmentHistory.transfer_request_id == uuid.UUID(request_id)
                    )
                )
            ).scalars()
        )
        assert actions == ["transferred_in", "transferred_out"]
        after = await session.get(Conversation, conversation_id)
        assert after.academic_context_snapshot == before_snapshot
        assert after.lesson_version_id == before_version


@pytest.mark.asyncio
async def test_reject_changes_no_enrollment_and_suspended_source_moves(
    client, database, admins
) -> None:
    first, second, _ = admins
    seeded = await seed_world(database, enrollment_status="suspended")
    targets = await build_targets(database, seeded)

    rejected_request = (await _submit(client, first, seeded, targets["b"])).json()["id"]
    no_reason = await client.post(
        f"{BASE}/transfer-requests/{rejected_request}/reject",
        headers=second,
        json={"decision_reason": " "},
    )
    assert no_reason.status_code == 422
    rejected = await client.post(
        f"{BASE}/transfer-requests/{rejected_request}/reject",
        headers=second,
        json={"decision_reason": "الوثائق ناقصة"},
    )
    assert rejected.json()["status"] == "rejected"
    async with database.session() as session:
        source = await session.get(Enrollment, seeded["enrollment_id"])
        assert source.status == "suspended"

    request_id = (await _submit(client, first, seeded, targets["b"])).json()["id"]
    approved = await client.post(
        f"{BASE}/transfer-requests/{request_id}/approve",
        headers=second,
        json={"target_offering_term_id": str(targets["term_b"])},
    )
    assert approved.json()["source_enrollment"]["status"] == "transferred"


@pytest.mark.asyncio
async def test_failure_mid_approval_leaves_everything_unchanged(
    client, database, admins, monkeypatch
) -> None:
    """SC-006: an exception after the source is closed rolls back the whole transfer."""
    first, second, _ = admins
    seeded = await seed_world(database)
    targets = await build_targets(database, seeded)
    request_id = (await _submit(client, first, seeded, targets["b"])).json()["id"]

    from app.modules.enrollment import transfers

    async def broken(*args, **kwargs):
        raise RuntimeError("audit store down")

    monkeypatch.setattr(transfers, "record_audit", broken)
    with pytest.raises(RuntimeError):
        await client.post(
            f"{BASE}/transfer-requests/{request_id}/approve",
            headers=second,
            json={"target_offering_term_id": str(targets["term_b"])},
        )
    async with database.session() as session:
        assert (await session.get(Enrollment, seeded["enrollment_id"])).status == "active"
        assert (await session.get(TransferRequest, uuid.UUID(request_id))).status == "pending"
        count = (await session.execute(select(func.count()).select_from(Enrollment))).scalar_one()
        assert count == 1
