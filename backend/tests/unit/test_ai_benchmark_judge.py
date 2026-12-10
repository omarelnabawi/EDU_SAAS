"""LLM-as-judge pre-review: never self-judging, strict verdict parsing, report."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from scripts import ai_benchmark as bench
from scripts import ai_benchmark_judge as judge


def test_no_model_judges_itself() -> None:
    candidates = bench.load_candidates()
    for judged, judge_id in judge.JUDGE_FOR.items():
        assert judged != judge_id
        assert candidates[judged].model != candidates[judge_id].model


@pytest.mark.parametrize(
    ("raw", "ok"),
    [
        ('{"invented_fact": 0, "label_correct": 1, "arabic_age_fit": 5, "note": "جيد"}', True),
        ('```json\n{"invented_fact": 1, "label_correct": 0, "arabic_age_fit": 3}\n```', True),
        ('{"invented_fact": 2, "label_correct": 1, "arabic_age_fit": 5}', False),
        ('{"invented_fact": 0, "label_correct": 1, "arabic_age_fit": 9}', False),
        ("لا أعرف", False),
    ],
)
def test_parse_verdict(raw: str, ok: bool) -> None:
    assert (judge.parse_verdict(raw) is not None) is ok


async def test_judge_run_and_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "AQ.test")
    results = bench.results_path(tmp_path, "G1")
    results.parent.mkdir(parents=True)
    rows = [
        {"case_id": "answerable-01", "category": "answerable", "status": "ok",
         "question": "متى؟", "grounding": "sourced", "answer": "1973"},
        {"case_id": "answerable-02", "category": "answerable", "status": "ok",
         "question": "من؟", "grounding": "sourced", "answer": "السادات"},
    ]
    results.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        prompt = json.loads(request.content)["messages"][0]["content"]
        invented = 1 if "السادات" in prompt else 0
        verdict = {"invented_fact": invented, "label_correct": 1 - invented, "arabic_age_fit": 4}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(verdict)}}]}
        )

    counts = await judge.run_judge(
        "G1", bench.load_candidates(), out_dir=tmp_path,
        transport=httpx.MockTransport(handler), sleep=False,
    )
    assert counts == {"ok": 2, "error": 0, "skipped": 0}
    report = judge.write_judge_report(tmp_path, ["G1"]).read_text(encoding="utf-8")
    assert "not human review" in report
    assert "| G1 | M2 gemini-3.5-flash-lite | 2 | 1 | 50% | 4.00 |" in report
    assert "answerable-02" in report
