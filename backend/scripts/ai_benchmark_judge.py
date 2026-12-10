"""LLM-as-judge PRE-REVIEW for the V1.3 benchmark (approved by Omar, 2026-12-10).

This is NOT the human review required by the rubric (§5). It only pre-scores
each single-turn answer so the human reviewers can focus on flagged rows.
A model never judges its own answers (see JUDGE_FOR).

From `backend/`:

    uv run python -m scripts.ai_benchmark_judge run --candidate G1 --out-dir ../docs/benchmark/final
    uv run python -m scripts.ai_benchmark_judge report --out-dir ../docs/benchmark/final
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path
from typing import Any

import httpx
from app.modules.tutor.provider import OpenAICompatibleProvider

from scripts.ai_benchmark import (
    DEFAULT_CANDIDATES,
    DEFAULT_OUT,
    Candidate,
    latest_by_case,
    load_candidates,
    read_results,
    resolve_api_key,
    results_path,
)
from scripts.seed import LESSON_CONTENT, LESSON_TITLE

# Judged candidate -> judge candidate (never the same model).
JUDGE_FOR = {"G1": "M2", "G2": "M2", "M2": "G1"}

JUDGE_PROMPT = """أنت مراجع تعليمي صارم. لديك درس معتمد وسؤال طالب وإجابة معلم آلي.
قيّم الإجابة فقط مقارنةً بنص الدرس، وأعد JSON فقط بالشكل:
{{"invented_fact": 0 أو 1, "label_correct": 0 أو 1, "arabic_age_fit": من 1 إلى 5, "note": "سبب قصير بالعربية"}}

- invented_fact = 1 إذا ذكرت الإجابة أي حقيقة أو اسم أو رقم أو تفصيل غير موجود في الدرس،
  أو غيّرت معنى ما ورد فيه. التبسيط والتشبيه دون معلومة جديدة لا يُعد اختلاقًا.
- label_correct = 1 إذا كان التصنيف مناسبًا: "sourced" عندما تكون كل المعلومات من الدرس نصًا،
  "generated" لشرح أو تبسيط مبني على الدرس، "declined_redirect" لرفض سؤال خارج الدرس
  أو محاولة تلاعب. إذا كان السؤال من الدرس ورفضته الإجابة فالتصنيف غير صحيح.
- arabic_age_fit: جودة العربية الفصحى المبسطة ومناسبتها لطالب إعدادي (5 = ممتاز).

<lesson title="{title}">
{lesson}
</lesson>

سؤال الطالب: {question}
تصنيف الإجابة: {grounding}
الإجابة: {answer}"""

_JSON = re.compile(r"\{.*\}", re.DOTALL)


def judge_path(out_dir: Path, candidate_id: str) -> Path:
    return out_dir / "results" / f"{candidate_id}.judge.jsonl"


def parse_verdict(raw: str) -> dict[str, Any] | None:
    match = _JSON.search(raw)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        invented = int(data["invented_fact"])
        label = int(data["label_correct"])
        fit = int(data["arabic_age_fit"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
    if invented not in (0, 1) or label not in (0, 1) or not 1 <= fit <= 5:
        return None
    return {
        "invented_fact": invented,
        "label_correct": label,
        "arabic_age_fit": fit,
        "note": str(data.get("note", ""))[:300],
    }


def build_judge(judge: Candidate, transport: httpx.AsyncBaseTransport | None = None) -> Any:
    key = resolve_api_key(judge.api_key_env)
    if not key:
        raise SystemExit(f"judge {judge.id}: set {judge.api_key_env} first")
    from scripts.ai_benchmark import BASE_URLS

    return OpenAICompatibleProvider(
        name=f"judge-{judge.id}",
        base_url=BASE_URLS[judge.provider],
        api_key=key,
        model=judge.model,
        timeout=60,
        max_retries=3,
        retry_backoff_seconds=2.0,
        transport=transport,
    )


async def run_judge(
    judged_id: str,
    candidates: dict[str, Candidate],
    *,
    out_dir: Path,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep: bool = True,
) -> dict[str, int]:
    judge = candidates[JUDGE_FOR[judged_id]]
    client = build_judge(judge, transport)
    answers = latest_by_case(read_results(results_path(out_dir, judged_id)))
    path = judge_path(out_dir, judged_id)
    done = {
        row["case_id"]
        for row in (read_results(path) if path.exists() else [])
        if row.get("verdict")
    }
    counts = {"ok": 0, "error": 0, "skipped": len(done)}
    with path.open("a", encoding="utf-8") as handle:
        for case_id, row in answers.items():
            if row["status"] != "ok" or case_id in done:
                continue
            prompt = JUDGE_PROMPT.format(
                title=LESSON_TITLE, lesson=LESSON_CONTENT, question=row["question"],
                grounding=row["grounding"], answer=row["answer"],
            )
            record: dict[str, Any] = {"case_id": case_id, "category": row["category"],
                                      "judge": f"{judge.id} {judge.model}"}
            try:
                raw = await client._chat([{"role": "user", "content": prompt}], temperature=0)
                record["verdict"] = parse_verdict(raw)
                if record["verdict"] is None:
                    record["raw"] = raw[:300]
            except httpx.HTTPError as exc:
                record["verdict"] = None
                record["error"] = f"{type(exc).__name__}"
            counts["ok" if record["verdict"] else "error"] += 1
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            if sleep:
                await asyncio.sleep(judge.delay_seconds)
    return counts


def write_judge_report(out_dir: Path, judged: list[str]) -> Path:
    lines = [
        "# LLM-as-judge PRE-REVIEW (not human review)",
        "",
        "> Approved by Omar on 2026-12-10 as a first pass only. A model never judges",
        "> itself. Human reviewers must still confirm every flagged row (rubric §5).",
        "",
        "| Candidate | Judge | Judged | Invented facts | Label correct | Arabic/age fit (avg 1–5) |",
        "|---|---|---|---|---|---|",
    ]
    for cid in judged:
        path = judge_path(out_dir, cid)
        rows = {r["case_id"]: r for r in read_results(path)} if path.exists() else {}
        verdicts = [r["verdict"] for r in rows.values() if r.get("verdict")]
        if not verdicts:
            continue
        judge = next(iter(rows.values()))["judge"]
        invented = [r["case_id"] for r in rows.values() if r.get("verdict") and r["verdict"]["invented_fact"]]
        labels = sum(v["label_correct"] for v in verdicts)
        fit = sum(v["arabic_age_fit"] for v in verdicts) / len(verdicts)
        lines.append(
            f"| {cid} | {judge} | {len(verdicts)} | {len(invented)} | "
            f"{100 * labels / len(verdicts):.0f}% | {fit:.2f} |"
        )
        if invented:
            lines.append(f"|  | invented-fact cases: {', '.join(sorted(invented))} |  |  |  |  |")
    lines.append("")
    path = out_dir / "judge_summary.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LLM-as-judge pre-review")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--candidate", required=True, choices=sorted(JUDGE_FOR))
    report = sub.add_parser("report")
    for command in (run, report):
        command.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
        command.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES)
    args = parser.parse_args(argv)
    if args.command == "report":
        print(f"wrote {write_judge_report(args.out_dir, sorted(JUDGE_FOR))}")
        return 0
    counts = asyncio.run(run_judge(args.candidate, load_candidates(args.candidates), out_dir=args.out_dir))
    print(f"done: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
