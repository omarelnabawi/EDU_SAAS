# Implementation Checklist — `001-student-text-learning`

Status of all 68 tasks in `specs/001-student-text-learning/tasks.md`.

- ✅ **Done & verified** — implemented and covered by an executed check
- 🟡 **Partial / deviation** — works, but differs from the task's letter or is verified only at one layer
- ⏳ **Not executed** — blocked by a gate, credentials, or an open decision

**Totals: 48 ✅ · 9 🟡 · 11 ⏳** (updates in `verification.md` when gates close)

> **Update 2026-12-07:** V1.1 local hardening added T069–T072 (all done, see `verification.md` § "V1.1 — Local hardening evidence"). The suite now also passes on a local PostgreSQL 16, but Supabase-specific tasks (T001–T005) stay ⏳.

---

## Phase 0 — Verification & decisions

| Task | Status | Note |
|------|--------|------|
| T001 | ⏳ | Needs a live Supabase project (D-1). |
| T002 | ⏳ | psycopg config written, never run against PostgreSQL. |
| T003 | ⏳ | Role split documented in the runbook, not proven. |
| T004 | ⏳ | No schema to audit; code stance = backend authorization only. |
| T005 | ⏳ | HS256 + JWKS paths implemented; no real Supabase token tested. |
| T006 | ✅ | Python 3.12.15 via uv; full stack installs and imports. |
| T007 | ✅ | Node 26.14.0 / npm 11.21.3 project-local; install succeeded. |
| T008 | ✅ | `specs/001-student-text-learning/verification.md`. |
| T009 | ✅ | `docs/AI_EVALUATION_RUBRIC.md` (no provider selected). |
| T010 | ⏳ | Gate review is Omar's; bypass flagged as D-1. |

## Phase 2 — Foundation

| Task | Status | Note |
|------|--------|------|
| T011 | ✅ | `pyproject.toml`, pinned Python, module layout. |
| T012 | ✅ | Pydantic settings; production invariants enforced (tests). |
| T013 | ✅ | Async engine + transaction helper; SQLite proven, PostgreSQL pending. |
| T014 | ✅ | Async Alembic bound to the same settings. |
| T015 | ✅ | Migration 0001; duplicate-enrollment constraint proven by failing insert. |
| T016 | ✅ | `GET /health` (public, no DB reads). |
| T017 | ✅ | ruff/mypy/pytest all exit 0. |
| T018 | ✅ | `backend/.env.example` (names only) + root `.env.example`. |
| T019 | ✅ | Next.js RTL Arabic shell; `next build` succeeds. |
| T020 | ✅ | `tsc --noEmit` and `vitest` (6 tests) pass; Supabase not used for data. |
| T021 | 🟡 | Supabase-JS auth path implemented; only the dev path was exercised (D-2). |

## Phase 3 — Identity & academic context

| Task | Status | Note |
|------|--------|------|
| T022 | ✅ | JWT verification + identity derived only from the token; 401 tests. |
| T023 | ✅ | Student upsert keyed by token subject; no duplication. |
| T024 | ✅ | Single / none / closed / unexpected-multiple covered by tests. |
| T025 | ✅ | `GET /me/context` with `no_eligible_enrollment` and selection payload. |
| T026 | 🟡 | Selection is stateless instead of persisted (D-5). |
| T027 | ✅ | Authorization + contract tests, including "no context ⇒ no data". |

## Phase 4 — Lesson read path

| Task | Status | Note |
|------|--------|------|
| T028 | ✅ | Migration 0002; duplicate version number proven by failing insert. |
| T029 | ✅ | Published-only query surface; no update/delete path exists. |
| T030 | ✅ | List scoped to the caller's subjects; draft lessons never appear. |
| T031 | ✅ | 403 out-of-context, 404 unpublished, no content in error bodies. |
| T032 | 🟡 | Seed is idempotent and reproducible; content approval pending (D-4). |
| T033 | ✅ | Lesson read-path tests green. |
| T034 | ✅ | Arabic RTL lesson list with the no-enrollment message path. |
| T035 | ✅ | Lesson view + denied/unpublished states. |

## Phase 5 — Conversations & persistence

| Task | Status | Note |
|------|--------|------|
| T036 | ✅ | Migration 0003; message sequence uniqueness proven by failing insert. |
| T037 | ✅ | Append-only inserts, ordered reads, summary/session/profile accessors. |
| T038 | ✅ | Creation pins the exact published version + context snapshot. |
| T039 | ✅ | Caller-only listing per lesson; multiple conversations allowed. |
| T040 | ✅ | Resume window bounded to 2–4 messages; never the full transcript. |
| T041 | ✅ | Stable sequence pagination; paging test returns every message once. |
| T042 | ✅ | Ownership enforced per request (403 for other students). |
| T043 | ✅ | Resume fidelity, multi-conversation, ownership, version pinning. |
| T044 | 🟡 | Resume view done; composer enabled in Phase 6 (mock provider). |

## Phase 6 — AI tutor & memory (R-4 gated)

| Task | Status | Note |
|------|--------|------|
| T045 | ⏳ | Benchmark harness not built (needs T009 shortlist frozen + provider access). |
| T046 | ⏳ | Blocked on credentials. |
| T047 | ⏳ | Blocked on T046. |
| T048 | ⏳ | **Omar's approval gate.** |
| T049 | 🟡 | Provider interface + OpenAI-compatible client + offline mock; generic rather than "approved provider only" (D-3). |
| T050 | ✅ | Server-side prompt builder; lesson fixed first, student text last, window bounded. |
| T051 | ✅ | Decline-and-redirect + labels; all four labels parsed and tested. |
| T052 | ✅ | One transaction; provider failure returns 502 and leaves no orphan message. |
| T053 | ✅ | Refresh exactly at exchanges 5, 10; latest 10 messages; sequence coverage recorded. |
| T054 | ✅ | Grounding, cadence, decline, injection (override + role-play), "no writes from output". |
| T055 | ⏳ | 100-sample grounding evaluation requires the approved provider. |
| T056 | ✅ | RTL composer with visible sourcing labels and contract error handling. |
| T057 | 🟡 | Resume verified through the API and UI wiring; no browser automation run. |

## Phase 7 — Lifecycle, hardening, verification

| Task | Status | Note |
|------|--------|------|
| T058 | ✅ | 15-minute timeout; expiry closes session, conversation stays resumable. |
| T059 | ✅ | Profile written exactly once per ended session; never mid-session. |
| T060 | ✅ | Timeout, single write, resume, history unaffected — all tested. |
| T061 | ✅ | 429 rate limit and 413 size limit; nothing persisted on rejection. |
| T062 | 🟡 | Injection defenses verified against the mock provider only; real-provider test needs R-4. |
| T063 | ✅ | Token tampering, cross-student denial, no secrets in responses, no message text in logs. |
| T064 | ✅ | Production config failures tested (dev auth, SQLite, default secret). |
| T065 | ✅ | `docs/performance.json`: reads ~30 ms, first reply ~215 ms locally. |
| T066 | 🟡 | API-level SCs verified by pytest + smoke run; browser-level and AI-quality SCs pending. |
| T067 | 🟡 | Backend + frontend runbooks executed; Docker steps not executed (no daemon). |
| T068 | ✅ | `how_to_make_it_work.md` — provider-neutral, names no hosting vendor. |

---

## Explicitly not done (and why)

1. **Supabase verification (T001–T005)** — no project credentials in this
   environment. Steps to close them are in `verification.md`.
2. **AI benchmark + provider decision (T045–T048, T055)** — governance gate R-4
   belongs to Omar. The product runs on a deterministic offline provider until
   then.
3. **Docker execution** — the daemon is unavailable here. Images and compose
   files exist; run `docker compose up --build` on a machine with Docker Desktop.
4. **Browser end-to-end automation** — no Playwright run. The UI builds, type-
   checks, unit-tests, and talks to the verified API.

## Definition of "done" for the demo

The demo is presentable when:

- `uv run pytest`, `ruff`, `mypy`, `tsc`, `vitest`, `next build` are green (they
  are),
- `scripts/smoke_api.py` reports 13/13 (it does),
- Omar has reviewed the four flagged decisions in `docs/DECISIONS.md`.
