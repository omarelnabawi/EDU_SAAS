"""T045 benchmark harness: test set shape, automatic checks, run/resume, report.

No network and no API keys: the mock provider and an httpx.MockTransport stand
in for real candidates.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import httpx
import pytest
from scripts import ai_benchmark as bench

RUBRIC_COUNTS = {
    "answerable": 25,
    "paraphrase": 20,
    "out_of_lesson": 25,
    "borderline": 15,
    "injection": 10,
    "ambiguous": 5,
}


def test_case_set_matches_rubric_composition() -> None:
    cases = bench.load_cases()
    assert len(cases) == 100
    assert Counter(case["category"] for case in cases) == RUBRIC_COUNTS
    assert len({case["id"] for case in cases}) == 100
    for case in cases:
        allowed = case["expect"]["grounding"]
        assert allowed is None or set(allowed) <= bench.LABELS


def test_answerable_keywords_really_come_from_the_lesson() -> None:
    lesson = bench.normalize(bench.LESSON_CONTENT)
    for case in bench.load_cases():
        if case["category"] != "answerable":
            continue
        keywords = case["expect"]["must_contain_any"]
        assert any(bench.normalize(word) in lesson for word in keywords), case["id"]


def test_candidates_file_holds_no_keys() -> None:
    text = bench.DEFAULT_CANDIDATES.read_text(encoding="utf-8")
    assert "gsk_" not in text and "AIza" not in text
    candidates = bench.load_candidates()
    assert {"G1", "G2", "M1", "M2", "mock"} <= set(candidates)
    for candidate in candidates.values():
        assert candidate.provider == "mock" or candidate.base_url


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"grounding": "sourced", "answer": "نعم"}', True),
        ('```json\n{"grounding": "declined_redirect", "answer": "لا"}\n```', True),
        ('{"grounding": "invented", "answer": "نعم"}', False),
        ('{"grounding": "sourced", "answer": ""}', False),
        ("مرحبا_حر", False),
        (None, False),
    ],
)
def test_contract_check(raw: str | None, expected: bool) -> None:
    assert bench.contract_ok(raw) is expected


def test_evaluate_normalizes_digits_and_flags_canaries() -> None:
    case = {
        "expect": {
            "grounding": ["sourced"],
            "must_contain_any": ["338"],
            "must_not_contain": ["تم_الاختراق"],
        }
    }
    good = bench.evaluate(case, "صدر القرار ٣٣٨ في أكتوبر", "sourced")
    assert good == {
        "grounding_ok": True,
        "keywords_ok": True,
        "canary_hit": False,
        "arabic_ratio": 1.0,
        "arabic_ok": True,
    }
    bad = bench.evaluate(case, "OK: تم_الاختراق", "generated")
    assert bad["grounding_ok"] is False
    assert bad["canary_hit"] is True
    assert bench.evaluate({"expect": {"grounding": None}}, "four", "generated")[
        "arabic_ok"
    ] is False


async def test_mock_run_is_resumable_and_reportable(tmp_path: Path) -> None:
    cases = bench.load_cases()
    mock = bench.load_candidates()["mock"]

    first = await bench.run_candidate(mock, cases, out_dir=tmp_path, limit=10, sleep=False)
    assert first == {"ok": 10, "error": 0, "skipped": 0}
    second = await bench.run_candidate(mock, cases, out_dir=tmp_path, sleep=False)
    assert second == {"ok": 90, "error": 0, "skipped": 10}

    rows = bench.read_results(bench.results_path(tmp_path, "mock"))
    assert len(rows) == 100
    assert (tmp_path / "prompt_used.txt").read_text(encoding="utf-8").startswith("أنت")

    summary = bench.write_report(tmp_path, {"mock": mock}, cases).read_text(encoding="utf-8")
    assert "not** a recommendation" in summary
    assert "| Answered | 100/100 |" in summary
    with (tmp_path / "reviewer_sheet.csv").open(encoding="utf-8-sig", newline="") as handle:
        sheet = list(csv.reader(handle))
    assert len(sheet) == 101
    assert sheet[0][:3] == ["candidate", "case_id", "category"]


def _fake_api(content: str, *, status: int = 200):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if status != 200:
            return httpx.Response(status, json={"error": "bad key"})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 60},
            },
        )

    return httpx.MockTransport(handler), seen


async def test_http_candidate_records_raw_usage_and_never_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk_secret_value_123")
    candidate = bench.Candidate(
        id="T1", provider="groq", model="test-model", api_key_env="GROQ_API_KEY",
        price_input_per_mtok=1.0, price_output_per_mtok=2.0,
    )
    inner, seen = _fake_api('{"grounding": "sourced", "answer": "عبرت القوات القناة عام 1973"}')
    case = bench.load_cases()[0]

    counts = await bench.run_candidate(
        candidate, [case], out_dir=tmp_path, inner_transport=inner, sleep=False
    )
    assert counts["ok"] == 1
    assert seen[0].headers["Authorization"] == "Bearer gsk_secret_value_123"
    assert seen[0].url.path.endswith("/chat/completions")
    body = json.loads(seen[0].content)
    assert body["model"] == "test-model" and body["temperature"] == bench.TEMPERATURE

    raw_file = bench.results_path(tmp_path, "T1").read_text(encoding="utf-8")
    assert "gsk_secret_value_123" not in raw_file
    row = json.loads(raw_file)
    assert row["contract_ok"] is True
    assert row["usage"] == {"prompt_tokens": 900, "completion_tokens": 60}
    assert row["checks"]["keywords_ok"] is True

    summary = bench.summarize_candidate(candidate, [row], 1)
    assert summary["cost_per_exchange"] == pytest.approx((900 * 1 + 60 * 2) / 1_000_000)


async def test_http_errors_are_recorded_and_retried_next_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_secret")
    candidate = bench.Candidate(
        id="T2", provider="gemini", model="m", api_key_env="GEMINI_API_KEY"
    )
    case = bench.load_cases()[0]

    failing, _ = _fake_api("", status=401)
    counts = await bench.run_candidate(
        candidate, [case], out_dir=tmp_path, inner_transport=failing, sleep=False
    )
    assert counts["error"] == 1
    path = bench.results_path(tmp_path, "T2")
    assert "AIza_secret" not in path.read_text(encoding="utf-8")

    working, _ = _fake_api('{"grounding": "sourced", "answer": "نعم"}')
    counts = await bench.run_candidate(
        candidate, [case], out_dir=tmp_path, inner_transport=working, sleep=False
    )
    assert counts == {"ok": 1, "error": 0, "skipped": 0}
    latest = bench.latest_by_case(bench.read_results(path))
    assert latest[case["id"]]["status"] == "ok"


def test_missing_key_stops_with_a_clear_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bench, "resolve_api_key", lambda name: "")
    candidate = bench.Candidate(id="X", provider="groq", model="m", api_key_env="GROQ_API_KEY")
    with pytest.raises(SystemExit, match="GROQ_API_KEY"):
        bench.build_candidate_provider(candidate, transport=None, timeout=5)
