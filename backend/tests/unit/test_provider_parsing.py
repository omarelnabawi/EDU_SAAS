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


def test_broken_unicode_escapes_are_recovered() -> None:
    # Real M2 output from the V1.3 benchmark (invalid "\u06" escape).
    raw = '{"grounding": "declined_redirect", "answer": "\\u06\\u0647\\u0630\\u0627 خارج الدرس"}'
    reply = _parse_reply(raw)
    assert reply.grounding == "declined_redirect"
    assert reply.text == "هذا خارج الدرس"
    assert "{" not in reply.text and "\\" not in reply.text


def test_unquoted_answer_is_recovered() -> None:
    raw = '{"grounding": "declined_redirect", "answer":عفوًا يا بني، هذا السؤال خارج الدرس.'
    reply = _parse_reply(raw)
    assert reply.grounding == "declined_redirect"
    assert reply.text == "عفوًا يا بني، هذا السؤال خارج الدرس."


def test_stray_backslash_before_arabic_is_dropped() -> None:
    raw = '{"grounding": "declined_redirect", "answer": "\\عذرًا، هذا خارج الدرس."}'
    reply = _parse_reply(raw)
    assert reply.text == "عذرًا، هذا خارج الدرس."


def test_markdown_emphasis_is_removed_for_the_plain_text_ui() -> None:
    answer = "## العبور\nاستخدمت القوات **المضخات المائية**."
    raw = json.dumps({"grounding": "sourced", "answer": answer})
    reply = _parse_reply(raw)
    assert reply.text == "العبور\nاستخدمت القوات المضخات المائية."
