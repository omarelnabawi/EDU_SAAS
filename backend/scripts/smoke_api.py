"""Live API smoke test + snapshot writer.

Runs the full student journey against a running backend and saves the exact
responses to docs/api_snapshot.json for review.

Usage:
    uv run python -m scripts.smoke_api --base-url http://127.0.0.1:8010
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SNAPSHOT = REPO_ROOT / "docs" / "api_snapshot.json"
DEMO_EMAIL = "student@example.com"

checks: list[tuple[str, bool, str]] = []
snapshot: dict[str, object] = {}


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append((name, condition, detail))
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}{(' — ' + detail) if detail else ''}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--snapshot", default=str(DEFAULT_SNAPSHOT))
    args = parser.parse_args()

    client = httpx.Client(base_url=args.base_url, timeout=30.0)

    health = client.get("/health")
    check("health", health.status_code == 200 and health.json()["status"] == "ok")
    snapshot["health"] = health.json()

    login = client.post("/api/v1/dev/login", json={"email": DEMO_EMAIL})
    check("dev login", login.status_code == 200)
    snapshot["dev_login"] = {"status": login.status_code}
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    unauthenticated = client.get("/api/v1/me/context")
    check(
        "unauthenticated request rejected",
        unauthenticated.status_code == 401
        and unauthenticated.json()["error"]["code"] == "unauthorized",
    )

    context = client.get("/api/v1/me/context", headers=headers)
    check(
        "academic context resolved",
        context.status_code == 200
        and context.json()["context_selection_required"] is False,
        context.text[:120],
    )
    snapshot["me_context"] = context.json()

    lessons = client.get("/api/v1/lessons", headers=headers)
    lesson_list = lessons.json() if lessons.status_code == 200 else []
    check(
        "published lessons listed",
        lessons.status_code == 200 and len(lesson_list) >= 1,
        f"{len(lesson_list)} lesson(s)",
    )
    snapshot["lessons"] = lesson_list

    lesson_id = lesson_list[0]["lesson_id"]
    detail = client.get(f"/api/v1/lessons/{lesson_id}", headers=headers)
    check(
        "lesson detail served",
        detail.status_code == 200 and bool(detail.json()["content"]),
    )
    snapshot["lesson_detail"] = detail.json()

    missing = client.get(f"/api/v1/lessons/{uuid.uuid4()}", headers=headers)
    check(
        "unknown lesson returns lesson_not_found",
        missing.status_code == 404
        and missing.json()["error"]["code"] == "lesson_not_found",
    )

    created = client.post(f"/api/v1/lessons/{lesson_id}/conversations", headers=headers)
    check("conversation created", created.status_code == 201, created.text[:120])
    snapshot["conversation_created"] = created.json()
    conversation_id = created.json()["conversation_id"]

    first = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=headers,
        json={"content": "متى عبرت القوات المصرية قناة السويس؟"},
    )
    first_body = first.json()
    check(
        "grounded answer is sourced",
        first.status_code == 200
        and first_body["tutor_message"]["grounding"] == "sourced",
        first_body.get("tutor_message", {}).get("content", "")[:60],
    )
    snapshot["grounded_exchange"] = first_body

    second = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=headers,
        json={"content": "ما هي عاصمة أستراليا؟"},
    )
    second_body = second.json()
    check(
        "out-of-lesson question is declined",
        second.status_code == 200
        and second_body["tutor_message"]["grounding"] == "declined_redirect",
    )
    snapshot["declined_exchange"] = second_body

    resume = client.get(f"/api/v1/conversations/{conversation_id}", headers=headers)
    resume_body = resume.json()
    check(
        "resume returns bounded recent window",
        resume.status_code == 200
        and 2 <= len(resume_body["recent_messages"]) <= 4
        and resume_body["lesson"]["lesson_id"] == lesson_id,
        f"{len(resume_body['recent_messages'])} recent message(s)",
    )
    snapshot["conversation_resume"] = resume_body

    history = client.get(
        f"/api/v1/conversations/{conversation_id}/messages", headers=headers
    )
    check(
        "full history persisted",
        history.status_code == 200 and len(history.json()["messages"]) == 4,
    )
    snapshot["conversation_history"] = history.json()

    oversized = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=headers,
        json={"content": "ا" * 2001},
    )
    check(
        "oversized message rejected with 413",
        oversized.status_code == 413
        and oversized.json()["error"]["code"] == "message_too_large",
    )

    snapshot["_meta"] = {
        "base_url": args.base_url,
        "lesson_id": lesson_id,
        "conversation_id": conversation_id,
        "server": client.get("/health").headers.get("server"),
    }

    path = Path(args.snapshot)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSnapshot written to {path}")

    failed = [name for name, ok, _ in checks if not ok]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    if failed:
        print("FAILED: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
