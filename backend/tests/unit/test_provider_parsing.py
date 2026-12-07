"""Output-contract parsing for any provider (T051/T054)."""

import json

from app.modules.tutor.provider import _parse_reply


def test_all_four_labels_are_accepted() -> None:
    for label in ("sourced", "generated", "declined_redirect", "fictional_labelled"):
        raw = json.dumps({"grounding": label, "answer": "نص الإجابة"})
        reply = _parse_reply(raw)
        assert reply.grounding == label
        assert reply.text == "نص الإجابة"


def test_unknown_label_is_downgraded_to_generated() -> None:
    raw = json.dumps({"grounding": "definitely_true", "answer": "نص"})
    assert _parse_reply(raw).grounding == "generated"


def test_json_inside_code_fence_is_parsed() -> None:
    raw = '```json\n{"grounding": "sourced", "answer": "من الدرس"}\n```'
    reply = _parse_reply(raw)
    assert reply.grounding == "sourced"
    assert reply.text == "من الدرس"


def test_plain_text_falls_back_to_generated() -> None:
    reply = _parse_reply("إجابة بدون صيغة JSON")
    assert reply.grounding == "generated"
    assert "إجابة" in reply.text
