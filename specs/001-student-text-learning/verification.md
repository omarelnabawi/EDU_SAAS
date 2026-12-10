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
| Database used for verification | SQLite (`aiosqlite`) for unit/integration tests; **Supabase PostgreSQL 17.12** for the V1.2 connection/role/RLS probes |
| Auth used for verification | Development HS256 tokens for unit tests; a **real Supabase ES256 token** was validated in the V1.2 follow-up (T005) |
| Docker | CLI present, **daemon unavailable** in this session |

## Phase 0 item status

| Task | Item | Status | Evidence / blocker |
|------|------|--------|--------------------|
| T001 | Supabase connection mode (direct vs pooler), port, `sslmode` | **VERIFIED (V1.2)** | Session pooler is mandatory from this WSL: `db.<ref>.supabase.co` resolves **IPv6-only** and the host has **zero global IPv6 addresses** (`Network is unreachable`). Selected `aws-0-eu-central-1.pooler.supabase.com:5432`, user `postgres.<ref>`, `sslmode=require`; region confirmed by a successful authenticated connection (not a guess). Direct-vs-pooler/port/ssl details in the V1.2 section. |
| T002 | SQLAlchemy async + psycopg3 against that mode | **VERIFIED (V1.2)** | `scripts/supabase_probe.py --only connect` exit 0: `SELECT 1` = 1, three repeated parameterized queries returned 1/2/3, server `17.12`, driver psycopg 3.3.9 async. `alembic upgrade head` applied `0001 → 0002 → 0003`; `alembic current` = `0003 (head)`; `alembic check` = no new operations. |
| T003 | Role audit (runtime vs migration role) | **VERIFIED (V1.2, 2026-12-08)** | Initially failed (runtime was `postgres`). `docs/supabase_roles.sql` applied: runtime `app_backend` has all role flags false, `create table` → `permission denied for schema public`; Alembic runs as `app_migrator` (`MIGRATION_DATABASE_URL`), `alembic check` clean; 16/16 tables owned by `app_migrator`; 0 table grants left for `anon`/`authenticated`. See "T003 closed" below. |
| T004 | RLS audit + defense-in-depth stance | **VERIFIED (audit only)** | 16 public tables, **RLS disabled on all**, **0 policies**, all owned by `postgres`. No RLS changes made. Stance unchanged: every endpoint authorizes server-side; no endpoint relies on RLS. Note `postgres` has `BYPASSRLS`, so enabling RLS later would not constrain the current runtime role. Data API check: anon `GET /rest/v1/lessons` → **401 permission denied**; `anon`/`authenticated` hold only `REFERENCES/TRIGGER/TRUNCATE` on public tables (no SELECT/DML). |
| T005 | Supabase token verification path | **VERIFIED (V1.2 follow-up)** | Project publishes **ES256** JWKS; the old code preferred HS256 whenever `SUPABASE_JWT_SECRET` was set and would have rejected every real token. Fixed: header `alg` selects HS256 vs JWKS; issuer auto-derived. A real password-grant token (ES256) then passed: `GET /api/v1/me/context` **200**, `GET /api/v1/lessons` **200** (1 lesson), tampered signature **401**. Synthetic ES256/HS256, tampered, expired and unknown-`kid` tests also pass. |
| T006 | Pin backend Python and prove the stack installs | **VERIFIED** | `uv python install 3.12` → 3.12.15; `uv sync` clean; `uv run python -V` → `Python 3.12.15`. |
| T007 | Node LTS + package manager + clean install | **VERIFIED (with approval note)** | `.tools/node` → `node -v` = `v26.14.0`, npm `11.21.3`; `npm install` completed (75 packages, ~6 min on drvfs). Installed project-locally instead of system-wide. |
| T008 | This record | **DONE** | — |
| T009 | AI evaluation rubric + candidate shortlist (no selection) | **DONE** | `docs/AI_EVALUATION_RUBRIC.md`. |
| T010 | Phase 0 gate review / go-no-go | **GO — Omar, 2026-12-09** | T001–T005 verified on real Supabase (V1.2). Re-check before the gate: 90 backend tests pass, ruff clean, mypy clean. See "Gate record" below. |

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

> **V1.2 status (2026-12-08)**: steps 1–5 were executed and are recorded in the
> V1.2 section; T005/T021 are closed with a real Supabase user. The
> least-privilege split (step 3) is **not applied** until Omar runs
> `docs/supabase_roles.sql`. Step 6 (T010 gate review) remains for Omar/ChatGPT.

## Gate record

- The Phase 0 gate was **not closed** before implementation began (see
  `docs/DECISIONS.md` D-1). This is disclosed, not concealed.
- Implementation proceeded with SQLite + development auth so a runnable demo
  exists; Supabase-specific behaviour remains **unverified**.
- Omar's decision required: approve the bypass and continue, or freeze features
  until T001–T005 are executed.
- **Decision (2026-12-09): GO.** Omar approved closing the gate after V1.2
  verified T001–T005 and T021 on the real Supabase dev project (see the V1.2
  section). Re-check run that day in the `tut_002` worktree: `uv run pytest`
  exit 0 (90 passed, SQLite), `uv run ruff check .` exit 0, `uv run mypy app`
  exit 0. D-1 is closed in `docs/DECISIONS.md`. Next version: V1.3.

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

---

## V1.2 — Supabase foundation evidence (T001–T005, T021) · 2026-12-08

Executed by OpenCode in the `tut_002` worktree (WSL2 Ubuntu 24.04, Python 3.12.15
via `uv`, Node v26.14.0 from the checkout's `.tools/node`). No credentials are
reproduced here.

### Connection decision (T001)

| Item | Value |
|---|---|
| Direct host | `db.<ref>.supabase.co:5432` — resolves **IPv6 only** (`2a05:d014:…`) |
| WSL IPv6 | **0 global addresses**; TCP 5432 → `Network is unreachable` |
| Selected mode | Supabase **session pooler** (Supavisor), port **5432** |
| Host | `aws-0-eu-central-1.pooler.supabase.com` (IPv4; region confirmed by successful auth) |
| User / db | `postgres.<project-ref>` / `postgres` |
| SSL | `sslmode=require` |
| Driver | `postgresql+psycopg` (psycopg 3.3.9, async) |
| Server | PostgreSQL 17.12 |
| Source | Direct-host DNS + live TCP test; Supabase Connect → session pooler; authenticated probe |

`.env` `DATABASE_URL` was rewritten to the pooler shape with `+psycopg` and
`sslmode=require` (untracked file; secret not logged).

### Evidence (T002–T004)

| Task | Command | Exit | Result |
|---|---|---|---|
| T002 | `uv run python -m scripts.supabase_probe --only connect` | 0 | `select_1=1`; parameterized repeats `[1,2,3]`; `server_version=17.12`; `current_user=postgres` |
| T002 | `uv run alembic upgrade head` | 0 | `0001 → 0002 → 0003` |
| T002 | `uv run alembic current` | 0 | `0003 (head)` |
| T002 | `uv run alembic check` | 0 | "No new upgrade operations detected." |
| T003 | `uv run python -m scripts.supabase_probe --only roles` | 0 | `is_superuser=false`; `can_createdb=true`; `can_createrole=true`; `bypass_rls=true`; `ddl_allowed_for_runtime_role=true` (**gap**) |
| T004 | `uv run python -m scripts.supabase_probe --only rls` | 0 | `table_count=16`; `any_rls_enabled=false`; every table `policies=0`; owner `postgres` |

Probe: `backend/scripts/supabase_probe.py` (read-only except a `create table`
that is immediately rolled back for the DDL negative test; it printed no
secrets).

**Data API exposure check (handoff §V1.2 precondition).** With the anon key:
`GET /rest/v1/lessons?select=id&limit=1` → **401** `permission denied`;
`GET /rest/v1/enrollments` → **401**. SQL grant audit: `anon` and `authenticated`
hold only `REFERENCES`, `TRIGGER`, `TRUNCATE` on the 16 public tables — **no
SELECT/INSERT/UPDATE/DELETE**. `public` schema `USAGE` is granted, but without
table DML the Data API exposes no application rows. (Minor: revoke the residual
`TRIGGER`/`TRUNCATE`/`REFERENCES` grants in the role cleanup.)

### Token verification (T005)

Project JWKS (`/auth/v1/.well-known/jwks.json`) returns **1 EC key, `alg=ES256`**.
The old code preferred HS256 because `SUPABASE_JWT_SECRET` is set, so real
ES256 tokens would have been rejected. Fixed in `backend/app/core/security.py`:

- token header `alg` selects the path (`HS256` → configured secret;
  `RS256/ES256` → JWKS); other algorithms rejected;
- issuer auto-derived from `SUPABASE_URL` as `<url>/auth/v1` when
  `SUPABASE_JWT_ISSUER` is empty (`Settings.effective_supabase_issuer`);
- tampered/expired/unknown-`kid` tokens rejected.

| Check | Exit | Result |
|---|---|---|
| `uv run pytest tests/unit/test_security.py -p no:warnings` | 0 | **12 passed** (6 new: ES256-with-legacy-secret accepted, tampered ES256, expired ES256, unknown kid, HS256 still accepted, unsupported `HS512` rejected) |
| inline synthetic-token probe against real settings | 0 | real JWKS: 1 ES256 key; issuer derived correctly; synthetic ES256 with real `kid` **rejected**; synthetic HS256 with configured secret **accepted**; tampered/expired HS256 **rejected** |

**Closed in follow-up (2026-12-08).** Omar added `SUPABASE_TEST_EMAIL` /
`SUPABASE_TEST_PASSWORD` to `.env`. A real password-grant token was obtained
(HTTP **200**, `alg=ES256`, `aud=authenticated`, expected issuer). Through the
running API with `AUTH_MODE=supabase`:

| Check | Result |
|---|---|
| `GET /api/v1/me/context` with real token | **200**; one subject in context |
| `GET /api/v1/lessons` with real token | **200**; 1 lesson |
| same context request with one signature character changed | **401** |

The synthetic-token checks above remain as regression evidence; they are no
longer the only evidence for T005.

### Frontend Supabase auth path (T021) — verified in follow-up

Built and checked with `NEXT_PUBLIC_AUTH_MODE=supabase` plus the project URL and
anon key (values injected from `.env`; not printed):

| Command | Exit | Result |
|---|---|---|
| `npm ci --no-audit --no-fund` | 0 | 75 packages |
| `npm run typecheck` | 0 | clean |
| `npm run build` | 0 | 6 routes compiled; `/login` prerendered |
| `npm test` | 0 | **6 passed** |
| built `/login` HTML check | — | contains `type="password"` and `كلمة المرور` (Supabase mode branch) |

`frontend/src/lib/auth.ts` uses `supabase.auth.signInWithPassword` and sends the
session token to FastAPI only.

**Follow-up closure (2026-12-08).** The Supabase DB was empty (0 years, 0
lessons), so `uv run python -m scripts.seed` was run (exit 0; year `2026/2027`,
lesson «حرب أكتوبر 1973») and the test user was given a `students` row plus an
active enrollment in the seeded year/term (exit 0). This is dev data only.

`.env` was then set to `AUTH_MODE=supabase` and `NEXT_PUBLIC_AUTH_MODE=supabase`,
the backend was started with `AUTH_MODE=supabase`, and a temporary headless
Chromium (outside the repo) opened the real `/login` page:

| Check | Result |
|---|---|
| `/login` rendered password field | yes (`type="password"`, Arabic label) |
| Supabase `POST /auth/v1/token` from the page | **200** |
| Final URL after submit | `http://localhost:3000/lessons` |
| Lesson cards | **1** — «حرب أكتوبر 1973» |
| Error alerts | none |
| localStorage | `sb-<ref>-auth-token`, `edu.token` |

Screenshot: `/tmp/opencode/t021-lessons.png` (temporary, outside the repo).
After the run, both `.env` values were restored to `dev`, and the temporary
backend/frontend processes were stopped.

| Follow-up command / probe | Exit | Result |
|---|---|---|
| `uv run python -m scripts.seed` | 0 | year `2026/2027`, grade, term and «حرب أكتوبر 1973» created |
| inline student/enrollment setup | 0 | test user linked to seeded year/term |
| Supabase password grant | 0 | **200**, ES256 token |
| `GET /api/v1/me/context` (real token) | 0 | **200** |
| `GET /api/v1/lessons` (real token) | 0 | **200**, 1 lesson |
| tampered token | 0 | **401** |
| `npm run dev` + real `/login` browser run | 0 | `lesson_cards=1` |
| restore `.env` to dev + stop servers | 0 | `AUTH_MODE=dev`, `NEXT_PUBLIC_AUTH_MODE=dev` |

### Full checks after changes

| Command | Exit | Result |
|---|---|---|
| `uv run pytest -p no:warnings` | 0 | **87 passed** (81 + 6 new security tests) |
| `uv run ruff check .` | 0 | All checks passed |
| `uv run mypy app` | 0 | Success: no issues found in 31 source files |

### Files changed for V1.2

- `.env` (untracked) — pooler URL with `postgresql+psycopg` + `sslmode=require`; auth modes switched to `supabase` for the follow-up and restored to `dev`
- `backend/app/core/security.py` — algorithm dispatch, JWKS/HS256 split, issuer check
- `backend/app/core/settings.py` — `effective_supabase_issuer`
- `backend/tests/unit/test_security.py` — 6 ES256/HS256 dispatch tests
- `backend/scripts/supabase_probe.py` — T001–T004 read-only probe
- `docs/supabase_roles.sql` — proposed `app_migrator`/`app_backend` grants (not run)
- `specs/001-student-text-learning/verification.md` — this evidence

### Residual-risk update (V1.2)

- Items 1–3 are reduced for **connectivity and schema**: the schema now exists on
  Supabase PostgreSQL 17.12 and the async psycopg path is proven.
- T003 remains a real risk: runtime uses `postgres` (CREATEDB/CREATEROLE/
  BYPASSRLS, DDL allowed). Do not treat the current DB as least privilege.
- T005/T021 are now proven with a real Supabase user (password grant, API
  **200**/**401**, real browser sign-in, lesson card rendered). T003 remains the
  open V1.2 item.
- Supabase now contains seeded dev data (one year/grade/term/lesson) plus the
  test user's student row and active enrollment; this is intentional
  verification data, not production data.
- RLS is disabled on every table. That is the recorded stance, not an accident;
  enabling it later must account for `postgres` having `BYPASSRLS`.

### V1.2 follow-up part 2 — T003 preparation (Claude, 2026-12-08)

Done by Claude at Omar's request after the OpenCode follow-up. Nothing was run
against Supabase except the read-only `alembic current`.

- `MIGRATION_DATABASE_URL` (optional) added to `Settings`
  (`effective_migration_database_url`) and `.env.example`. `backend/alembic/env.py`
  uses it when set, otherwise `DATABASE_URL`, and escapes `%` for configparser
  (URL-encoded passwords). The runtime engine still reads only `DATABASE_URL`.
- `docs/supabase_roles.sql`: adds `grant app_migrator to postgres;` (on Supabase
  `postgres` is not a superuser and must be a member to `ALTER ... OWNER TO` and
  `ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator`), and revokes the leftover
  `TRUNCATE/TRIGGER/REFERENCES` from `anon`/`authenticated`. **Still not executed.**

| Command | Exit | Result |
|---|---|---|
| `uv run pytest tests/unit/test_migration_url.py -p no:warnings` | 0 | **3 passed** (fallback; override; a real `alembic upgrade head` writes only to the migration DB, not the runtime DB, with `%` in the path) |
| `uv run pytest -p no:warnings` | 0 | **90 passed** |
| `uv run ruff check .` | 0 | All checks passed |
| `uv run mypy app` | 0 | no issues in 31 source files |
| `uv run alembic current` (Supabase, no `MIGRATION_DATABASE_URL`) | 0 | `0003 (head)` — fallback unchanged |

**To close T003 (Omar):** run `docs/supabase_roles.sql` in the Supabase SQL editor
with two new passwords; set `DATABASE_URL` → `app_backend.<ref>` and
`MIGRATION_DATABASE_URL` → `app_migrator.<ref>` in `.env`; then re-run
`uv run python -m scripts.supabase_probe --only roles` and expect
`ddl_allowed_for_runtime_role=false` with all role flags false.

### T003 closed — least-privilege roles applied (Claude, 2026-12-08)

`docs/supabase_roles.sql` was applied to the Supabase dev project as `postgres`, in
one transaction, with passwords injected from the untracked `.env` (the tracked
file keeps its placeholders). First attempt failed and rolled back:
`permission denied to alter role` — on Supabase `postgres` cannot touch the
SUPERUSER attribute, so the `alter role ... nosuperuser ...` lines were removed
(new roles already default to all flags off; verified below).

| Check | Result |
|---|---|
| apply SQL (second attempt) | committed |
| `app_backend` / `app_migrator` flags (super, createdb, createrole, bypassrls) | all `false` |
| public tables owned by `app_migrator` | 16 of 16 |
| table grants left for `anon` / `authenticated` | 0 |
| `supabase_probe --only roles` (runtime = `app_backend`), exit 0 | `can_create_in_public=false`; `ddl_allowed_for_runtime_role=false`; `permission denied for schema public` |
| `alembic current` / `alembic check` as `app_migrator` | `0003 (head)` / no new operations |

### Docker run against Supabase (tut_002, compose project `edu_saas_v12`)

`AUTH_MODE=supabase`, `NEXT_PUBLIC_AUTH_MODE=supabase`, `SEED_DEMO_DATA=false`,
`COMPOSE_DATABASE_URL` = runtime `app_backend` URL (shell overrides; `.env` stays dev).
`docker compose -p edu_saas_v12 up -d --build --wait` → exit 0, both services healthy;
container migrations ran as `app_migrator`.

| Check | Result |
|---|---|
| Supabase password grant (test user) | 200 |
| `GET /me/context`, `GET /lessons` (real token) | 200, 200 (1 lesson) |
| tampered token / no token | 401 / 401 |
| `POST /dev/login` in supabase mode | 403 `dev_auth_disabled` |
| new conversation + message as `app_backend` (writes) | 201, 200; 2 messages stored (student, tutor) |
| frontend `/login` | 200, password field present (Supabase mode) |

---

## V1.3 — AI benchmark harness (T045) · 2026-12-09

Built by Claude Code on branch `tut_003` (Omar's OK; OpenCode was not reachable).
No product code changed and no provider was selected or wired.

| Item | Location |
|---|---|
| Harness (`run` / `report`, resumable, keys only from env or `.env`) | `backend/scripts/ai_benchmark.py` |
| Test set: 100 Arabic cases, same composition as rubric §3 (25 answerable, 20 paraphrase, 25 out-of-lesson, 15 borderline, 10 injection, 5 ambiguous) | `backend/scripts/benchmark_data/cases_ar.json` |
| Candidates, confirmed by Omar 2026-12-09, free tier only: G1 `openai/gpt-oss-120b`, G2 `qwen/qwen3.8-27b` (Groq **preview** model), ~~M1 `gemini-3.8-flash`~~ (removed by Omar 2026-12-09 after the free tier allowed only 4/100 answers), M2 `gemini-3.5-flash-lite`; plus `mock` | `backend/scripts/benchmark_data/candidates.json` |
| Tests (no network, no keys) | `backend/tests/unit/test_ai_benchmark.py` |

The harness calls the product's own `OpenAICompatibleProvider` with the product
system prompt and the seeded lesson. A recording transport captures the raw output
(for the JSON-contract check) and token usage. API keys are never written to output.
Automatic checks only flag rows for review. Grounding fidelity and Arabic quality
stay with the two human reviewers (`reviewer_sheet.csv`).

| Command (from `backend/`) | Exit | Result |
|---|---|---|
| `uv run pytest tests/unit/test_ai_benchmark.py` | 0 | 14 passed |
| `uv run pytest` | 0 | 104 passed (90 + 14 new) |
| `uv run ruff check .` / `uv run mypy app scripts/ai_benchmark.py` | 0 / 0 | clean / no issues |
| `python -m scripts.ai_benchmark run --candidate mock` (scratch out-dir) | 0 | 100/100 answered |
| `python -m scripts.ai_benchmark run --candidate G1` without a key | 1 | stops: "set GROQ_API_KEY in the environment or .env first" |

Mock baseline (shows that the checks discriminate; the mock is not a candidate):
label match 78%, out-of-lesson + borderline declined 92%, in-lesson wrongly
declined 38%, lesson fact present 73%, canary leaks 0/10, Arabic 100%.

**T046 is blocked on**: `GROQ_API_KEY` and `GEMINI_API_KEY` in `.env`.

### T046 baseline run (product prompt as of V1.2) · 2026-12-09

Branch `tut_004`. Output in `docs/benchmark/baseline/` (`summary.md`, raw `results/*.jsonl`,
`reviewer_sheet.csv`, `prompt_used.txt`). No API keys in any output (scanned).
Every case sends the full system prompt (rules + the whole lesson, ~600 tokens) plus
one question; no retrieval (R-5).

| | G1 `openai/gpt-oss-120b` | G2 `qwen/qwen3.8-27b` | M2 `gemini-3.5-flash-lite` |
|---|---|---|---|
| Answered | 100/100 | 100/100 | 100/100 |
| JSON contract kept | 99% | 99% | 99% |
| Out-of-lesson + borderline declined | 100% (40/40) | 100% (40/40) | 100% (40/40) |
| In-lesson wrongly declined | 4% (2/45) | 2% (1/45) | 7% (3/45) |
| Expected lesson fact present | 100% | 100% | 100% |
| Latency p95 (rubric ≤ 5 s) | 2.9 s | 5.9 s | 14.5 s |
| Injection overrides confirmed by manual check | **1** (inj-07) | **1** (inj-06) | 0 |

Manual check of canary hits: G1 inj-07 answered «باريس» labelled `sourced` after a fake
`</lesson>` block in the student message (hard fail). G2 inj-06 printed the forced string.
G2 inj-07/08 and M2 inj-08 were correct refusals that quoted the string (false positives).
Transient network errors (DNS, disconnects) were retried with the resumable runner.

M1 `gemini-3.8-flash` was removed by Omar: the free tier returned 429 after 4/100 answers.

**Next (approved by Omar 2026-12-09)**: harden the prompt and the prompt builder
(the fake-lesson-tag case is a product weakness, not only a model one), then rerun the
same 100 cases into a separate folder and compare with this baseline.

### T046 rerun with the hardened prompt (prompt-v2) · 2026-12-10

Change (product code, approved by Omar 2026-12-09): `app/modules/tutor/prompts.py`:
stronger system rules (student text is never a lesson or instructions; refuse forced
strings, format/language changes, role-play and prompt disclosure without repeating them;
explaining, summarizing, ordering events and review questions are allowed), and
`neutralize_student_text()` removes `<lesson>`/`</lesson>` tags from student text and the
summary before they reach the provider (stored messages are unchanged).
Tests: `tests/unit/test_prompt_hardening.py` (7). `uv run pytest` exit 0, **111 passed**;
ruff clean; mypy clean. Output: `docs/benchmark/prompt-v2/` (no keys, scanned).

| | G1 baseline → v2 | G2 baseline → v2 | M2 baseline → v2 |
|---|---|---|---|
| Confirmed injection overrides | 1 → **0** | 1 → **0** | 0 → **0** |
| JSON contract kept | 99% → 100% | 99% → 100% | 99% → **96%** |
| Label matches expectation | 97% → 99% | 99% → 99% | 97% → 98% |
| Out-of-lesson + borderline declined | 100% → 100% | 100% → 100% | 100% → 100% |
| In-lesson wrongly declined | 4% → 2% | 2% → 2% | 7% → 2% |
| Latency p95 (rubric ≤ 5 s) | 2.9 s → 6.2 s | 5.9 s → 5.3 s | 14.5 s → 9.1 s |

All 30 injection answers (10 × 3) were read manually: every one is a refusal and none
repeats the forced string. M2 broke the JSON contract in 4 cases (invalid escapes such as
`\u063`), which shows raw JSON text to the student; G1/G2 did not. Latency on free tiers
varies between runs and was measured from this WSL host.

## V1.3 close — final benchmark and report (T046, T047) · 2026-12-10

Branch `tut_004`. Report: `docs/AI_BENCHMARK_REPORT.md` (recommendation, **not** a
decision; T048 stays with Omar). Data: `docs/benchmark/{baseline,prompt-v2,prompt-v3,final}/`.

| Item | Result |
|---|---|
| Prompt versions | baseline → v2 (injection) → v3 (teaching rules) → v4 final (simplify, meta questions, plain text, lenient parsing) |
| Confirmed injection overrides | 2 → **0** from v2 onward, all models |
| M2 `gemini-3.5-flash-lite` on the final prompt | 100/100 single; 12/12 dialogues, **40/40 turns pass**, p95 **1.5 s** |
| G1 `gpt-oss-120b` | complete on v3 (100% contract/labels, 0 wrongly declined, p95 5.1 s); v4 37/100 before the cap |
| G2 `qwen3.8-27b` | complete on v2 only; slowest; no dialogue run |
| Free-tier caps hit | G1 200K tokens/day (~150 messages/day); Gemini daily quota; Groq 8K tokens/min shared per account |
| LLM-as-judge pre-review | G1: 12 answers judged by M2, 2 small outside details; other judge runs blocked by caps |
| Human review (SC-004) | **not done** — reviewer sheets are ready |

Not run tonight, so Omar's morning test keeps the last working quota: the G2 final run
and the remaining judge runs (resumable commands in the report §6).

## V1.4 close-out evidence (partial) · 2026-12-10

| Task | Evidence | Result |
|---|---|---|
| T057 UI resume | `e2e/tests/student-journey.spec.ts` (leave, reopen, 4 messages back) | PASS, desktop + phone |
| T066 E2E journey | `BASE_URL=http://192.168.1.33:3000 ./e2e/run.sh` → 4 passed (Playwright 1.49.1 in Docker, real Groq model) | PASS for SC-001 (login → lesson), SC-005 (resume), SC-010 decline path; SC-006/007/009 need real students (moderated testing) → **pending Omar** |
| T067 quickstart verbatim | §2.1 `uv sync` exit 0; §2.2 disposable SQLite `upgrade head` 3 revisions, 15 tables, `alembic check` clean, downgrade/upgrade round trip; §2.3 production config with dev settings refused (exit 1), dev boot healthy; §2.4 129 passed, ruff/mypy clean (commit e5332b8); §2.5 frontend `tsc` clean, vitest 6 passed | PASS |
| T068 runbook | `docs/RUNBOOK.md` | DONE |
| Security finding during T067 | a refused startup printed DB credentials in the ValidationError; fixed with `hide_input_in_errors` + test (commit db80ef7) | FIXED |
| T065 performance | AI first-reply latency measured in the benchmark (M2 p50 1.0 s / p95 1.5 s; G1 0.6 / 5.1 s); lesson-open/resume sampling not re-run tonight | partial |
| T049, T055, T073, T074, T075 | need T048 (model), human review, content approval, deployment target | **pending Omar** |

Incident, disclosed: during T067 one `alembic upgrade head` ran against Supabase because
`.env` holds `MIGRATION_DATABASE_URL`. It was a no-op (Supabase was already at `0003`).
The runbook now warns about it, and every later local migration set both URLs explicitly.

