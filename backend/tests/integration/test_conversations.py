import pytest

from tests.conftest import publish_new_version, seed_world


async def _start(client, auth, lesson_id) -> str:
    response = await client.post(f"/api/v1/lessons/{lesson_id}/conversations", headers=auth)
    assert response.status_code == 201, response.text
    return response.json()["conversation_id"]


@pytest.mark.asyncio
async def test_conversation_lifecycle_and_persistence(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    reply = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "متى عبرت القوات المصرية قناة السويس؟"},
    )
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["tutor_message"]["grounding"] == "sourced"
    assert body["student_message"]["sequence"] == 1
    assert body["tutor_message"]["sequence"] == 2

    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    assert resume.status_code == 200
    payload = resume.json()
    assert payload["lesson"]["lesson_version_id"] == str(seeded["lesson_version_id"])
    assert len(payload["recent_messages"]) == 2
    assert payload["recent_messages"][0]["role"] == "student"

    history = await client.get(
        f"/api/v1/conversations/{conversation_id}/messages", headers=auth
    )
    assert history.status_code == 200
    assert len(history.json()["messages"]) == 2
    assert history.json()["next_sequence"] is None


@pytest.mark.asyncio
async def test_multiple_conversations_per_lesson_allowed(client, database, auth) -> None:
    seeded = await seed_world(database)
    first = await _start(client, auth, seeded["lesson_id"])
    second = await _start(client, auth, seeded["lesson_id"])
    assert first != second

    listing = await client.get(
        f"/api/v1/lessons/{seeded['lesson_id']}/conversations", headers=auth
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 2


@pytest.mark.asyncio
async def test_transcript_is_owner_only(client, database, auth, other_auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    for path in (
        f"/api/v1/conversations/{conversation_id}",
        f"/api/v1/conversations/{conversation_id}/messages",
    ):
        denied = await client.get(path, headers=other_auth)
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "not_conversation_owner"

    denied_post = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=other_auth,
        json={"content": "اقرأ لي المحادثة"},
    )
    assert denied_post.status_code == 403


@pytest.mark.asyncio
async def test_conversation_pins_original_lesson_version(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    await publish_new_version(database, seeded["lesson_id"], number=2)

    detail = await client.get(f"/api/v1/lessons/{seeded['lesson_id']}", headers=auth)
    assert detail.json()["version_number"] == 2

    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    assert resume.json()["lesson"]["version_number"] == 1
    assert resume.json()["lesson"]["lesson_version_id"] == str(seeded["lesson_version_id"])


@pytest.mark.asyncio
async def test_rolling_summary_refreshes_every_five_exchanges(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    flags = []
    for index in range(5):
        response = await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            json={"content": f"سؤال رقم {index + 1} عن قناة السويس"},
        )
        assert response.status_code == 200, response.text
        flags.append(response.json()["summary_refreshed"])

    assert flags == [False, False, False, False, True]

    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    summary = resume.json()["rolling_summary"]
    assert summary is not None
    assert summary["covered_through_sequence"] == 10


@pytest.mark.asyncio
async def test_out_of_lesson_question_is_declined(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "ما هي عاصمة أستراليا؟"},
    )
    assert response.status_code == 200
    assert response.json()["tutor_message"]["grounding"] == "declined_redirect"


@pytest.mark.asyncio
async def test_oversized_message_is_rejected(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "ا" * 2001},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "message_too_large"


@pytest.mark.asyncio
async def test_empty_message_is_rejected(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=auth,
        json={"content": "   "},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "empty_message"


@pytest.mark.asyncio
async def test_resume_window_is_bounded(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    for index in range(4):
        await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            json={"content": f"سؤال {index + 1} عن القرار 338"},
        )

    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    recent = resume.json()["recent_messages"]
    assert 2 <= len(recent) <= 4
    history = await client.get(
        f"/api/v1/conversations/{conversation_id}/messages", headers=auth
    )
    assert len(history.json()["messages"]) == 8


@pytest.mark.asyncio
async def test_second_summary_refresh_covers_the_latest_slice(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])

    flags = []
    for index in range(10):
        response = await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            json={"content": f"سؤال {index + 1} عن القرار 338"},
        )
        assert response.status_code == 200, response.text
        flags.append(response.json()["summary_refreshed"])

    assert flags.count(True) == 2
    resume = await client.get(f"/api/v1/conversations/{conversation_id}", headers=auth)
    summary = resume.json()["rolling_summary"]
    assert summary["covered_through_sequence"] == 20
    assert "سؤال 10" in summary["text"]


@pytest.mark.asyncio
async def test_message_pagination_returns_each_message_once(client, database, auth) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    for index in range(4):
        await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            json={"content": f"سؤال {index + 1} عن القرار 338"},
        )

    seen: list[int] = []
    cursor = 0
    for _ in range(10):
        page = await client.get(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            params={"after_sequence": cursor, "limit": 3},
        )
        assert page.status_code == 200
        body = page.json()
        seen.extend(message["sequence"] for message in body["messages"])
        if body["next_sequence"] is None:
            break
        cursor = body["next_sequence"]

    assert seen == list(range(1, 9))
    assert len(seen) == len(set(seen))
