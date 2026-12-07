import uuid

import pytest
from app.models_registry import ConversationSession, LearningProfile
from sqlalchemy import select

from tests.conftest import expire_session, seed_world


async def _start(client, auth, lesson_id) -> str:
    response = await client.post(f"/api/v1/lessons/{lesson_id}/conversations", headers=auth)
    assert response.status_code == 201
    return response.json()["conversation_id"]


@pytest.mark.asyncio
async def test_no_profile_write_mid_session(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "سؤال عن قناة السويس"},
    )
    async with database.session() as session:
        profile = await session.get(LearningProfile, seeded["student_id"])
    assert profile is None


@pytest.mark.asyncio
async def test_inactivity_ends_session_and_writes_profile_once(
    client, database, auth
) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "سؤال عن قناة السويس"},
    )

    await expire_session(database, conversation_id)

    expired = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "سؤال جديد"},
    )
    assert expired.status_code == 409
    assert expired.json()["error"]["code"] == "session_expired"

    async with database.session() as session:
        profile = await session.get(LearningProfile, seeded["student_id"])
        assert profile is not None
        assert profile.profile_json["sessions_completed"] == 1

    retry = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "سؤال جديد"},
    )
    assert retry.status_code == 200

    async with database.session() as session:
        profile = await session.get(LearningProfile, seeded["student_id"])
        assert profile.profile_json["sessions_completed"] == 1
        sessions = (
            (
                await session.execute(
                    select(ConversationSession).where(
                        ConversationSession.conversation_id == uuid.UUID(conversation_id)
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(sessions) == 2
        ended = [row for row in sessions if row.ended_at is not None]
        assert len(ended) == 1
        assert ended[0].end_reason == "inactivity"
        assert ended[0].profile_written is True


@pytest.mark.asyncio
async def test_resume_after_expiry_reports_inactive_session(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "سؤال عن القرار 338"},
    )
    await expire_session(database, conversation_id)

    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    assert resume.status_code == 200
    assert resume.json()["session"]["active"] is False
    assert len(resume.json()["recent_messages"]) == 2


@pytest.mark.asyncio
async def test_rate_limit_returns_429(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    statuses = []
    for index in range(21):
        response = await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            json={"content": f"سؤال {index} عن القرار 338"},
        )
        statuses.append(response.status_code)
    assert statuses[-1] == 429
    assert 429 in statuses


@pytest.mark.asyncio
async def test_provider_failure_leaves_no_orphan_message(client, app, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    class BrokenProvider:
        name = "broken"

        async def reply(self, **kwargs):
            raise RuntimeError("provider down")

        async def summarize(self, **kwargs):
            return ""

    app.state.provider = BrokenProvider()

    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "سؤال عن القرار 338"},
    )
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "tutor_unavailable"

    history = await client.get(
        f"/api/v1/conversations/{conversation_id}/messages", headers=auth
    )
    assert history.json()["messages"] == []


@pytest.mark.asyncio
async def test_new_conversation_starts_an_active_session(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    assert resume.status_code == 200
    assert resume.json()["session"]["active"] is True
    assert resume.json()["session"]["expires_at"] is not None
