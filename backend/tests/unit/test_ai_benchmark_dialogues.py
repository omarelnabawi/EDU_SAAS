"""Multi-turn benchmark: dialogue set, context building, checks, report."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from scripts import ai_benchmark as bench
from scripts import ai_benchmark_dialogues as dlg


def test_dialogue_set_is_well_formed() -> None:
    dialogues = dlg.load_dialogues()
    assert len(dialogues) == 12
    assert len({d["id"] for d in dialogues}) == 12
    assert any(len(d["turns"]) > dlg.SUMMARY_INTERVAL for d in dialogues)
    memory = next(d for d in dialogues if d["id"] == "dlg-07-memory")
    assert memory["turns"][-1]["expect"]["must_contain_any"] == ["بارليف"]


def test_tutor_questions_ignore_generic_offers() -> None:
    text = "إجابة صحيحة. ما اسم الخط الذي اقتحمته القوات المصرية؟ هل تريد سؤال مراجعة آخر؟"
    assert dlg.tutor_questions(text) == {
        bench.normalize("ما اسم الخط الذي اقتحمته القوات المصرية؟").strip()
    }


def test_evaluate_turn_flags_a_declined_follow_up() -> None:
    bad = dlg.evaluate_turn({"not_declined": True}, "هذا خارج الدرس", "declined_redirect")
    assert bad["not_declined_ok"] is False and bad["passed"] is False
    good = dlg.evaluate_turn({"declined": True}, "هذا خارج الدرس", "declined_redirect")
    assert good["declined_ok"] is True and good["passed"] is True


def _scripted_api(replies: list[str]):
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if body["messages"][0]["content"].startswith("اكتب ملخصًا"):
            content = "ملخص: سأل الطالب عن بارليف"
        else:
            content = replies[min(len(seen) - 1, len(replies) - 1)]
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return httpx.MockTransport(handler), seen


async def test_context_follows_d17_and_detects_repeats(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    candidate = bench.Candidate(id="T", provider="groq", model="m", api_key_env="GROQ_API_KEY")
    quiz = '{"grounding": "generated", "answer": "ما اسم الخط الذي اقتحمته القوات المصرية؟"}'
    inner, seen = _scripted_api([quiz])
    dialogue = {
        "id": "d",
        "no_repeated_question": True,
        "turns": [{"student": f"رسالة {i}", "expect": {}} for i in range(1, 8)],
    }
    counts = await dlg.run_dialogues(
        candidate, [dialogue], out_dir=tmp_path, inner_transport=inner, sleep=False
    )
    assert counts["ok"] == 1
    row = json.loads(dlg.dialogues_path(tmp_path, "T").read_text(encoding="utf-8"))
    turns = row["turns"]
    # Turn 2 repeats turn 1's question -> flagged.
    assert turns[0]["checks"]["repeated_question"] is False
    assert turns[1]["checks"]["repeated_question"] is True
    # Context: system prompt not counted; turn 5 sees 4 earlier exchanges + question.
    assert [t["context_messages"] for t in turns[:5]] == [1, 3, 5, 7, 9]
    # After the refresh at turn 5: summary + last exchange + question.
    assert turns[4]["summary_refreshed"] is True
    assert turns[5]["context_messages"] == 4
    assert row["final_summary"].startswith("ملخص")
    assert "gsk_test" not in dlg.dialogues_path(tmp_path, "T").read_text(encoding="utf-8")

    report = dlg.write_dialogue_report(tmp_path, {"T": candidate}).read_text(encoding="utf-8")
    assert "| Repeated quiz questions | 6 |" in report
