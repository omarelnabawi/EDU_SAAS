"""Local performance sample (T065). Measures real HTTP latency, not targets."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT = REPO_ROOT / "docs" / "performance.json"


def timed(client: httpx.Client, method: str, path: str, **kwargs) -> tuple[float, httpx.Response]:
    start = time.perf_counter()
    response = client.request(method, path, **kwargs)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.raise_for_status()
    return elapsed_ms, response


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()

    client = httpx.Client(base_url=args.base_url, timeout=60.0)
    token = client.post(
        "/api/v1/dev/login", json={"email": "student@example.com"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    results: dict[str, dict[str, float]] = {}

    def sample(name: str, method: str, path: str, rounds: int, **kwargs) -> httpx.Response:
        values = []
        last: httpx.Response | None = None
        for _ in range(rounds):
            elapsed, last = timed(client, method, path, headers=headers, **kwargs)
            values.append(elapsed)
        results[name] = {
            "median_ms": round(statistics.median(values), 1),
            "p95_ms": round(sorted(values)[max(0, int(len(values) * 0.95) - 1)], 1),
            "min_ms": round(min(values), 1),
            "max_ms": round(max(values), 1),
            "rounds": rounds,
        }
        assert last is not None
        return last

    sample("me_context", "GET", "/api/v1/me/context", args.rounds)
    lessons = sample("lessons_list", "GET", "/api/v1/lessons", args.rounds).json()
    lesson_id = lessons[0]["lesson_id"]
    sample("lesson_open", "GET", f"/api/v1/lessons/{lesson_id}", args.rounds)

    conversation_ids = [
        client.post(
            f"/api/v1/lessons/{lesson_id}/conversations", headers=headers
        ).json()["conversation_id"]
        for _ in range(3)
    ]

    first_reply = []
    for conversation_id in conversation_ids:
        elapsed, _ = timed(
            client,
            "POST",
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=headers,
            json={"content": "متى عبرت القوات المصرية قناة السويس؟"},
        )
        first_reply.append(elapsed)
    results["first_reply"] = {
        "median_ms": round(statistics.median(first_reply), 1),
        "min_ms": round(min(first_reply), 1),
        "max_ms": round(max(first_reply), 1),
        "rounds": len(first_reply),
        "note": "includes lesson lookup, prompt build, mock provider, persistence",
    }

    sample(
        "resume",
        "GET",
        f"/api/v1/conversations/{conversation_ids[0]}",
        args.rounds,
    )

    payload = {
        "environment": {
            "base_url": args.base_url,
            "os": "WSL2 Ubuntu, project on /mnt/h (drvfs)",
            "server": "uvicorn single worker, SQLite (aiosqlite), AI_PROVIDER=mock",
        },
        "results": results,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"\nSaved to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
