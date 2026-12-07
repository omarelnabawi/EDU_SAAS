# Phase 1 — Quickstart: Student Text-Based Learning Experience

**Feature**: `001-student-text-learning` | **Date**: 2026-12-06
**Source**: `/speckit.plan` Phase 1

> This is a **verification runbook**, not a code artifact. Every step below is
> executed for the first time in Phase 2/7 and its real output reported — no
> step may be claimed as working until it has actually been run (Constitution
> VII). Environment-specific values are read from environment variables; no
> secret appears in this file.

## 0. Prerequisites (some require approval)

| # | Prerequisite | Status |
|---|---|---|
| 1 | Python 3.12 or 3.13 available through `uv` | to verify (R-6) |
| 2 | Node.js LTS installed | **missing — requires Omar's approval** (R-6) |
| 3 | Supabase project with database, Auth, Storage access | to verify (R-1, R-3) |
| 4 | Approved AI provider/model credentials | **decision required — Omar** (R-4) |
| 5 | Read access to Supabase connection/auth settings for verification | to request |

## 1. Configuration (names only — values live in `.env`, never committed)

Backend (validated by Pydantic settings at startup; the app refuses to start
if any required value is missing or malformed):

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (mode per R-1) |
| `SUPABASE_JWT_ISSUER` / `SUPABASE_JWT_AUDIENCE` or `SUPABASE_JWT_SECRET` | token verification path (R-3) |
| `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY` | **values set only after R-4 approval** |
| `SESSION_INACTIVITY_MINUTES` | defaults to 15 (FR-022) |
| `ROLLING_SUMMARY_INTERVAL` | defaults to 5 exchanges (FR-020) |
| `RECENT_MESSAGE_WINDOW_MIN` / `RECENT_MESSAGE_WINDOW_MAX` | defaults 2 / 4 (FR-019) |
| `SERVER_TIMEZONE` | academic-year resolution (R-12) |

Frontend: Supabase URL + anon key for **auth only**, plus `API_BASE_URL` for
FastAPI. No service-role key is ever placed in the frontend (Constitution V).

`.gitignore` already excludes `.env` and `.env.*` while allowing
`.env.example`; the Phase 2 deliverable includes an `.env.example` with empty
values.

## 2. Run and verify (Phase 2 sequence)

1. **Environment**: create the backend virtual environment with the pinned
   Python via `uv`, install dependencies from `pyproject.toml`.
2. **Schema**: run the Alembic baseline (`upgrade head`) against a disposable
   database; confirm every table in [data-model.md](../data-model.md) exists
   and no ad-hoc DDL was used.
3. **Boot**: start FastAPI; confirm startup config validation fails loudly
   when a required variable is absent, and passes when all are present.
4. **Quality gates**: run `ruff`, `mypy`, and `pytest`; report exact commands
   and exit codes. Tests that did not run must be reported as not run.
5. **Frontend**: install Node dependencies, start Next.js, confirm RTL Arabic
   rendering and that the auth flow alone uses Supabase JS.

## 3. End-to-end verification journey (Phase 7)

Execute manually and, where possible, as an automated E2E test:

1. Sign in as a seeded test student with one eligible `active` enrollment →
   `GET /me/context` returns the academic context (SC-001).
2. Lesson list shows exactly the one published historical-event lesson in that
   context; a direct request for an out-of-context or unpublished lesson is
   denied with no content (SC-002).
3. Open the lesson → start a conversation → send Arabic questions → replies are
   grounded, labelled, and age-appropriate (SC-004, SC-009).
4. Ask a question the lesson does not cover → decline-and-redirect reply, no
   invented facts (SC-010, FR-016).
5. Close, wait past the inactivity timeout, resume → summary + last 2–4
   messages + original version context restored (SC-005, SC-006).
6. Attempt transcript access with a different account (admin/teacher/other
   student) → refused (SC-010).
7. After a session ends, confirm the learning profile was written exactly once
   and never mid-session (SC-008).
8. Publish a new lesson version (controlled path) → old conversation still
   shows its original version context (US4).

## 4. Test strategy mapping

| Level | Tooling | Covers |
|---|---|---|
| Unit | pytest | enrollment resolution rules, decline-and-redirect decision, summary cadence, session timeout math, immutability transitions |
| Integration | pytest + disposable PostgreSQL | all SCs that need persistence: SC-002, SC-003, SC-005, SC-008, SC-010 |
| Contract | generated OpenAPI vs `contracts/api.md` | endpoint/shape drift |
| Frontend unit | vitest | RTL rendering, API client typing, auth-only Supabase usage |
| E2E | Playwright (one journey) | SC-001, SC-006, SC-007 |
| Manual review | 100-sample AI reply review | SC-004 |

## 5. Deployment/configuration considerations (Phase 7)

- Single backend process + one database for MVP scale; no queues or caches
  introduced (Constitution IV).
- Alembic runs as a separate step with the migration role; runtime uses the
  least-privilege role (R-2).
- Configuration is environment-driven and validated at startup; rotating the
  AI key requires no code change.
- Deployment target is undecided (R-10) — the runbook stays provider-neutral:
  build, run migrations, start the service, point `API_BASE_URL` at it.
- Health endpoint used for readiness; no vendor-specific wiring.

## 6. Out of scope for this runbook

Voice, animation, multi-agent orchestration, teacher/parent/admin dashboards,
lesson authoring UI, and anything not present in `spec.md`.
