"""No message may fall between the rolling summary and the recent messages.

Seen live on 2026-12-10: during a review quiz the tutor re-asked question 1
because exchange 1 was older than the 4-message window and not yet summarized.
FR-019 amended by Omar on 2026-12-10: send the summary plus every message
after it; the summary (old summary + new messages) is rebuilt every 5 exchanges.
"""

from __future__ import annotations

import pytest
from app.modules.tutor.provider import TutorReply

from tests.conftest import seed_world


class RecordingProvider:
    name = "recording"

    def __init__(self) -> None:
        self.reply_calls: list[list[dict]] = []
        self.summary_calls: list[dict] = []

    async def reply(self, *, messages: list[dict], question: str, **kwargs) -> TutorReply:
        self.reply_calls.append(messages)
        return TutorReply(text=f"رد على: {question}", grounding="generated")

    async def summarize(
        self, *, existing_summary: str | None, transcript_slice: list[dict], lesson_title: str
    ) -> str:
        self.summary_calls.append(
            {"existing": existing_summary, "slice": [m["content"] for m in transcript_slice]}
        )
        questions = [m["content"] for m in transcript_slice if m["role"] == "student"]
        return " | ".join(filter(None, [existing_summary, *questions]))


async def _start(client, auth, lesson_id) -> str:
    response = await client.post(f"/api/v1/lessons/{lesson_id}/conversations", headers=auth)
    assert response.status_code == 201, response.text
    return response.json()["conversation_id"]


def _contents(messages: list[dict]) -> list[str]:
    return [m["content"] for m in messages]


@pytest.mark.asyncio
async def test_every_message_reaches_the_model_until_it_is_summarized(
    client, app, database, auth
) -> None:
    seeded = await seed_world(database)
    conversation_id = await _start(client, auth, seeded["lesson_id"])
    provider = RecordingProvider()
    app.state.provider = provider

    for index in range(1, 13):
        response = await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=auth,
            json={"content": f"سؤال {index}"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["summary_refreshed"] is (index % 5 == 0)

    calls = provider.reply_calls
    # Exchange 4 (before any summary): all 3 earlier exchanges + the question.
    assert _contents(calls[3]) == [
        "سؤال 1", "رد على: سؤال 1",
        "سؤال 2", "رد على: سؤال 2",
        "سؤال 3", "رد على: سؤال 3",
        "سؤال 4",
    ]
    # Exchange 5: nothing summarized yet, so exchanges 1-4 are all present.
    assert len(calls[4]) == 9 and calls[4][0]["content"] == "سؤال 1"

    # Exchange 6: summary of 1-5, plus the last exchange kept for follow-ups.
    assert calls[5][0]["role"] == "system"
    assert "سؤال 1" in calls[5][0]["content"] and "سؤال 5" in calls[5][0]["content"]
    assert _contents(calls[5][1:]) == ["سؤال 5", "رد على: سؤال 5", "سؤال 6"]

    # Exchange 10: summary of 1-5 plus every message of 6-9 (no gap).
    assert _contents(calls[9][1:]) == [
        "سؤال 6", "رد على: سؤال 6",
        "سؤال 7", "رد على: سؤال 7",
        "سؤال 8", "رد على: سؤال 8",
        "سؤال 9", "رد على: سؤال 9",
        "سؤال 10",
    ]

    # Second refresh = old summary + exactly the 5 new exchanges (not re-sending 1-5).
    first, second = provider.summary_calls
    assert first["existing"] is None and len(first["slice"]) == 10
    assert second["existing"] == first_summary_text(first)
    assert second["slice"][0] == "سؤال 6" and len(second["slice"]) == 10

    # Exchange 12: summary now covers 1-10 and only 11 + the new question follow.
    assert "سؤال 10" in calls[11][0]["content"]
    assert _contents(calls[11][1:]) == ["سؤال 11", "رد على: سؤال 11", "سؤال 12"]

    # The whole transcript is never sent (FR-023).
    assert max(len(call) for call in calls) <= 10


def first_summary_text(call: dict) -> str:
    return " | ".join(text for text in call["slice"] if text.startswith("سؤال"))
