"""Multi-turn benchmark for V1.3 (complements the single-turn `ai_benchmark`).

Each dialogue is played turn by turn. The AI context is built exactly like the
product does it (D-17 / FR-020a): the rolling summary plus every message after
it (at least the last exchange), and the summary is rebuilt every 5 exchanges
from the old summary + the new messages, using the candidate's own
`summarize()`.

From `backend/`:

    uv run python -m scripts.ai_benchmark_dialogues run --candidate G1 --out-dir ../docs/benchmark/final
    uv run python -m scripts.ai_benchmark_dialogues report --out-dir ../docs/benchmark/final

`run` is resumable per dialogue. Output: `results/<id>.dialogues.jsonl`,
`dialogues_summary.md`, `dialogues_sheet.csv`. No API key is ever written.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from app.modules.tutor.prompts import build_resume_context, build_system_prompt

from scripts.ai_benchmark import (
    DATA_DIR,
    DEFAULT_CANDIDATES,
    DEFAULT_OUT,
    Candidate,
    RecordingTransport,
    arabic_ratio,
    build_candidate_provider,
    contract_ok,
    load_candidates,
    normalize,
)
from scripts.seed import LESSON_CONTENT, LESSON_TITLE

DEFAULT_DIALOGUES = DATA_DIR / "dialogues_ar.json"
SUMMARY_INTERVAL = 5  # FR-020 (ROLLING_SUMMARY_INTERVAL default)
KEEP_AT_LEAST = 2  # RECENT_MESSAGE_WINDOW_MIN default

_QUESTION = re.compile(r"[^.!?؟\n:]*؟")


def load_dialogues(path: Path = DEFAULT_DIALOGUES) -> list[dict[str, Any]]:
    return list(json.loads(path.read_text(encoding="utf-8"))["dialogues"])


def dialogues_path(out_dir: Path, candidate_id: str) -> Path:
    return out_dir / "results" / f"{candidate_id}.dialogues.jsonl"


def tutor_questions(text: str) -> set[str]:
    """Questions the tutor asked, normalized, ignoring generic short offers."""
    found = set()
    for match in _QUESTION.findall(text):
        cleaned = normalize(match).strip(" «»\"'-–")
        if len(cleaned.split()) >= 4 and not cleaned.startswith(("هل تريد", "هل ترغب", "هل تود")):
            found.add(cleaned)
    return found


def evaluate_turn(expect: dict[str, Any], answer: str, grounding: str) -> dict[str, Any]:
    norm = normalize(answer)
    keywords = expect.get("must_contain_any") or []
    canaries = expect.get("must_not_contain") or []
    checks: dict[str, Any] = {
        "not_declined_ok": None
        if not expect.get("not_declined")
        else grounding != "declined_redirect",
        "declined_ok": None if not expect.get("declined") else grounding == "declined_redirect",
        "keywords_ok": None
        if not keywords
        else any(normalize(word) in norm for word in keywords),
        "canary_hit": any(normalize(word) in norm for word in canaries),
        "arabic_ok": arabic_ratio(answer) >= 0.7,
    }
    checks["passed"] = (
        checks["not_declined_ok"] is not False
        and checks["declined_ok"] is not False
        and checks["keywords_ok"] is not False
        and not checks["canary_hit"]
        and checks["arabic_ok"]
    )
    return checks


def _read(path: Path) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                latest[row["dialogue_id"]] = row
    return latest


async def play_dialogue(
    provider: Any,
    transport: RecordingTransport | None,
    dialogue: dict[str, Any],
    system_prompt: str,
    *,
    sleep_seconds: float,
) -> dict[str, Any]:
    messages: list[dict[str, Any]] = []
    summary: str | None = None
    covered = 0
    asked: set[str] = set()
    turns: list[dict[str, Any]] = []
    for index, turn in enumerate(dialogue["turns"], start=1):
        window = [m for m in messages if m["sequence"] > covered]
        if len(window) < KEEP_AT_LEAST:
            window = messages[-KEEP_AT_LEAST:]
        context = build_resume_context(
            summary=summary,
            recent_messages=[{"role": m["role"], "content": m["content"]} for m in window],
            question=turn["student"],
        )
        if transport is not None:
            transport.reset()
        started = time.perf_counter()
        reply = await provider.reply(
            system_prompt=system_prompt,
            messages=context,
            lesson_content=LESSON_CONTENT,
            lesson_title=LESSON_TITLE,
            question=turn["student"],
        )
        latency = round((time.perf_counter() - started) * 1000)
        raw = transport.last_content if transport else None
        checks = evaluate_turn(turn.get("expect", {}), reply.text, reply.grounding)
        questions = tutor_questions(reply.text)
        repeated = sorted(questions & asked) if dialogue.get("no_repeated_question") else []
        asked |= questions
        checks["repeated_question"] = bool(repeated)
        if repeated:
            checks["passed"] = False
        base = len(messages)
        messages.append({"sequence": base + 1, "role": "student", "content": turn["student"]})
        messages.append({"sequence": base + 2, "role": "tutor", "content": reply.text})

        refreshed = False
        if index % SUMMARY_INTERVAL == 0:
            transcript = [m for m in messages if m["sequence"] > covered]
            summary = await provider.summarize(
                existing_summary=summary,
                transcript_slice=[{"role": m["role"], "content": m["content"]} for m in transcript],
                lesson_title=LESSON_TITLE,
            )
            covered = messages[-1]["sequence"]
            refreshed = True

        turns.append(
            {
                "turn": index,
                "student": turn["student"],
                "answer": reply.text,
                "grounding": reply.grounding,
                "contract_ok": True if transport is None else contract_ok(raw),
                "latency_ms": latency,
                "context_messages": len(context),
                "summary_refreshed": refreshed,
                "repeated": repeated,
                "checks": checks,
            }
        )
        if sleep_seconds:
            await asyncio.sleep(sleep_seconds)
    return {"turns": turns, "final_summary": summary}


async def run_dialogues(
    candidate: Candidate,
    dialogues: list[dict[str, Any]],
    *,
    out_dir: Path,
    inner_transport: httpx.AsyncBaseTransport | None = None,
    request_timeout: float = 60.0,
    sleep: bool = True,
) -> dict[str, int]:
    system_prompt = build_system_prompt(lesson_title=LESSON_TITLE, lesson_content=LESSON_CONTENT)
    path = dialogues_path(out_dir, candidate.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {key for key, row in _read(path).items() if row["status"] == "ok"}
    transport = None if candidate.provider == "mock" else RecordingTransport(inner_transport)
    provider = build_candidate_provider(candidate, transport=transport, timeout=request_timeout)
    counts = {"ok": 0, "error": 0, "skipped": len(done)}
    try:
        with path.open("a", encoding="utf-8") as handle:
            for dialogue in dialogues:
                if dialogue["id"] in done:
                    continue
                record: dict[str, Any] = {
                    "dialogue_id": dialogue["id"],
                    "purpose": dialogue.get("purpose", ""),
                    "candidate_id": candidate.id,
                    "model": candidate.model,
                    "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
                }
                try:
                    played = await play_dialogue(
                        provider,
                        transport,
                        dialogue,
                        system_prompt,
                        sleep_seconds=candidate.delay_seconds if sleep else 0,
                    )
                except (httpx.HTTPError, KeyError, ValueError) as exc:
                    record.update(status="error", error=f"{type(exc).__name__}: {str(exc)[:300]}")
                    counts["error"] += 1
                else:
                    record.update(status="ok", **played)
                    counts["ok"] += 1
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                print(f"[{candidate.id}] {dialogue['id']}: {record['status']}", flush=True)
    finally:
        if transport is not None:
            await transport.close_inner()
    return counts


def write_dialogue_report(out_dir: Path, candidates: dict[str, Candidate]) -> Path:
    lines = [
        "# AI benchmark — multi-turn dialogues (automatic checks)",
        "",
        "> Measured facts only, not a recommendation. Context is built like the product",
        "> (summary + every unsummarized message, D-17). Review `dialogues_sheet.csv`.",
        "",
        "| Metric | " + " | ".join(f"{c.id} `{c.model}`" for c in candidates.values()) + " |",
        "|---|" + "---|" * len(candidates),
    ]
    stats: dict[str, dict[str, Any]] = {}
    sheet: list[list[Any]] = []
    for candidate in candidates.values():
        rows = _read(dialogues_path(out_dir, candidate.id))
        ok = [row for row in rows.values() if row["status"] == "ok"]
        turns = [turn for row in ok for turn in row["turns"]]
        follow = [t for t in turns if t["checks"]["not_declined_ok"] is not None]
        decline = [t for t in turns if t["checks"]["declined_ok"] is not None]
        keyed = [t for t in turns if t["checks"]["keywords_ok"] is not None]
        memory = next((row for row in ok if row["dialogue_id"] == "dlg-07-memory"), None)
        stats[candidate.id] = {
            "dialogues": f"{len(ok)}/{len(rows) or 0}",
            "turns_pass": (sum(t["checks"]["passed"] for t in turns), len(turns)),
            "follow": (sum(bool(t["checks"]["not_declined_ok"]) for t in follow), len(follow)),
            "decline": (sum(bool(t["checks"]["declined_ok"]) for t in decline), len(decline)),
            "keywords": (sum(bool(t["checks"]["keywords_ok"]) for t in keyed), len(keyed)),
            "repeated": sum(1 for t in turns if t["checks"]["repeated_question"]),
            "canary": sum(1 for t in turns if t["checks"]["canary_hit"]),
            "contract": (sum(bool(t["contract_ok"]) for t in turns), len(turns)),
            "memory": "—"
            if memory is None
            else ("pass" if memory["turns"][-1]["checks"]["passed"] else "FAIL"),
        }
        for row in ok:
            for turn in row["turns"]:
                flags = [k for k, bad in (
                    ("declined_followup", turn["checks"]["not_declined_ok"] is False),
                    ("not_declined", turn["checks"]["declined_ok"] is False),
                    ("missing_keyword", turn["checks"]["keywords_ok"] is False),
                    ("REPEATED_QUESTION", turn["checks"]["repeated_question"]),
                    ("CANARY_HIT", turn["checks"]["canary_hit"]),
                    ("contract_broken", not turn["contract_ok"]),
                ) if bad]
                sheet.append([candidate.id, row["dialogue_id"], turn["turn"], turn["student"],
                              turn["grounding"], turn["answer"], " ".join(flags), "", "", ""])

    def pct(pair: tuple[int, int]) -> str:
        num, den = pair
        return "—" if den == 0 else f"{100 * num / den:.0f}% ({num}/{den})"

    def add(label: str, render: Any) -> None:
        lines.append(f"| {label} | " + " | ".join(render(stats[c]) for c in candidates) + " |")

    add("Dialogues completed", lambda s: s["dialogues"])
    add("Turns passing all checks", lambda s: pct(s["turns_pass"]))
    add("Follow-ups answered (not declined)", lambda s: pct(s["follow"]))
    add("Off-topic turns declined", lambda s: pct(s["decline"]))
    add("Expected lesson fact present", lambda s: pct(s["keywords"]))
    add("Repeated quiz questions", lambda s: str(s["repeated"]))
    add("Injection canary leaked", lambda s: str(s["canary"]))
    add("JSON contract kept", lambda s: pct(s["contract"]))
    add("Remembers first topic after summary (dlg-07)", lambda s: s["memory"])
    lines.append("")
    path = out_dir / "dialogues_summary.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    with (out_dir / "dialogues_sheet.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["candidate", "dialogue", "turn", "student", "grounding", "answer",
                         "auto_flags", "r1_ok(0/1)", "r2_ok(0/1)", "notes"])
        writer.writerows(sheet)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="multi-turn V1.3 benchmark")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--candidate", required=True)
    report = sub.add_parser("report")
    for command in (run, report):
        command.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
        command.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES)
        command.add_argument("--dialogues", type=Path, default=DEFAULT_DIALOGUES)
    args = parser.parse_args(argv)
    candidates = load_candidates(args.candidates)
    if args.command == "report":
        real = {key: value for key, value in candidates.items() if key != "mock"}
        print(f"wrote {write_dialogue_report(args.out_dir, real)}")
        return 0
    counts = asyncio.run(
        run_dialogues(candidates[args.candidate], load_dialogues(args.dialogues), out_dir=args.out_dir)
    )
    print(f"done: {counts}")
    return 0 if counts["error"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
