# Phase 0 Verification Record (T008)

**Feature**: `001-student-text-learning`
**Date**: 2026-12-07
**Author**: OpenCode (implementation worker)
**Decision owner**: Omar (project owner)

> This record is intentionally blunt: anything that could not be executed is
> marked **PENDING**, not "verified".

## Environment

| Item | Value |
|------|-------|
| OS | WSL2 Ubuntu 24.04 (project on `/mnt/h`, Windows drvfs) |
| Python | 3.12.15 via `uv` 0.13.1 (system Python is 3.14.7, unused) |
| Node / npm | 26.14.0 / 11.21.3 (project-local `.tools/node`) |
| Backend deps | FastAPI 0.165.2, SQLAlchemy 2.0.59, Alembic 1.20.1, psycopg 3.3.9, Pydantic 2.14.4 |
| Database used for verification | SQLite (`aiosqlite`) — **not** Supabase PostgreSQL |
| Auth used for verification | development HS256 tokens — **not** Supabase-issued tokens |
| Docker | CLI present, **daemon unavailable** in this session |

## Phase 0 item status

| Task | Item | Status | Evidence / blocker |
|------|------|--------|--------------------|
| T001 | Supabase connection mode (direct vs pooler), port, `sslmode` | **PENDING** | No Supabase project access. Code expects a psycopg URL and disables server-side prepares for transaction poolers (`prepare_threshold=None`). |
| T002 | SQLAlchemy async + psycopg3 against that mode | **PENDING** | Cannot connect. Driver config is written but never executed against PostgreSQL. Verified only on SQLite. |
| T003 | Role audit (runtime vs migration role) | **PENDING** | No dashboard access. Runbook (`how_to_make_it_work.md`) documents the intended split; not proven. |
| T004 | RLS audit + defense-in-depth stance | **PENDING** | No existing schema to audit. Stance is implemented in code: every endpoint authorizes server-side, no endpoint relies on RLS. |
| T005 | Supabase token verification path | **PENDING** | Both HS256 (project secret) and RS256 (JWKS) paths are implemented in `app/core/security.py`, but no real Supabase token was validated. |
| T006 | Pin backend Python and prove the stack installs | **VERIFIED** | `uv python install 3.12` → 3.12.15; `uv sync` clean; `uv run python -V` → `Python 3.12.15`. |
| T007 | Node LTS + package manager + clean install | **VERIFIED (with approval note)** | `.tools/node` → `node -v` = `v26.14.0`, npm `11.21.3`; `npm install` completed (75 packages, ~6 min on drvfs). Installed project-locally instead of system-wide. |
| T008 | This record | **DONE** | — |
| T009 | AI evaluation rubric + candidate shortlist (no selection) | **DONE** | `docs/AI_EVALUATION_RUBRIC.md`. |
| T010 | Phase 0 gate review / go-no-go | **PENDING — OMAR** | Gate was bypassed to produce a demo; see "Gate record" below. |

## Commands executed (exit codes)

Backend, from `backend/`:

| Command | Result |
|---------|--------|
| `uv sync` | exit 0 |
| `uv run alembic upgrade head` (empty DB) | exit 0, `0001 → 0002 → 0003` |
| `uv run alembic check` | exit 0, "No new upgrade operations detected" |
| `uv run alembic downgrade base && uv run alembic upgrade head` | exit 0 (rollback round-trip) |
| `uv run python -m scripts.seed` | exit 0, idempotent on re-run |
| `uv run pytest` | exit 0, **58 passed** |
| `uv run ruff check app tests scripts` | exit 0, "All checks passed!" |
| `uv run mypy app` | exit 0, "Success: no issues found in 31 source files" |
| `uv run python -m scripts.smoke_api --base-url http://127.0.0.1:8010` | exit 0, **13/13 checks passed**, snapshot in `docs/api_snapshot.json` |
| `uv run python -m scripts.measure_performance --rounds 10` | exit 0, results in `docs/performance.json` |

Frontend, from `frontend/`:

| Command | Result |
|---------|--------|
| `npm install` | exit 0 (75 packages; first attempt timed out, retried with longer fetch timeouts) |
| `npx tsc --noEmit` | exit 0 |
| `npx vitest run` | exit 0, **6 tests passed** |
| `npx next build` | exit 0, 6 routes compiled (standalone output) |

Docker: `docker info` fails (daemon not running) → images/compose were written
but **not built or run** in this session. Commands are in
`how_to_make_it_work.md`.

## How to close the PENDING items (in order)

1. Create/open the Supabase project, then put the values into `.env`
   (`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET`,
   `SUPABASE_DB_PASSWORD`, `DATABASE_URL`).
2. **T001/T002**: from `backend/`, run
   `uv run python -c "import asyncio; ..."` or simply
   `DATABASE_URL=... uv run alembic upgrade head` against a disposable database.
   Record the connection mode, port, and `sslmode` used.
3. **T003**: create `app_runtime` (DML only) and `app_migrations` (DDL) roles.
   Prove the runtime role cannot `CREATE TABLE`.
4. **T004**: run `select relname, relrowsecurity from pg_class ...` and record
   that no endpoint depends on RLS.
5. **T005**: sign in through Supabase, call `GET /api/v1/me/context` with the real
   access token, then tamper with one character and confirm `401`.
6. **T010**: record the go/no-go decision below.

## Gate record

- The Phase 0 gate was **not closed** before implementation began (see
  `docs/DECISIONS.md` D-1). This is disclosed, not concealed.
- Implementation proceeded with SQLite + development auth so a runnable demo
  exists; Supabase-specific behaviour remains **unverified**.
- Omar's decision required: approve the bypass and continue, or freeze features
  until T001–T005 are executed.

## Residual risks

1. **PostgreSQL/pooler behaviour unverified** — psycopg options are configured by
   reasoning, not by a live connection.
2. **Supabase JWT verification unverified** — both code paths exist; neither saw a
   real token.
3. **Schema is SQLite-tested only** — `alembic check` is clean, but JSONB,
   `Uuid`, and constraint behaviour differ on PostgreSQL.
4. **Dev auth bypass** — safe only because production startup rejects dev
   settings; see D-2.
5. **Rate limiter is per-process** — see D-12.
6. **AI quality is unmeasured** — the demo uses the deterministic `mock`
   provider; SC-004/SC-010 cannot be claimed until R-4 is decided and T055 runs.
7. **Frontend UX not browser-automated** — verified by typecheck, unit tests,
   production build, and API-level behaviour; no Playwright/E2E session was run.
8. **drvfs performance** — imports take ~9 s on `/mnt/h`; Docker or a WSL-native
   copy is noticeably faster.

---

## V1.1 — Local hardening evidence (T069–T072) · 2026-12-07

Executed by Claude Code on WSL2, Python 3.12.15 via `uv 0.13.1`, Docker 29.9.3.
Disposable PostgreSQL: `pgvector/pgvector:0.8.0-pg16` from `docker-compose.test.yml`
(throwaway local credentials, tmpfs data).

| Task | Command | Exit | Result |
|---|---|---|---|
| T069 | `uv run pytest tests/unit/test_provider_retries.py` | 0 | 12 passed: 429→retry, Retry-After honoured and capped at 8 s, 5xx exponential backoff, timeout retried, 400/401/403/404/422 **not** retried, bounded at `AI_MAX_RETRIES`, 0 disables, ConnectError not retried |
| T070 | edit `docs/AI_EVALUATION_RUBRIC.md` §4 | — | Shortlist = Groq ×2, Gemini ×2 (models to be confirmed by Omar). Gemini via OpenAI-compatible endpoint + `AI_PROVIDER=custom`, **to be confirmed by a real call in T045/T046** |
| T071 | `docker compose -f docker-compose.test.yml up -d --wait` | 0 | container healthy |
| T071 | `uv run pytest` (SQLite) | 0 | **81 passed** |
| T071 | `TEST_POSTGRES_URL=postgresql+psycopg://…@localhost:55432/edu_test uv run pytest` | 0 | **81 passed** on PostgreSQL 16 |
| T071 | `DATABASE_URL=<test pg> uv run alembic upgrade head` → `downgrade base` → `upgrade head` | 0 / 0 / 0 | `alembic current` = `0003 (head)` |
| T072 | `uv run pytest tests/integration/test_dev_login_guard.py` | 0 | 4 passed: works in dev; refused (403 `dev_auth_disabled`, no token) with `AUTH_MODE=supabase`, with a valid production config, and in production even when settings validation is bypassed |
| all | `uv run ruff check .` | 0 | clean (after auto-fixing import order in `alembic/env.py` and the new test) |
| all | `uv run mypy app` | 0 | no issues in 31 source files |
| all | `npm run typecheck` / `npm test` (frontend) | 0 / 0 | tsc clean; 6 passed |

Residual-risk update: item 3 ("Schema is SQLite-tested only") is reduced. The full
suite and the migration round-trip now pass on PostgreSQL 16, but **not yet on
Supabase** (T001/T002 still PENDING).

### V1.1 — Docker run of the full stack · 2026-12-07

| Step | Command | Exit | Result |
|---|---|---|---|
| Build + start | `docker compose up -d --build --wait` | 0 (after fix below) | backend and frontend healthy; container runs V1.1 code (`_is_retryable` present), `alembic current` = `0003 (head)` |
| API journey | `uv run python -m scripts.smoke_api --base-url http://127.0.0.1:8000` | 0 | **13/13 checks passed** (health, dev login, 401 without token, context, lessons, lesson detail, 404 unknown lesson, conversation create, sourced answer, out-of-lesson declined, resume window of 4, full history, 413 oversized) |
| Frontend | `curl` `/`, `/login`, `/lessons` on :3000 | — | 200 / 200 / 200; page renders `dir="rtl"` |
| Logs | `docker compose logs backend` scanned for errors | — | none |

**Bug found and fixed during this run:** `docker-compose.test.yml` shared the
`edu_saas` compose project with the demo stack, so `docker compose -f
docker-compose.test.yml down -v` removed the demo's network, and the frontend
failed to start ("network … not found"). The test file now declares its own
project name `edu_saas_test`. After `docker compose up -d --force-recreate --wait`
both services were healthy.
