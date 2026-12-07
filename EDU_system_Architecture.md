# EDU_SAAS — System Architecture & Code Study Guide

> A complete, ordered walkthrough of the `001-student-text-learning` MVP.
> Written so that you can **review the code in the right order**, understand what
> every part does, and then explain the whole system to friends or reviewers.
>
> Read this file with the code open. Every section names the exact files.

---

## 0. How to use this guide

### Four passes

| Pass | Time | What to do | You should be able to… |
|------|------|------------|------------------------|
| 1. Shape | ~30 min | Read §1–§3, run the demo (§21) | explain what the product does and what is intentionally missing |
| 2. Code | ~2–3 h | Follow §4 step by step with the files open, run each verification command | explain any file's responsibility and trace a request end to end |
| 3. Depth | ~1 h | §7–§14 + run the tests | explain the data model, authz, grounding, memory, and lifecycle decisions |
| 4. Teach | ~30 min | §21–§23 | demo it and answer the likely questions without notes |

### The review order in one line

```
README → this §1–3 → core/settings → core/db → models → core/security
      → identity → curriculum → conversations → tutor → main.py
      → tests → frontend (lib → pages) → Docker → decisions
```

The order is **outside-in**: configuration and infrastructure first, then data,
then behaviour, then the surfaces (HTTP, UI). Following it means every file you
read only depends on files you have already read.

### Symbols used

- `✅ verified` — covered by an executed check in this repository
- `🟡 partial` — implemented but verified at one layer only
- `⏳ open` — blocked by a decision or credentials (see `docs/DECISIONS.md`)

---

## 1. The product in one page

**Who**: a preparatory-stage student in Egypt (الصف الثالث الإعدادي).
**What**: reads one approved, published history lesson, then discusses it with an
Arabic tutor. The tutor may only use that lesson. If the student asks about
something outside it, the tutor says so and redirects.

**Why this shape**:

- **Text only** — no voice, uploads, or agents in this MVP.
- **One lesson** — «حرب أكتوبر 1973», seeded, versioned, approved.
- **Student-only transcripts** — the owner is the only reader; a teacher or
  parent cannot read a conversation in this feature.
- **Grounded** — the answer is either traceable to the lesson, explicitly
  rephrased, or a labelled refusal. Never an invented historical fact.

**The five user-visible states**

1. Signed out → login.
2. Signed in but no eligible enrollment → clear refusal, no lesson data.
3. Signed in with a context → lesson list (one lesson).
4. Lesson open → content, version number, start/resume conversation.
5. In conversation → answer + a sourcing label + bounded history.

**Out of scope (do not add casually)**: admin/teacher/parent surfaces, RLS as an
authorization mechanism, multiple lessons, voice, file upload, background jobs,
multi-agent orchestration, payments, and any AI provider selection (R-4).

---

## 2. Big picture architecture

```
┌──────────────────────────┐        HTTPS/JSON        ┌──────────────────────────┐
│  Browser (Next.js 15)    │ ───────────────────────► │  FastAPI (Python 3.12)   │
│  Arabic RTL UI           │ ◄─────────────────────── │  modular monolith        │
│  Supabase JS: auth only  │                          │  authorization + logic   │
└──────────────────────────┘                          └────────────┬─────────────┘
                                                                   │ SQLAlchemy 2 async
                                                                   ▼
                                                      ┌──────────────────────────┐
                                                      │ PostgreSQL (Supabase)    │
                                                      │ SQLite for local demo    │
                                                      └──────────────────────────┘
                                                                   │
                                                      ┌────────────▼─────────────┐
                                                      │ Tutor provider           │
                                                      │ mock (offline) | OpenAI- │
                                                      │ compatible endpoint      │
                                                      └──────────────────────────┘
```

**Why a modular monolith** (approved architecture): one deployable backend with
hard module boundaries (`identity`, `curriculum`, `conversations`, `tutor`). It is
the simplest thing that preserves clean seams: modules own their tables and
services; routers are thin; nothing reaches across a module's repository.

**Why FastAPI owns everything except auth**: Supabase JS is used in the browser
**only** to obtain a token. Every read and write of application data goes through
FastAPI, so authorization and business rules cannot be bypassed by a crafted
client request.

**Why one lesson**: content approval (R-8) is an organisational process, not a UI
feature. The MVP proves the learning loop with one approved lesson; the schema is
already multi-lesson.

---

## 3. Repository map

```
EDU_SAAS/
├── README.md                     overview, demo script, quick start
├── how_to_make_it_work.md        operations runbook (run, switch, rollback)
├── EDU_system_Architecture.md    this study guide
├── docker-compose.yml            local stack (backend + frontend + volume)
├── .env.example                  every external variable, documented
├── docs/
│   ├── DECISIONS.md              engineering decisions + approval items
│   ├── IMPLEMENTATION_CHECKLIST.md   68 tasks with honest status
│   ├── AI_EVALUATION_RUBRIC.md   R-4 benchmark rubric (no provider chosen)
│   ├── api_snapshot.json         real API responses from a full journey
│   └── performance.json          measured local latencies
├── specs/001-student-text-learning/
│   ├── spec.md, plan.md, tasks.md, research.md, data-model.md
│   ├── contracts/api.md          the API contract
│   └── verification.md           Phase 0 evidence + open items
├── backend/
│   ├── pyproject.toml            Python 3.12, deps, ruff/mypy/pytest config
│   ├── alembic.ini, alembic/     migrations (the only schema-change path)
│   ├── Dockerfile, docker-entrypoint.sh
│   ├── app/
│   │   ├── main.py               app factory, lifecycle, error handlers
│   │   ├── models_registry.py    imports every model (Alembic + app metadata)
│   │   ├── api/dev.py            dev-only login
│   │   ├── core/                 settings, db, security, errors, deps, limits
│   │   └── modules/
│   │       ├── identity/         student + enrollment + context
│   │       ├── curriculum/       academic structure + lesson versions
│   │       ├── conversations/    transcripts, memory, sessions, profiles
│   │       └── tutor/            prompts, provider abstraction, offline mock
│   ├── scripts/                  seed, smoke_api, measure_performance
│   └── tests/                    unit · integration · contract
└── frontend/
    ├── Dockerfile, package.json, tsconfig.json, next.config.ts
    └── src/
        ├── app/                  layout, login, lessons, lesson, conversation
        ├── components/           Header, Guard
        └── lib/                  api, auth, types, format (+ tests)
```

Rule of thumb: **if a file changes business rules, it lives in `modules/`. If it
changes the world, it lives in `core/`. If it talks HTTP, it lives in a
`router.py`.**

---

## 4. Guided code review, step by step

Each step: read → understand → run something.

### Step 1 — Configuration (`backend/app/core/settings.py`)

Read `Settings`. Notice:

- Every variable has a safe **development** default; **no production secret has a
  default**.
- `model_config` loads `.env` from the current directory and the repo root.
- `model_validator` enforces production invariants: `AUTH_MODE=supabase`,
  Supabase URL present, non-default `DEV_JWT_SECRET`, non-SQLite database.
- `recent_message_window_min <= max` is validated for every environment.

Try it:

```bash
cd backend
APP_ENV=production uv run python -c "from app.core.settings import Settings; Settings()"
# ValueError: Invalid production configuration: AUTH_MODE must be 'supabase' ...
```

**Understand**: misconfiguration is a boot failure, not a runtime surprise.

### Step 2 — Portable model base (`backend/app/core/base.py`)

- `Base` is the declarative base.
- `TimestampMixin` adds `created_at` / `updated_at`.
- `JSONType` is `JSON` on SQLite and `JSONB` on PostgreSQL.
- `Uuid` is SQLAlchemy's portable UUID type.
- `utcnow()` returns timezone-aware UTC; `aware()` normalises values read back
  from SQLite (which drops `tzinfo`).

**Understand**: the same models run on the demo database and production without
two schema definitions. `aware()` exists because comparing a naive SQLite
datetime with an aware `utcnow()` raises `TypeError` — a real bug that was found
by a test.

### Step 3 — Database (`backend/app/core/db.py`)

- `build_engine`: SQLite gets no pool sizing; PostgreSQL gets pool size and
  `connect_args={"prepare_threshold": None}` so no server-side prepared
  statements are used behind a transaction pooler.
- SQLite gets `PRAGMA foreign_keys=ON` on every connection (otherwise SQLite
  silently ignores FKs — this was essential for the constraint tests).
- `Database.session()` is an **async context manager** (a plain generator here
  caused a 500 in the first smoke test — read the `@asynccontextmanager`).
- `Database.transaction()` commits on success, rolls back on exception.
- `dispose()` closes the engine at shutdown.

**Understand**: one sanctioned way to touch the database, with explicit
transaction boundaries.

### Step 4 — Models (`app/modules/*/models.py`)

Open the three model files and read the constraints, not just the columns.
They are the executable form of `data-model.md`:

- `students.id` equals the auth subject — the client can never choose it.
- `UNIQUE(student_id, academic_year_id)` → one enrollment per year.
- `UNIQUE(lesson_id, version_number)` → immutable version history.
- `UNIQUE(conversation_id, sequence)` → stable message ordering.
- `CHECK` constraints on every status/enum-like column and on `grounding`.
- `ondelete="RESTRICT"` everywhere → history is never cascaded away.

**Understand**: business rules live in the database too, so a bug in application
code cannot silently corrupt invariants.

### Step 5 — Authentication (`backend/app/core/security.py`)

Three verification paths:

1. `auth_mode=dev` → HS256 with `DEV_JWT_SECRET`, audience/issuer `edu-saas-dev`.
2. Supabase with `SUPABASE_JWT_SECRET` → HS256, audience check.
3. Otherwise → fetch `{SUPABASE_URL}/auth/v1/.well-known/jwks.json` (cached one
   hour), pick the key by `kid`, verify RS256 with issuer/audience.

`current_user` depends on `HTTPBearer(auto_error=False)`, so a missing header
becomes the uniform `401 unauthorized` envelope instead of a framework error.

**Understand**: identity comes **only** from a verified token. No endpoint reads
a student id from the body or query string.

### Step 6 — Identity & context (`identity/service.py`, `identity/router.py`)

Flow of `resolve_context`:

1. Find current academic year (`is_current`, newest first, fallback label).
2. Find the student's active/suspended enrollment in that year.
3. None → `404 no_eligible_enrollment`.
4. More than one (an unexpected data condition) → `selection_required` with
   candidates; never auto-pick.
5. Exactly one → load year, grade, term, curriculum version, and the grade's
   subjects → `ResolvedContext`.

`GET /me/context` returns the context plus `subject_ids`; `POST
/me/context/select` validates an `enrollment_id` belongs to the caller (D-5:
stateless).

**Understand**: the academic context is derived server-side from enrollment; the
client cannot widen it.

### Step 7 — Lesson read path (`curriculum/service.py`, `curriculum/router.py`)

`_latest_published_subquery` computes `max(version_number)` per lesson **where
status = published**. The list joins that subquery, filters by the context's
subject ids, and orders by publish time.

`get_published_lesson` distinguishes:

- lesson missing → `404 lesson_not_found`
- lesson in another grade/subject → `403 out_of_academic_context`
- no published version → `404 lesson_not_found`, **no content in the body**

**Understand**: direct links cannot leak content, and old conversations can keep
an old version while the catalogue serves the newest.

### Step 8 — Conversations (`conversations/service.py`)

- `create_conversation` pins `lesson_version_id` to the version the student
  opened, snapshots the academic context, and starts a session immediately.
- `list_for_lesson` joins versions to the lesson, filters by owner.
- `get_owned`: missing → 404, other student → 403.
- `resume_payload`: summary + last 2–4 messages + original version + session
  state. Never the full transcript.
- `page_messages`: keyset pagination on `sequence` (`after_sequence`, `limit`).
- `post_message`: see Step 10.

**Understand**: transcripts are append-only and owned by exactly one student.

### Step 9 — Tutor (`tutor/prompts.py`, `tutor/provider.py`, `tutor/mock.py`)

Prompt anatomy, in order:

```
[fixed system rules]
<lesson title="...">approved content</lesson>
[optional: rolling summary as a system message]
[last 2–4 messages as user/assistant turns]
[student's new question as the final user turn]
```

The output contract is JSON `{"grounding": "...", "answer": "..."}`. `_parse_reply`
accepts all four labels, downgrades unknown labels to `generated`, and falls back
to `generated` for plain text.

`MockGroundedProvider` (the demo default) normalises Arabic (removes tashkeel,
unifies alef/ya/ta-marbuta), tokenises, and scores lesson sentences against the
question. If there is enough overlap it quotes the top two sentences and labels
`sourced`; otherwise it returns a **decline + explanation + redirect** labelled
`declined_redirect`. It never generates a fact — that is the point.

**Understand**: the lesson is server-assembled and fixed; the student's text is
always the last turn. This is the core injection defence.

### Step 10 — One message, one transaction (`conversations/service.py`)

`post_message` order matters:

1. Trim, reject empty (`400`), reject > 2000 chars (`413`).
2. Load the pinned lesson/version.
3. `ensure_session` — if timed out: close it, write the profile once, open a new
   session, commit, return `409 session_expired` (the client retries once).
4. Build the window (summary + last messages).
5. Call the provider **before** inserting anything.
6. Provider failure → `502 tutor_unavailable`, nothing persisted.
7. Insert student message at `max(sequence)+1`, tutor at `+2`.
8. Update `exchange_count`, `last_activity_at`, session activity.
9. Every 5th exchange, refresh the rolling summary from the latest 10 messages.
10. One commit for the whole exchange.

**Understand**: no partial writes; sequence numbers are stable and unique; the
summary covers the latest slice.

### Step 11 — Sessions & profile (`conversations/sessions.py`)

- A session has `started_at`, `last_activity_at`, `ended_at`, `end_reason`,
  `profile_written`.
- `session_deadline = last_activity + SESSION_INACTIVITY_MINUTES` (default 15).
- `write_learning_profile` is guarded by `profile_written`, so repeated end
  triggers produce exactly one update.
- Expiry does **not** delete or hide the conversation: `GET /conversations/{id}`
  still returns summary and recent messages.

**Understand**: the conversation is durable; the session is only an activity
window.

### Step 12 — Memory (`conversations/memory.py`)

- `recent_window` returns up to `max` (4) recent messages — enough to satisfy
  the “at least 2” rule whenever that many exist.
- `refresh_summary_if_due` triggers only when `exchange_count % interval == 0`
  (5 by default), reads the **latest** 10 messages, merges with the previous
  summary, and stores `covered_through_sequence`.

**Understand**: the tutor never receives the full transcript; context cost stays
bounded as a conversation grows.

### Step 13 — HTTP surface (`app/main.py` and routers)

`create_app`:

- sets driver log levels (query params off unless `DATABASE_ECHO`),
- builds the DB and provider in `lifespan`,
- installs the error envelope handlers (`ApiError`, validation),
- adds CORS,
- mounts `/health` and the routers under `/api/v1`,
- imports models through the registry so metadata is complete.

**Understand**: every error looks the same to the client:
`{"error": {"code": "...", "message": "..."}}`.

### Step 14 — Migrations (`alembic/`)

- Async `env.py`, URL from `Settings`, `target_metadata` from the registry,
  `NullPool`, `compare_type=True`, batch mode on SQLite.
- `0001` academic structure + students/enrollments
- `0002` sources, subjects, lessons, versions
- `0003` conversations, messages, summaries, sessions, profiles

```bash
uv run alembic upgrade head
uv run alembic check          # schema drift: must be empty
uv run alembic downgrade base && uv run alembic upgrade head
```

**Understand**: Alembic is the only schema-change path; every change is
reversible.

### Step 15 — Tests (`backend/tests/`)

- `conftest.py` builds an isolated SQLite file per test, an in-process ASGI
  client, dev tokens, and a `seed_world` helper; it also resets the rate limiter.
- `unit/` — mock grounding, token verification, config guards, label parsing.
- `integration/` — context, lessons, conversations, lifecycle, constraints,
  security behaviour.
- `contract/` — OpenAPI paths, auth declarations, error envelope.

**Understand**: the tests are the executable specification. Read the assertion
names first; they read like requirements.

### Step 16 — Frontend (`frontend/src`)

Read in this order: `lib/types.ts` → `lib/api.ts` → `lib/auth.ts` →
`lib/format.ts` → `components` → pages.

- Token in `localStorage`; `Authorization: Bearer` on every request.
- `ApiError` carries the machine code; the UI renders Arabic copy from the code.
- A `409 session_expired` response is retried **once** automatically.
- `Guard` is a UX redirect only; the server still authorises every request.
- All screens are client components because they use the stored token.

**Understand**: Supabase JS is imported in exactly one file (`lib/auth.ts`) and
only for sign-in/out.

---

## 5. Runtime request pipeline

```
HTTP request
  → CORS middleware
  → FastAPI router match
  → dependency: HTTPBearer → current_user → verify_token
  → dependency: get_db → AsyncSession
  → dependency: get_student → upsert student row
  → endpoint: resolve context / read lesson / persist exchange
  → ApiError? → JSON envelope (401/403/404/409/413/429/502)
  → JSON response
  → session closes (no auto-commit; services commit explicitly)
```

Every endpoint except `/health` and dev login requires a bearer token. There is
no endpoint that accepts a user id from the request body.

---

## 6. Configuration & startup

| Setting | Demo default | Production rule |
|---------|--------------|-----------------|
| `APP_ENV` | `dev` | `production` |
| `AUTH_MODE` | `dev` | must be `supabase` |
| `DATABASE_URL` | `sqlite+aiosqlite:///./demo.db` | must not be SQLite |
| `DEV_JWT_SECRET` | insecure default | must be changed |
| `AI_PROVIDER` | `mock` | any approved provider |
| `SESSION_INACTIVITY_MINUTES` | 15 | same |
| `ROLLING_SUMMARY_INTERVAL` | 5 | same |
| `CORS_ORIGINS` | localhost/127.0.0.1:3000 | explicit list only |

Boot sequence (`lifespan`): validate settings → build engine → build provider →
serve. `build_provider` raises if a non-mock provider has no API key, so the app
fails at startup rather than on a student's first question.

---

## 7. Database layer in depth

**Engine differences**

| Concern | SQLite (dev/test) | PostgreSQL (production) |
|---------|-------------------|--------------------------|
| Driver | `aiosqlite` | `psycopg` 3 |
| Pool sizing | none | `pool_size`, `max_overflow` |
| Prepared statements | n/a | `prepare_threshold=None` |
| JSON | `JSON` | `JSONB` |
| UUID | `CHAR(32)` | native `uuid` |
| Foreign keys | PRAGMA per connection | enforced by default |
| Timestamps | naive on read → `aware()` | timezone-aware |

**Transaction discipline**: routers call service functions; services decide the
commit point. `post_message` is the only multi-write path and commits once at the
end.

**Why not `create_all` in the app**: migrations are the schema contract; tests use
`create_all` for speed, and `alembic check` proves the metadata and migrations
agree.

---

## 8. Data model

```
academic_years 1──n curriculum_versions
academic_years 1──n terms
grades         1──n terms
grades         1──n subjects
curriculum_versions 1──n subjects
subjects       1──n lessons
lessons        1──n lesson_versions
source_documents 1──n lesson_versions

students 1──n enrollments ──n 1── academic_years / grades / terms
students 1──n conversations
students 1──1 learning_profiles

conversations n──1 students
conversations n──1 lesson_versions          (pinned version)
conversations 1──n messages                 (append-only)
conversations 1──n conversation_sessions    (activity windows)
conversations 1──1 rolling_summaries
```

**Table purposes**

| Table | Purpose | Key rule |
|-------|---------|----------|
| `students` | app-side student, id = auth subject | never client-supplied |
| `enrollments` | one active/suspended context per year | `UNIQUE(student_id, year)` |
| `academic_years` / `grades` / `terms` | school structure | one `is_current` year |
| `curriculum_versions` | which curriculum for which year | unique label per year |
| `subjects` | subject inside grade + curriculum | unique per context |
| `source_documents` | provenance of content | `approved` status |
| `lessons` | stable lesson identity | unique slug |
| `lesson_versions` | immutable content | `UNIQUE(lesson_id, version)` |
| `conversations` | one student's thread on one version | snapshot stored |
| `messages` | transcript | `UNIQUE(conversation, sequence)` |
| `rolling_summaries` | bounded memory | one row per conversation |
| `conversation_sessions` | activity window | `profile_written` guard |
| `learning_profiles` | per-student aggregate | one row per student |

**Why version-pin conversations**: a published lesson can be improved later, but
a transcript must remain explainable against the exact text the student saw.
The conversation stores `lesson_version_id` and an `academic_context_snapshot`
(JSON) so later enrollment changes do not rewrite history.

---

## 9. Identity & academic context

The identity chain has four links, each testable:

1. **Token** → verified signature, audience, expiry.
2. **Subject** → `students` row upserted on first authenticated request.
3. **Enrollment** → one active/suspended row in the current year.
4. **Context** → year + grade + term + curriculum version + subjects.

Failure modes are explicit, not silent:

| Situation | Response |
|-----------|----------|
| no token / bad token | `401 unauthorized` |
| no eligible enrollment | `404 no_eligible_enrollment` |
| multiple eligible enrollments | `200` with `context_selection_required: true` + candidates |
| chosen enrollment not owned | `400 invalid_context_selection` |

---

## 10. Lesson read path

The catalogue query answers one question: *what is the newest published version
of each lesson in my subjects?*

```
SELECT lesson, version, subject_label
FROM lessons
JOIN lesson_versions ON lesson_versions.lesson_id = lessons.id
JOIN (SELECT lesson_id, MAX(version_number) v
      FROM lesson_versions WHERE status='published'
      GROUP BY lesson_id) latest
  ON latest.lesson_id = lesson_versions.lesson_id
 AND latest.version_number = lesson_versions.version_number
WHERE lessons.subject_id IN (:my_subjects)
```

Access rules are evaluated **before** content is serialised:

- unknown lesson → 404
- lesson outside the student's subject set → 403
- published version missing → 404

No error body ever contains lesson content.

---

## 11. Conversations

**Creation** pins the current published version and snapshots context.

**Ownership** is checked on every route (`get_owned`), not cached in a session, so
a stolen conversation id is useless to another account.

**Resume** returns:

```json
{
  "lesson": {"title": "...", "version_number": 1},
  "academic_context_snapshot": {...},
  "rolling_summary": {"text": "...", "covered_through_sequence": 10},
  "recent_messages": [ ... ≤ 4 ... ],
  "session": {"active": true, "expires_at": "..."}
}
```

**Pagination** uses keyset pagination (`after_sequence`), so a 40-message
transcript can be read page by page without duplicates or skipped rows.

---

## 12. Tutor & grounding

**The invariant**: a fact is either in the approved lesson or it is not stated.

How the code enforces it:

1. The lesson text is inserted by the server into the system prompt in a fixed
   position; the student cannot move it.
2. The model must answer with a JSON label; the parser validates it.
3. Unknown labels are downgraded, never trusted.
4. The offline mock is extractive: it quotes, so it cannot fabricate.
5. Out-of-lesson questions get a decline + redirect, not a guess.
6. A provider error persists nothing and returns `502`.
7. Output is never fed back into authorization, enrollment, or progress: the AI
   cannot change state, only text.

**What "grounding label" means to the student** (frontend mapping):

| Label | Arabic badge | Meaning |
|-------|--------------|---------|
| `sourced` | معلومات من الدرس | direct support in the lesson |
| `generated` | شرح مُعاد صياغته | explanation, not a new fact |
| `declined_redirect` | خارج نطاق الدرس | refused + redirected |
| `fictional_labelled` | مثال توضيحي | explicitly hypothetical |

---

## 13. Memory & session lifecycle

```
conversation created
        │  session starts (active)
        ▼
 message ──► activity updates last_activity_at
   │              │
   │              ├─ every 5 exchanges: summary refresh (latest 10 msgs)
   │              │
   └──────────────┴─ 15 min idle ─► session ends
                                     profile written once
                                     next message returns 409 session_expired
                                     client retries → new session, same transcript
```

Two memories, deliberately different:

- **Rolling summary** — long-term, compressed, refreshed periodically.
- **Recent window** — short-term, exact, 2–4 messages.

The full transcript is never sent to the provider and never returned by resume;
it is readable only through the paginated history endpoint.

---

## 14. Frontend architecture

**Routes** (App Router, all Arabic RTL):

| Route | Purpose |
|-------|---------|
| `/` | redirect based on token |
| `/login` | dev email login or Supabase email/password |
| `/lessons` | context-aware lesson list |
| `/lessons/[id]` | lesson content, version, conversations, start button |
| `/conversations/[id]` | resume banner, chat, labels, composer |

**Data flow**: page → `lib/api.ts` → FastAPI. There is no direct database or
Supabase data call from the browser.

**Error handling**: the client maps API codes to Arabic copy
(`lib/format.ts`), so a backend message change does not break the UI. `401`
should send the user back to login; `409 session_expired` retries once
automatically; `429` shows the retry hint; `502` asks the student to try again.

**RTL**: `layout.tsx` sets `<html lang="ar" dir="rtl">`; CSS uses logical flow
(start/end), so the layout mirrors without a second stylesheet.

**State**: intentionally simple — `useState` + `useEffect`, no global store. The
server is the source of truth; the UI caches only the current screen.

---

## 15. API catalogue

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/health` | no | liveness, no DB reads |
| POST | `/api/v1/dev/login` | no | dev-only token (refused in production) |
| GET | `/api/v1/me/context` | yes | resolve academic context |
| POST | `/api/v1/me/context/select` | yes | validate explicit enrollment choice |
| GET | `/api/v1/lessons` | yes | published lessons in context |
| GET | `/api/v1/lessons/{id}` | yes | lesson content, 403/404 rules |
| GET | `/api/v1/lessons/{id}/conversations` | yes | caller's conversations for a lesson |
| POST | `/api/v1/lessons/{id}/conversations` | yes | start a conversation (pins version) |
| GET | `/api/v1/conversations/{id}` | yes | resume payload |
| GET | `/api/v1/conversations/{id}/messages` | yes | paginated history |
| POST | `/api/v1/conversations/{id}/messages` | yes | send a message, get a reply |

**Error envelope**

```json
{"error": {"code": "out_of_academic_context", "message": "هذا الدرس خارج نطاقك الدراسي."}}
```

Codes used: `unauthorized`, `forbidden`, `no_eligible_enrollment`,
`out_of_academic_context`, `lesson_not_found`, `conversation_not_found`,
`not_conversation_owner`, `session_expired`, `message_too_large`,
`empty_message`, `rate_limited`, `tutor_unavailable`, `validation_error`,
`invalid_context_selection`, `context_selection_required`.

---

## 16. Security model

| Threat | Control | Test |
|--------|---------|------|
| Forged/expired token | signature + audience + expiry verification | `test_security.py` |
| Identity spoofing in body | identity only from token | design + endpoint tests |
| Reading another student's transcript | ownership check per request | `test_transcript_is_owner_only` |
| Reading an unpublished/foreign lesson | 403/404 before content | `test_lessons.py` |
| Tenant/context escape | subject filter from enrollment | `test_out_of_context_lesson_returns_403` |
| Prompt injection | fixed system prompt, question last, output contract | `test_security_behavior.py` |
| Data leakage in logs | driver query logging off unless echo | `test_message_content_is_never_logged` |
| Secret leakage in responses | no secret serialisation | `test_no_secrets_in_api_responses` |
| Abuse | 20 msg/min + 2000-char cap | `test_lifecycle.py` |
| Misconfiguration in production | startup validation | `test_security.py` |

**Defence in depth**: the database constraints (FKs, unique keys, CHECKs) protect
invariants even if an application path is wrong.

---

## 17. Testing strategy & evidence

| Layer | Files | What it proves |
|-------|-------|----------------|
| Unit | `test_mock_provider`, `test_security`, `test_provider_parsing` | grounding logic, tokens, config guards, label contract |
| Integration | `test_identity`, `test_lessons`, `test_conversations`, `test_lifecycle`, `test_constraints`, `test_security_behavior` | full request paths and database invariants |
| Contract | `test_openapi_contract` | the documented API shape exists and is protected |
| Live smoke | `scripts/smoke_api.py` | 13/13 checks on a running server; writes `docs/api_snapshot.json` |
| Performance | `scripts/measure_performance.py` | measured latency, not claims |
| Frontend | `format.test.ts`, `tsc`, `next build` | UI helpers, types, production build |

**Fixtures you should understand** (`tests/conftest.py`):

- `settings` — isolated SQLite file, dev auth, mock provider, `.env` ignored.
- `database` — creates schema with `create_all`, disposes after.
- `app` — builds the real app factory but injects the test database/provider.
- `client` — `httpx.ASGITransport`, no network, fast.
- `seed_world` — one year/grade/term/subject/lesson/student/enrollment.
- `publish_new_version`, `expire_session` — time- and version-related scenarios.

Run:

```bash
cd backend
uv run pytest -q          # 65 passed
uv run ruff check app tests scripts
uv run mypy app
```

---

## 18. Docker & deployment

**Backend image** (`backend/Dockerfile`): `uv` + Python 3.12 slim; dependency
layer cached separately; entrypoint runs `alembic upgrade head`, optionally seeds,
then starts uvicorn. Healthcheck hits `/health`.

**Frontend image** (`frontend/Dockerfile`): multi-stage Node 22; build-time
`NEXT_PUBLIC_*` args; runtime uses Next.js standalone output (`node server.js`),
running as the non-root `node` user.

**Compose** (`docker-compose.yml`): backend on 8000, frontend on 3000, a named
volume for SQLite, `depends_on: service_healthy`. Override `COMPOSE_DATABASE_URL`
to point at Supabase.

**Hosting (R-10) is intentionally undecided**; nothing in the code assumes a
vendor. Deployment steps and caveats are in `how_to_make_it_work.md` §4.

---

## 19. Operations you will actually use

```bash
# schema
uv run alembic upgrade head
uv run alembic check
uv run alembic downgrade base

# demo data
uv run python -m scripts.seed

# live checks
uv run python -m scripts.smoke_api --base-url http://127.0.0.1:8000
uv run python -m scripts.measure_performance --rounds 10
```

Backups, rollback, provider switching, and troubleshooting: `how_to_make_it_work.md`.

---

## 20. Decisions & trade-offs (short version)

| Decision | Trade-off |
|----------|-----------|
| Modular monolith | fewer moving parts; module discipline is by convention |
| Backend owns all data access | one more hop than direct Supabase, but one authorization boundary |
| SQLite for dev | fast zero-setup; PostgreSQL behaviour must be re-verified (D-9) |
| Immutable lesson versions | no in-place edits; storage grows slowly |
| Bounded memory (summary + window) | less context than full transcript; predictable cost |
| Mock provider by default | demo needs no key; AI quality unmeasured (D-3) |
| Dev auth mode | runnable demo; guarded by production validation (D-2) |
| Stateless context selection | no schema change; no persistent choice (D-5) |
| In-process rate limit | simple; per-worker only (D-12) |

Full reasoning and approval status: `docs/DECISIONS.md`.

---

## 21. Demo script & likely questions

### The 3-minute demo

1. **Say what it is**: "An Arabic tutor for one approved history lesson, grounded
   in that lesson, with student-only transcripts."
2. **Sign in** → point out that the account resolves one academic context; there
   is no context picker because the data has exactly one enrollment.
3. **Open the lesson** → point at the version number and say content is immutable;
   conversations pin the version they started on.
4. **Ask an in-lesson question** → point at the «معلومات من الدرس» badge and the
   quoted sentence.
5. **Ask an out-of-lesson question** → point at «خارج نطاق الدرس» and read the
   redirect aloud. This is the product's promise.
6. **Reopen the conversation** → show the summary and last messages; explain
   that the full transcript is never sent to the model.
7. **Mention the 15-minute session** → expiry ends the session, writes the
   profile once, and the conversation remains resumable.
8. **Show the evidence** → 65 backend tests, 6 frontend tests, 13/13 live checks,
   `api_snapshot.json`, `performance.json`.

### Questions friends will ask (and answers)

**Q: Why not let the model answer freely? It knows history.**
A: Because a confident wrong fact is worse than a refusal in education. The
product's promise is traceability: every answer is sourced, rephrased, or
refused.

**Q: Does the model actually refuse?**
A: The mock provider refuses deterministically by construction (extractive, no
generation). A real provider is instructed and output-validated, and the rubric
measures refusal compliance on 25 out-of-lesson samples before approval.

**Q: What if a student tries prompt injection?**
A: The lesson and rules are server-assembled before the student's turn, the
question is always last, output must match the label contract, and tests cover
direct override and role-play attempts. The AI can never change grades,
enrollment, or data.

**Q: Can a teacher or parent read the transcript?**
A: Not in this feature. Ownership is checked per request; there is no
teacher/parent surface at all.

**Q: Why FastAPI if Supabase can serve data?**
A: Authorization and business rules must be enforced somewhere a client cannot
bypass. FastAPI is that single boundary; Supabase is the database and auth.

**Q: What happens if the lesson changes?**
A: New content is a new published version. Old conversations keep their pinned
version and context snapshot.

**Q: How do you keep costs predictable?**
A: Never send the transcript; send a rolling summary plus 2–4 messages, refresh
the summary every 5 exchanges, and cap input size.

**Q: How is this tested without an AI model?**
A: The provider interface is replaced by a deterministic mock. Prompt assembly,
persistence, labels, refusal, lifecycle, authorization, and rollback are all
tested independently of the model.

**Q: Is it production-ready?**
A: No. Supabase behaviour, the AI provider, and content approval are open
decisions (D-1…D-4). The demo is ready; production is gated.

**Q: How do you roll back?**
A: `alembic downgrade base` (or `-1`), delete the local database, remove `.env`.
Migrations only touch this feature's tables.

**Q: Why SQLite? Isn't that a toy?**
A: It is the local demo/test database only. The same models and migrations run on
PostgreSQL; production refuses to start on SQLite.

**Q: What is the biggest risk?**
A: Treating the demo as finished. The honest risks are: unverified Supabase
paths, unmeasured AI quality, and demo-only lesson content.

---

## 22. Self-test: can you explain these?

1. Trace a message from the browser to the database and back. Name every file.
2. Why does the conversation store `lesson_version_id` *and* a context snapshot?
3. Why is `prepare_threshold=None` set for PostgreSQL?
4. What exactly happens at the 15-minute boundary?
5. Where is the student's question placed in the prompt, and why?
6. Which three checks run before lesson content is returned?
7. What prevents a duplicate message sequence under concurrent sends? (Answer:
   the unique constraint; the MVP is single-writer, which is a documented limit.)
8. Why is the summary refreshed from the *latest* 10 messages, not the first 10?
9. What is the difference between `sourced` and `generated`?
10. What does the frontend do on `409 session_expired`?
11. Which endpoint would you attack first as a malicious student, and what stops
    you?
12. What must be filled in `.env` before the production startup check passes?
13. How would you add a second lesson without changing the schema?
14. Why is the rate limiter's current design insufficient at scale?
15. Which tasks remain open before you can call the feature complete?

(Answers are in §4–§13 and `docs/DECISIONS.md`.)

---

## 23. Glossary

| Term | Meaning here |
|------|--------------|
| **Academic context** | year + grade + term + curriculum version + subjects |
| **Enrollment** | the link between a student and one academic year |
| **Lesson version** | immutable published content row |
| **Grounding** | whether an answer is supported by the lesson |
| **Decline & redirect** | refuse an out-of-lesson question and point back to the lesson |
| **Rolling summary** | compressed memory refreshed every 5 exchanges |
| **Session** | an activity window inside a conversation |
| **Learning profile** | per-student aggregate written once per ended session |
| **R-4 / R-8 / R-10** | open governance decisions: AI provider / content approval / hosting |

---

## 24. Where to extend next (in order, after approvals)

1. **Close Phase 0** (Supabase connection, roles, RLS stance, real token check).
2. **Decide R-4** and run the 100-sample benchmark; implement only the approved
   provider configuration.
3. **Curriculum approval** of real lesson content (R-8); replace the seed.
4. **A shared rate-limit store** when running more than one worker.
5. **Browser end-to-end tests** for the resume journey.
6. **More lessons** — no schema change needed; the seed script grows into a
   content pipeline.
7. **Only then** consider teacher/parent surfaces, voice, or multi-agent flows —
   each is a new feature with its own spec, not an extension of this one.

---

### Final reminder

The point of this system is not the chatbot. It is the **boundary**: a student can
learn inside an approved text, and the software can prove what it said and why.
Every design choice in this repository serves that boundary.
