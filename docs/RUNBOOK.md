# Deployment & Configuration Runbook (001 T068)

Provider-neutral: the deployment target is still open (001 R-10 / T074). The
steps are build → migrate with the migration role → start with the runtime
role → verify. They are the same on any host that runs containers.

> Verified locally on 2026-12-10 with Docker Desktop 29.9.3 (WSL2):
> `docker compose up -d --build --wait` → both services healthy; E2E 4/4.

## 1. Roles and secrets

| Purpose | Variable | Database role | Rights |
|---|---|---|---|
| API at runtime | `DATABASE_URL` | `app_backend` | data only (DML); `CREATE TABLE` is denied |
| Alembic migrations | `MIGRATION_DATABASE_URL` | `app_migrator` | owns the schema (DDL) |

- The roles are created once with `docs/supabase_roles.sql`. Fill the two password
  placeholders **in a local copy only**; never commit real passwords.
- All values live in the untracked `.env` (template: `.env.example`).
- ⚠️ When `MIGRATION_DATABASE_URL` is set in `.env`, every `alembic` command runs
  against that database. For a local or disposable database, pass **both**
  `DATABASE_URL=… MIGRATION_DATABASE_URL=…` on the command line.
- A failed startup validation never prints configuration values
  (`hide_input_in_errors`); it only names the broken setting.

## 2. Required configuration (production)

| Variable | Value |
|---|---|
| `APP_ENV` | `production` (startup refuses dev settings: dev auth, SQLite, default secrets) |
| `AUTH_MODE` | `supabase` |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | from the Supabase dashboard (issuer is derived from the URL) |
| `DATABASE_URL` | `postgresql+psycopg://app_backend.<ref>:<pw>@<pooler-host>:5432/postgres` |
| `MIGRATION_DATABASE_URL` | same host, user `app_migrator.<ref>` |
| `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY` (`AI_BASE_URL` for Gemini) | the model Omar approves in T048 |
| `CORS_ORIGINS` | the public frontend origin(s) |
| `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_AUTH_MODE=supabase`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | **build-time** frontend values (baked into the bundle) |

Gemini through its OpenAI-compatible endpoint: `AI_PROVIDER=custom`,
`AI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`.
Groq: `AI_PROVIDER=groq` (the base URL is built in).

## 3. Build

```bash
docker compose build            # backend (FastAPI) + frontend (Next.js standalone)
```

Changing any `NEXT_PUBLIC_*` value requires rebuilding the frontend image.

## 4. Migrate (migration role)

```bash
cd backend
uv run alembic upgrade head     # uses MIGRATION_DATABASE_URL when set
uv run alembic current          # expect: <latest> (head)
uv run alembic check            # expect: No new upgrade operations detected
```

The backend container also runs `alembic upgrade head` at start
(`RUN_MIGRATIONS=true`); in production prefer the explicit step above and set
`RUN_MIGRATIONS=false` on the runtime container.

### 4b. After 002 migrations (append-only tables, 002 T055)

The runtime role may append to and read the audit log and the enrollment history,
but never rewrite them. Run once as `postgres` after `0004` is applied:

```sql
revoke update, delete on public.admin_audit_log from app_backend;
revoke update, delete on public.enrollment_history from app_backend;
```

First admin (once, CLI only, never HTTP): `uv run python -m scripts.bootstrap_admin
--user-id <Supabase auth user id> --email <email>`. It prints the target database
before writing; check it.

## 5. Start (runtime role)

```bash
docker compose up -d --wait     # waits for both health checks
curl -s http://<backend>/health # {"status":"ok","env":"production"}
```

`SEED_DEMO_DATA=false` in production: the demo seed is for local use only.

## 6. Verify

| Check | Command | Expect |
|---|---|---|
| Backend tests | `cd backend && uv run pytest` | all pass |
| Lint / types | `uv run ruff check . && uv run mypy app` | clean |
| Frontend | `cd frontend && npm run typecheck && npm test` | clean / pass |
| Browser journey | `BASE_URL=http://<frontend> ./e2e/run.sh` | 4 passed (desktop + phone) |
| Supabase roles | `uv run python -m scripts.supabase_probe --only roles` | runtime cannot create tables |

## 7. Rotate a secret

Change the value in `.env` (or the host's secret store) and restart the
backend: no code change (AI key, DB passwords, Supabase keys). After rotating
a database password, update both URLs that use that role.

## 8. Roll back

1. Redeploy the previous image tag.
2. Only if the new release added a migration: `uv run alembic downgrade -1`
   with the migration role (every migration has a tested downgrade).

## 9. Local demo (no credentials)

```bash
cp .env.example .env && docker compose up --build   # SQLite + mock tutor
```

Open http://localhost:3000 and sign in with `student@example.com` (dev mode).
