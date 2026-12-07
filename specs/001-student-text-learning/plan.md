# Implementation Plan: Student Text-Based Learning Experience

**Branch**: `001-student-text-learning` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-student-text-learning/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command; its definition describes the execution workflow.

## Summary

Deliver the MVP learning loop for one approved historical-event lesson: an
authenticated Egyptian preparatory student resolves their academic context from
their single eligible enrollment, opens a published (immutable) lesson version,
and holds an Arabic text conversation with an AI Tutor that is grounded in that
lesson's approved content — with decline-and-redirect for anything the lesson
does not cover, persisted conversations bound to the exact lesson version, and
the approved memory model (rolling summary every 5 exchanges, last 2–4 messages
on resume, learning profile written only at session end, 15-minute inactivity
timeout).

Technical approach: a **Modular Monolith** with a Python/FastAPI backend
owning business logic, authorization, and AI orchestration; a Next.js/React/
TypeScript frontend that uses Supabase JS **only for authentication** and calls
FastAPI for every application operation; Supabase PostgreSQL (+pgvector) as the
system of record, accessed through SQLAlchemy 2.x async + psycopg3 with
Alembic as the sole owner of schema changes. Conversation memory is served from
a rolling summary plus a short recent-message window — the full transcript is
never loaded into an AI request.

The plan is deliberately thin on infrastructure: one backend service, one
frontend app, one database, no queues, no microservices, no vector retrieval
step unless verification proves it necessary (see [research.md](./research.md)).

## Technical Context

**Language/Version**: Python 3.14.7 is installed (miniconda); Spec Kit runs on
3.14. Backend target **Python 3.12 or 3.13 pinned via `uv`** — 3.14 is newer
than the tested support range of FastAPI/SQLAlchemy/psycopg3 and must be
confirmed before pinning (R-6). Frontend: TypeScript on **Node.js LTS (not yet
installed on this machine)**.

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.x (async),
psycopg3 (asyncpg not selected — psycopg3 is the Supabase-compatible async
driver to verify), Alembic, `uv` for Python tooling; Next.js, React,
TypeScript, Supabase JS (auth only). Test/tooling: pytest, ruff, mypy;
vitest + Playwright for the frontend. AI SDK: provider-agnostic HTTP client
(R-4: provider/model NOT yet chosen — requires Omar's approval).

**Storage**: Supabase PostgreSQL with pgvector (Supabase Auth and Supabase
Storage per approved architecture). Conversation history, summaries, learning
profile, academic structure, and lesson versions live in PostgreSQL. Storage is
for uploaded source documents (R-11).

**Testing**: pytest (unit + integration against a disposable PostgreSQL),
API contract tests generated from the FastAPI OpenAPI document, frontend unit
tests, and one end-to-end journey test (sign in → lesson → conversation →
resume). Constitution VII: tests must be actually executed and reported.

**Target Platform**: Linux server (WSL2 development environment today);
browser-based frontend (desktop + mobile web, RTL).

**Project Type**: web-service + web application (Modular Monolith with a
separate frontend SPA).

**Performance Goals** (planning-level targets, confirm in Phase 0):
lesson open ≤ 2 s p95; AI first reply visible ≤ 5 s p95 for the MVP lesson
size; conversation resume ≤ 3 s p95. These support SC-001/SC-006 rather than
introducing new product requirements.

**Constraints**: Arabic-only UI with correct RTL; text-only interaction; one
published lesson version; transcript readable by the owning student only;
secrets only in environment variables; no service-role key anywhere near the
frontend; Alembic is the only schema-change path.

**Scale/Scope**: MVP — 1 lesson, 1 historical event, hundreds of students,
tens of conversations per student. Small enough that a single backend process
plus one database is sufficient; no horizontal-scaling work in this feature.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle (abridged) | Gate result | How this plan complies |
|---|---|---|---|
| I | Product and user focus, Arabic-first RTL | **PASS** | Arabic-only text UI; RTL verified in E2E; no feature outside `spec.md` |
| II | Curriculum accuracy & content governance | **PASS** | Every lesson read is scoped by curriculum version/year/grade/term/subject; only `published` versions are served; versions immutable — new content = new version; admin approval state machine modeled even though the admin UI is out of scope |
| III | AI safety & learning integrity | **PASS** | Grounding on approved content; decline-and-redirect (FR-016); sourced vs generated vs fictional labelling; no write path from AI to grades/enrollment/progress; orchestration server-side in FastAPI only |
| IV | Architecture & module boundaries | **PASS** | Modular Monolith, one backend, Next.js frontend, Supabase JS for auth only, FastAPI owns logic/authz/orchestration; no microservices, no premature abstraction |
| V | Security & privacy | **PASS** | Backend authorization on every protected operation; JWT validated server-side; transcripts student-only (FR-025); secrets in env, never committed; least-privilege DB role; RLS explicitly not treated as a substitute for backend authz (R-2) |
| VI | Data integrity & versioning | **PASS** | FK + unique constraints for academic relationships; Alembic sole migration owner; lesson versions immutable; conversation pinned to lesson version; multi-step academic writes transactional; no destructive migrations |
| VII | Quality & maintainability | **PASS** | Type hints, Pydantic validation, typed TS, startup config validation, tests for business rules, no claim of passing tests without execution |
| VIII | Delivery & change governance | **PASS** | Phases below are proposals; scope frozen to `spec.md`; no branch/stage/commit without Omar's explicit authorization; conflicts raised as open items in [research.md](./research.md) |

**Gate verdict: PASS — no constitution violations, so Complexity Tracking is
empty by design.**

**Re-check after Phase 1 design (data-model.md, contracts/api.md,
quickstart.md): PASS.** No design element introduces a violation; the only
items needing decisions are recorded as open questions, not as silent choices.

## Project Structure

### Documentation (this feature)

```text
specs/001-student-text-learning/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
│   └── api.md           # API boundary contract for this feature
├── checklists/
│   └── requirements.md  # Spec quality checklist (16/16 passing)
├── spec.md              # Feature specification
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
backend/
├── pyproject.toml               # pinned deps, ruff/mypy/pytest config
├── alembic.ini                  # Alembic = sole schema-change owner
├── alembic/
│   └── versions/                # migrations only (no ad-hoc DDL)
├── app/
│   ├── main.py                  # app factory + startup config validation
│   ├── core/
│   │   ├── settings.py          # Pydantic settings, env-only secrets
│   │   ├── security.py          # Supabase JWT verification, current-user
│   │   └── db.py                # async engine/session, transaction scope
│   ├── modules/
│   │   ├── identity/            # student, enrollment, academic context
│   │   ├── curriculum/          # academic structure, lesson/lesson version
│   │   ├── conversations/       # conversation, messages, memory, sessions
│   │   └── tutor/               # AI orchestration, grounding, memory writes
│   └── api/                     # routers wiring modules to HTTP
└── tests/
    ├── unit/                    # business rules (pure)
    ├── integration/             # rules against disposable PostgreSQL
    └── contract/                # OpenAPI conformance

frontend/
├── package.json
├── next.config.ts
├── src/
│   ├── app/                     # routes: lessons, lesson/[id], conversation
│   ├── components/              # presentational, RTL-aware
│   ├── features/
│   │   ├── auth/                # Supabase JS sign-in ONLY
│   │   ├── lessons/             # lesson list + lesson view (API client)
│   │   └── conversations/       # chat UI, resume, history (API client)
│   └── lib/
│       ├── api.ts               # typed FastAPI client (all app operations)
│       └── supabase.ts          # auth-only Supabase client
└── tests/                       # unit + one E2E journey
```

**Structure Decision**: `backend/` + `frontend/` (web application layout),
chosen because the approved architecture is a FastAPI service plus a Next.js
client. The backend is a **Modular Monolith**: four cohesive modules
(`identity`, `curriculum`, `conversations`, `tutor`) in one deployable, with
explicit interfaces between them and no inter-process communication. `backend`
and `frontend` are packages in one repository; no other top-level projects are
introduced.

## Implementation Phases

> Each phase has an explicit dependency, a verifiable outcome, and no
> phase begins before its predecessor's outcome is demonstrated. Task-level
> breakdown is intentionally **not** done here — that is `/speckit.tasks`.

### Phase 0 — Verification & decisions (blocks everything)

- **Work**: resolve the unknowns in [research.md](./research.md): Supabase
  connection/pooler mode and driver behavior (R-1), DB roles/RLS (R-2), JWT
  validation path (R-3), **AI provider/model selection (R-4, requires Omar's
  explicit approval)**, Python/Node toolchain (R-6), lesson-content storage
  (R-11), deployment target (R-10).
- **Depends on**: nothing (but R-6 needs Node.js installed before Phase 4).
- **Verifiable outcome**: each unknown in `research.md` marked Verified with
  evidence, or converted into an approved decision; AI provider signed off.

### Phase 1 — Design artifacts (this command)

- **Work**: [data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md),
  [quickstart.md](./quickstart.md).
- **Depends on**: spec (done), constitution check (done).
- **Verifiable outcome**: entities/invariants and API boundary published;
  PM/review gate can approve them without reading code.

### Phase 2 — Foundation

- **Work**: scaffold `backend/` and `frontend/`; Pydantic settings with
  startup config validation (names in `quickstart.md`); async DB session +
  transaction helper; Alembic baseline migration for the Phase-1 data model;
  health endpoint; CI-quality local commands (ruff, mypy, pytest) actually run.
- **Depends on**: Phase 0 (toolchain, connection info), Phase 1 (schema).
- **Verifiable outcome**: `alembic upgrade head` on a disposable database
  succeeds; `pytest` and `ruff`/`mypy` run and pass; app boots and validates
  config at startup; no feature UI yet.

### Phase 3 — Identity, enrollment, and academic context

- **Work**: `identity` module — verify Supabase JWT, resolve the student's
  single eligible enrollment for the current academic year (FR-001, FR-024),
  enforce the one-open-enrollment-per-year invariant, return academic context;
  denial paths for no-eligible-enrollment (existing message) and the
  unexpected multi-context case (explicit choice, never merged/auto-selected).
- **Depends on**: Phase 2.
- **Verifiable outcome**: integration tests prove 100% denial of
  out-of-context access (SC-002) and both enrollment edge paths.

### Phase 4 — Lesson read path

- **Work**: `curriculum` module — academic structure, `lesson` +
  immutable `lesson_version` with `published` state; list lessons within
  context; fetch one published version; controlled seed that produces exactly
  one approved+published historical-event lesson version (admin approval UI is
  out of scope — see R-8).
- **Depends on**: Phase 3.
- **Verifiable outcome**: authorized student sees exactly the in-context
  published lesson; unauthorized/unpublished requests return no content
  (SC-002, SC-003).

### Phase 5 — Conversations & persistence

- **Work**: `conversations` module — create/resume conversations pinned to
  one student + one lesson version + original academic context (FR-006…FR-012);
  multiple conversations per lesson; full history persistence; ownership
  authorization on every read (FR-025).
- **Depends on**: Phase 4.
- **Verifiable outcome**: close-and-reopen restores full history and original
  version context (SC-005); non-owner transcript reads refused (SC-010).

### Phase 6 — AI Tutor & memory

- **Work**: `tutor` module — build prompts server-side from approved lesson
  content + rolling summary + last 2–4 messages (FR-013, FR-017, FR-019);
  decline-and-redirect when the lesson does not cover a question (FR-016);
  sourced/generated/fictional labelling; rolling summary refresh every 5
  exchanges (FR-020); learning profile written only at session end (FR-021);
  full transcript never loaded into a request (FR-023); never touches grades/
  enrollment/progress (FR-018).
- **Depends on**: Phase 5 + Phase 0 decision R-4 (provider/model).
- **Verifiable outcome**: 100-sample grounding review passes SC-004 and
  SC-010; memory behavior covered by integration tests for FR-019…FR-023.

### Phase 7 — Session lifecycle, hardening & verification

- **Work**: inactivity timeout (configurable, 15-minute initial target,
  FR-022) and session-end profile write; rate/size limits on student input;
  prompt-injection hardening (student text can never override system/lesson
  grounding); security review against constitution V; performance checks
  against SC-001/SC-006; full E2E journey; deployment/configuration runbook
  from `quickstart.md`.
- **Depends on**: Phase 6.
- **Verifiable outcome**: all 10 success criteria demonstrated with recorded
  evidence; checklist-quality spec still satisfied; ready for `/speckit.analyze`
  then `/speckit.tasks` decomposition.

**Dependency chain**: Phase 0 → Phase 1 → Phase 2 → Phase 3 → Phase 4 →
Phase 5 → Phase 6 → Phase 7. Phase 1 can run in parallel with Phase 0's
non-blocking items; Phase 4/5 are read/persist layers that must not start
before Phase 3's authorization primitives exist.

## Technical Unknowns & Risks

Full detail, impact, and verification steps: [research.md](./research.md).
Highest-impact items that must NOT be silently decided:

| ID | Unknown | Impact | Owner |
|---|---|---|---|
| R-1 | Supabase connection mode (session vs transaction pooler), port, and psycopg3 prepared-statement behavior | **Blocker** for Phase 2 | verify in Supabase project |
| R-2 | App DB role privileges and whether RLS is enabled — RLS must not be treated as authorization | **Blocker** for Phase 3 | verify + Omar/ChatGPT review |
| R-3 | How FastAPI validates Supabase access tokens (JWKS vs shared secret) | **Blocker** for Phase 3 | verify in Supabase auth config |
| R-4 | **AI provider and model selection** (Arabic quality, cost, latency, data handling) | **Blocker** for Phase 6 | **Omar — explicit approval required** |
| R-6 | Python pin (3.12/3.13) and missing Node.js runtime | **Blocker** for Phase 2/4 | environment change, needs approval |
| R-10 | Where FastAPI is deployed (Supabase hosts DB/Auth/Storage only) | Medium — Phase 7 | Omar |
| R-11 | Whether lesson content lives in PostgreSQL or Supabase Storage | Medium — Phase 1/4 | recommend PostgreSQL (R-11) |

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| *None* | Constitution Check passed with no violations | — |
