# Tasks: Student Text-Based Learning Experience

**Input**: Design documents from `/specs/001-student-text-learning/`

**Prerequisites**: [plan.md](./plan.md) (required), [spec.md](./spec.md) (required), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md), [quickstart.md](./quickstart.md), `AGENTS.md`, `.specify/memory/constitution.md`

**Tests**: Included — `spec.md` requires verifiable outcomes (SC-001…SC-010) and
Constitution VII requires tests for meaningful behavior that are actually executed.

**Scope lock**: text-only; exactly one approved historical-event lesson;
student-only transcript access; no voice, animation, multi-agent orchestration,
teacher/parent/admin dashboards, lesson authoring UI, or other future-role
features. Any expansion requires a separately approved change.

## Format

- `- [ ] **Tnnn**` — unique task ID, never reused.
- **Outcome** — the expected result.
- **Depends** — task IDs that must be complete first (`—` = none).
- **Done when** — objective, checkable completion criterion.
- **Gate** — one or more of:
  - `[EXT]` external environment check (Supabase project, provider, toolchain)
  - `[APPROVAL]` requires Omar's explicit approval before proceeding
  - `[P]` may run in parallel with other tasks in the same block (different files, no dependency)

**Path conventions** (per [plan.md](./plan.md) source layout):
`backend/app/…`, `backend/alembic/…`, `backend/tests/…`,
`frontend/src/…`, `frontend/tests/…`.

---

## Phase 0 — Verification & Decisions (BLOCKS PHASE 2)

**Goal**: eliminate every technical unknown that could invalidate the plan.

**Gate rule (mandatory)**: **no Phase 2 task may start** until T001–T008 are
complete, their evidence is recorded in `specs/001-student-text-learning/verification.md`,
and T010 (gate review) has passed. Phase 0 tasks change no product behavior and
must not be skipped, reordered to fit a schedule, or marked done on assumption.

**Independent test**: a reviewer can read `verification.md` and see, for every
item, the actual command/output or setting observed — not a claim.

### Connection, driver, and database model

- [ ] **T001** — Determine the Supabase PostgreSQL connection mode the backend will use (direct/session vs transaction pooler), including host, port, and `sslmode`, and record why that mode was chosen.
  - **Outcome**: one documented connection decision (R-1) with the connection-string shape recorded **without secrets**.
  - **Depends**: —
  - **Done when**: `verification.md` states the selected mode/port/`sslmode` and the exact source of that information.
  - **Gate**: `[EXT]`

- [ ] **T002** — Verify SQLAlchemy 2.x async + psycopg3 behavior against the mode chosen in T001 (prepared statements / statement cache / session state), and record any required driver setting.
  - **Outcome**: confirmed driver configuration, or a documented blocker that forces a different mode or driver.
  - **Depends**: T001
  - **Done when**: a real connect + `SELECT 1` + one parameterized repeat query succeeds on the chosen path, with the command and result recorded.
  - **Gate**: `[EXT]`

- [ ] **T003** — Audit database roles and privileges: the least-privilege runtime role, the separate migration role, and the grants each needs.
  - **Outcome**: role model documented; runtime role confirmed unable to perform schema changes (R-2).
  - **Depends**: T001
  - **Done when**: each role's grants are listed and a negative check (runtime role cannot run DDL) is recorded.
  - **Gate**: `[EXT]`

- [ ] **T004** — Audit whether RLS is enabled on any existing schema and record the project stance: backend authorization is mandatory, RLS is defense-in-depth only.
  - **Outcome**: explicit statement that no endpoint relies on RLS for authorization (R-2).
  - **Depends**: T003
  - **Done when**: `verification.md` records per-table RLS state (or "no application tables yet") and the defense-in-depth statement.
  - **Gate**: `[EXT]`

### Authentication

- [ ] **T005** — Verify how FastAPI will validate Supabase access tokens (JWKS/issuer/audience vs project JWT secret) and confirm the frontend can supply that token.
  - **Outcome**: one documented verification path (R-3), including the settings names required by `backend/app/core/settings.py`.
  - **Depends**: —
  - **Done when**: a real token from the Supabase project is validated once (accepted) and a tampered/expired token is rejected once, with results recorded.
  - **Gate**: `[EXT]`

### Toolchain

- [ ] **T006** — Confirm the backend Python version to pin (3.12 or 3.13) and that FastAPI, SQLAlchemy 2.x async, psycopg3, Alembic, pytest, ruff, and mypy all install and import cleanly on it under `uv`.
  - **Outcome**: pinned Python version with a reproduced install/import result (R-6).
  - **Depends**: —
  - **Done when**: a clean `uv venv` + install + import check succeeds and the exact version and command are recorded.
  - **Gate**: `[EXT]`

- [ ] **T007** — Install a Node.js LTS runtime and the chosen package manager, then verify `node`, the package manager, and a clean dependency install work.
  - **Outcome**: a working frontend toolchain (R-6).
  - **Depends**: —
  - **Done when**: `node --version` and the package-manager version are recorded and a trivial install succeeds.
  - **Gate**: `[APPROVAL]` — installing a runtime modifies the environment and needs Omar's go-ahead; also `[EXT]`

### Gate close-out

- [ ] **T008** — Write `specs/001-student-text-learning/verification.md` consolidating T001–T007 results with commands/outputs and any residual risk.
  - **Outcome**: single auditable Phase 0 evidence record.
  - **Depends**: T001, T002, T003, T004, T005, T006, T007
  - **Done when**: every Phase 0 item has an entry marked verified/failed, and failures are explicitly listed as blockers.
  - **Gate**: —

### AI decision input (no provider is chosen here)

- [ ] **T009** — Draft the AI evaluation rubric and candidate shortlist for R-4: Arabic quality/age-appropriateness, decline-and-redirect compliance, latency, cost at MVP volume, and student-data handling terms.
  - **Outcome**: a rubric and candidate list ready for the Phase 6 benchmark, with **no provider or model selected**.
  - **Depends**: —
  - **Done when**: rubric and candidate list exist and are reviewable without any code or credentials.
  - **Gate**: —

- [ ] **T010** — Phase 0 gate review: confirm all mandatory checks pass, blockers are cleared, and Phase 2 is authorized.
  - **Outcome**: written go/no-go decision.
  - **Depends**: T008, T009
  - **Done when**: the decision is recorded in `verification.md`; if any check failed, Phase 2 stays blocked.
  - **Gate**: `[APPROVAL]` — Omar/ChatGPT review

**Checkpoint**: Phase 0 complete → Phase 2 may begin. No Phase 2 work earlier.

---

## Phase 2 — Foundation

**Goal**: a bootable, testable skeleton with schema ownership, configuration
validation, and quality gates — no product features yet.

**Independent test**: `alembic upgrade head` on a disposable database, boot with
valid config, deliberate boot failure with missing config, and passing
ruff/mypy/pytest and frontend typecheck — all actually executed.

- [ ] **T011** — Scaffold `backend/` with `pyproject.toml` (pinned Python from T006, uvicorn/fastapi/sqlalchemy/psycopg/alembic/pydantic-settings, plus ruff/mypy/pytest dev deps) and the module package layout from `plan.md`.
  - **Outcome**: installable backend package, no application logic.
  - **Depends**: T006, T010
  - **Done when**: `uv sync` succeeds and `backend/app/__init__.py` imports cleanly.
  - **Gate**: `[P]`

- [ ] **T012** — Implement `backend/app/core/settings.py` with Pydantic settings for the variable names in `quickstart.md` §1, validated at startup so the app refuses to boot on missing/malformed values.
  - **Outcome**: env-only configuration with fail-fast validation; no secret defaults.
  - **Depends**: T011, T001, T005
  - **Done when**: boot with complete config succeeds; boot with a missing required var exits non-zero with a clear message.
  - **Gate**: —

- [ ] **T013** — Implement `backend/app/core/db.py`: async engine, session factory, and a transaction-scope helper, configured for the connection mode and driver settings from T001/T002.
  - **Outcome**: one sanctioned database access path for all modules.
  - **Depends**: T011, T012, T002
  - **Done when**: a scripted connect + `SELECT 1` inside the session helper succeeds and the pool settings match the T001 decision.
  - **Gate**: —

- [ ] **T014** — Initialize Alembic in `backend/alembic/` with async `env.py` bound to the same settings, and confirm the migration role is the one used for `upgrade`.
  - **Outcome**: Alembic is the only schema-change path (Constitution VI).
  - **Depends**: T013, T003
  - **Done when**: `alembic current` runs against the database and no other DDL path exists in the repo.
  - **Gate**: —

- [ ] **T015** — Write migration 001: academic reference tables (`AcademicYear`, `Grade`, `Term`, `Subject`, `CurriculumVersion`) and `Student`/`Enrollment` with the `UNIQUE(student_id, academic_year_id)` constraint and restrictive deletes.
  - **Outcome**: identity/academic schema matching [data-model.md](./data-model.md) §2.
  - **Depends**: T014
  - **Done when**: upgrade succeeds from empty, downgrade+upgrade round-trips on a disposable DB, and the unique constraint is proven by an insert-failure test.
  - **Gate**: —

- [ ] **T016** — Add `GET /health` (no auth, no data) and wire the app factory in `backend/app/main.py`.
  - **Outcome**: liveness/readiness signal for local and future deployment checks.
  - **Depends**: T012
  - **Done when**: running the app returns 200 with a minimal body, and the endpoint reads nothing from the database.
  - **Gate**: `[P]`

- [ ] **T017** — Configure and actually run ruff, mypy, and pytest against the skeleton; fix what they report.
  - **Outcome**: working quality gates before feature code arrives.
  - **Depends**: T011
  - **Done when**: the exact commands and exit codes (0) are recorded; any skipped checks are reported as skipped.
  - **Gate**: `[P]`

- [ ] **T018** — Create `backend/.env.example` containing variable **names** from `quickstart.md` §1 with empty values, and confirm `.gitignore` already excludes real env files.
  - **Outcome**: onboarding without secret leakage.
  - **Depends**: T012
  - **Done when**: the file lists every name used by settings, contains no values, and is not ignored by git.
  - **Gate**: `[P]`

- [ ] **T019** — Scaffold `frontend/` as a Next.js + TypeScript app with an Arabic, RTL-aware layout shell (`dir="rtl"`, `lang="ar"`), and no business screens yet.
  - **Outcome**: runnable frontend shell.
  - **Depends**: T007, T010
  - **Done when**: `next build` (or dev server) runs and the shell renders right-to-left Arabic.
  - **Gate**: `[P]`

- [ ] **T020** — Add frontend tooling (typecheck/lint/test scripts) and a typed API client skeleton in `frontend/src/lib/api.ts` that attaches the auth token to `/api/v1` requests and maps the error envelope.
  - **Outcome**: single place through which all application data flows (Supabase JS is not a data client).
  - **Depends**: T019
  - **Done when**: typecheck and unit tests pass, and the client has no Supabase data imports.
  - **Gate**: `[P]`

- [ ] **T021** — Implement sign-in via Supabase JS **only** (no data reads/writes through Supabase) in `frontend/src/features/auth/`, and hand the access token to the API client.
  - **Outcome**: authenticated frontend that talks to FastAPI for all application operations.
  - **Depends**: T019, T020, T005
  - **Done when**: after sign-in, a request to `GET /api/v1/me/context` carries a bearer token; a grep proves Supabase usage is confined to auth.
  - **Gate**: `[EXT]` (needs the Supabase project)

**Checkpoint**: skeleton verified → Phase 3.

---

## Phase 3 — Identity, Enrollment & Academic Context (US1 foundation)

**Goal**: verified student identity and the single eligible academic context.

**Independent test**: a seeded student resolves exactly one context; a student
with no eligible enrollment gets the defined denial; out-of-context requests are
refused at the API boundary.

- [ ] **T022** — Implement token verification in `backend/app/core/security.py` using the T005 path, plus a FastAPI dependency that yields the authenticated student identity derived **only** from the verified token.
  - **Outcome**: no endpoint accepts a client-supplied identity (Constitution V).
  - **Depends**: T012, T005, T010
  - **Done when**: valid token → identity; missing/invalid/expired token → 401; a request supplying a body/query student id cannot change the resolved identity.
  - **Gate**: —

- [ ] **T023** — Implement the `Student` model, repository, and upsert-on-first-authenticated-request in `backend/app/modules/identity/`.
  - **Outcome**: application-side student record keyed by Supabase user id.
  - **Depends**: T015, T022
  - **Done when**: first request creates exactly one row, later requests do not duplicate, and the id matches the token subject.
  - **Gate**: `[P]`

- [ ] **T024** — Implement enrollment resolution in `backend/app/modules/identity/`: select the single eligible enrollment for the current academic year (active/suspended), enforce one-open-enrollment-per-year, and return a context or a typed refusal for none/multiple.
  - **Outcome**: FR-001/FR-002/FR-024 behavior in one testable service.
  - **Depends**: T023
  - **Done when**: unit tests cover single-open, none, closed-only, and unexpected-multiple (no auto-selection, no merging).
  - **Gate**: —

- [ ] **T025** — Implement `GET /api/v1/me/context` per [contracts/api.md](./contracts/api.md), including `404 no_eligible_enrollment` and `context_selection_required: true` for the unexpected-multiple case.
  - **Outcome**: the frontend's single source of academic context.
  - **Depends**: T024
  - **Done when**: integration tests assert the 200 shape and both denial/selection responses.
  - **Gate**: —

- [ ] **T026** — Implement `POST /api/v1/me/context/select` to record the student's explicit choice when selection is required, rejecting choices outside their own eligible set.
  - **Outcome**: deterministic resolution without server-side guessing.
  - **Depends**: T025
  - **Done when**: a valid choice persists and is returned by the next context request; an ineligible choice is rejected.
  - **Gate**: —

- [ ] **T027** — Write authorization + contract tests for the identity surface, including the SC-002 baseline (no context ⇒ no lesson data available by any identity route).
  - **Outcome**: evidence-backed authorization behavior before lessons exist.
  - **Depends**: T025, T026
  - **Done when**: tests run green with recorded exit code, and an unauthenticated/foreign-identity request is refused.
  - **Gate**: `[P]`

**Checkpoint**: identity verified → Phase 4.

---

## Phase 4 — Lesson Read Path (US1)

**Goal**: exactly one published, immutable, versioned lesson readable inside the
student's context and nowhere else.

- [ ] **T028** — Write migration 002: `SourceDocument`, `Lesson`, `LessonVersion` with `UNIQUE(lesson_id, version_number)`, the `draft→approved→published` status field, and the indexes from [data-model.md](./data-model.md) §4.
  - **Outcome**: versioned content schema.
  - **Depends**: T015
  - **Done when**: upgrade succeeds; a duplicate version number is rejected; no cascade delete of lesson history.
  - **Gate**: —

- [ ] **T029** — Implement the `curriculum` module models and read-only repository: published lesson versions filtered by subject/context, plus the immutability guard (no update/delete path for `approved`/`published` rows).
  - **Outcome**: one query surface for lesson reads.
  - **Depends**: T028
  - **Done when**: repository tests show published-only results and that no code path mutates a published row.
  - **Gate**: —

- [ ] **T030** — Implement `GET /api/v1/lessons` scoped to the caller's active context, returning only published versions.
  - **Outcome**: FR-003/FR-004/FR-005 list behavior.
  - **Depends**: T029, T025
  - **Done when**: a student sees exactly the one seeded published lesson; another context/grade sees none.
  - **Gate**: —

- [ ] **T031** — Implement `GET /api/v1/lessons/{lesson_id}` with `403 out_of_academic_context` and `404 lesson_not_found` for unpublished/nonexistent lessons and **no content in the error body**.
  - **Outcome**: zero leakage on direct-link access (SC-002).
  - **Depends**: T030
  - **Done when**: tests assert both status codes, empty error payloads, and denial for a suspended enrollment per existing rules.
  - **Gate**: —

- [ ] **T032** — Build the controlled seed path that creates exactly one approved + published historical-event lesson version (using the same constraints the future admin workflow will use), after confirming the R-8 approach.
  - **Outcome**: the MVP's single lesson, reproducibly seeded.
  - **Depends**: T029
  - **Done when**: a fresh database seeded via the documented command yields exactly one published lesson version and re-running it creates no duplicates; confirmation of R-8 is recorded.
  - **Gate**: `[APPROVAL]` — confirm the seed-vs-admin-UI recommendation (R-8)

- [ ] **T033** — Write backend tests for the lesson read path: published-only, out-of-context denial, suspended enrollment, immutability, and contract conformance with `contracts/api.md`.
  - **Outcome**: SC-002/SC-003 evidence at the API layer.
  - **Depends**: T030, T031, T032
  - **Done when**: all tests run green with the command and exit code recorded.
  - **Gate**: `[P]`

- [ ] **T034** — Build the frontend lesson list at `frontend/src/features/lessons/` using the API client, with an Arabic RTL list and the existing no-enrollment message path.
  - **Outcome**: US1 first half in the UI.
  - **Depends**: T033, T021
  - **Done when**: a signed-in seeded student sees the one lesson; a student with no eligible enrollment sees the defined message and no lesson list.
  - **Gate**: —

- [ ] **T035** — Build the lesson view at `frontend/src/app/lesson/[id]/` rendering the published content and its context, with denied/unpublished states handled by the API error codes.
  - **Outcome**: US1 complete — student opens the authorized lesson.
  - **Depends**: T034
  - **Done when**: the lesson renders in Arabic RTL, and a direct link to an unpublished/out-of-context lesson shows the refusal state with no content.
  - **Gate**: —

**Checkpoint**: US1 independently testable → Phase 5.

---

## Phase 5 — Conversations & Persistence (US3/US4 persistence)

**Goal**: conversations belong to one student, pin one lesson version, and can be
listed and fully reloaded. No AI generation yet.

- [ ] **T036** — Write migration 003: `Conversation`, `Message`, `RollingSummary`, `ConversationSession`, `LearningProfile` with the uniqueness, append-only, and index rules from [data-model.md](./data-model.md) §4.
  - **Outcome**: persistence schema for memory and lifecycle.
  - **Depends**: T028
  - **Done when**: upgrade succeeds; `UNIQUE(conversation_id, sequence)` and one-row-per-owner constraints are proven by failing inserts.
  - **Gate**: —

- [ ] **T037** — Implement `conversations` module models and repositories: append-only message insert, ordered reads, summary upsert, session/profile accessors.
  - **Outcome**: the only write path for transcripts.
  - **Depends**: T036
  - **Done when**: repository tests prove ordering stability and that no update/delete path for messages exists.
  - **Gate**: `[P]`

- [ ] **T038** — Implement `POST /api/v1/lessons/{lesson_id}/conversations`, pinning `lesson_version_id` and snapshotting the academic context in one transaction.
  - **Outcome**: FR-006/FR-010 creation semantics.
  - **Depends**: T037, T031
  - **Done when**: the created row carries the exact published version and context snapshot; a second conversation for the same lesson is allowed (FR-008).
  - **Gate**: —

- [ ] **T039** — Implement `GET /api/v1/lessons/{lesson_id}/conversations` returning only the caller's conversations for that lesson.
  - **Outcome**: FR-008/FR-009 listing.
  - **Depends**: T038
  - **Done when**: another student's conversations never appear; empty list shape matches the contract.
  - **Gate**: `[P]`

- [ ] **T040** — Implement `GET /api/v1/conversations/{id}` resume payload: rolling summary, at most 4 / at least 2 most recent messages, and the original version context snapshot.
  - **Outcome**: FR-007/FR-019 resume contract.
  - **Depends**: T038
  - **Done when**: tests assert the window bounds and that the payload never contains the full transcript.
  - **Gate**: —

- [ ] **T041** — Implement `GET /api/v1/conversations/{id}/messages` with stable pagination ordered by `sequence`.
  - **Outcome**: full history readable on demand (FR-012).
  - **Depends**: T040
  - **Done when**: paging across a 40-message conversation returns every message once, in order.
  - **Gate**: `[P]`

- [ ] **T042** — Enforce conversation ownership on every conversation route (resume, history, and any future message write) via one shared authorization dependency.
  - **Outcome**: FR-025/SC-010 at the API boundary — admins/teachers/parents/other students refused.
  - **Depends**: T040, T041
  - **Done when**: tests prove 403/404 for every non-owner role and that ownership is re-checked per request, not cached from a session.
  - **Gate**: —

- [ ] **T043** — Write backend tests for persistence and version fidelity: resume fidelity, multi-conversation support, ownership denial, and US4 (publishing a new lesson version leaves an existing conversation's snapshot unchanged).
  - **Outcome**: SC-005/SC-010 and US4 evidence.
  - **Depends**: T042
  - **Done when**: tests run green, including a simulated second published version that does not alter old conversations.
  - **Gate**: `[P]`

- [ ] **T044** — Build the frontend conversation list and resume view at `frontend/src/features/conversations/` (summary + recent messages + original lesson context), with the composer left inactive until Phase 6.
  - **Outcome**: students can find and reopen conversations.
  - **Depends**: T043, T035
  - **Done when**: reopening shows summary and recent messages; the composer is visibly not yet available (no fake tutor output).
  - **Gate**: —

**Checkpoint**: persistence verified → Phase 6.

---

## Phase 6 — AI Tutor & Memory (US2) — GATED ON R-4

**Goal**: grounded Arabic tutor replies with the approved memory model.

**Gate rule (mandatory)**: **T045–T048 must complete, and Omar must approve the
provider/model in T048, before T049–T057 begin.** No provider, model, endpoint,
or credential may be hard-coded or assumed at any point before that approval.

**Independent test**: a question answerable from the lesson is answered with
sourced/generated distinction; a question outside the lesson is declined and
redirected with zero invented facts.

- [ ] **T045** — Build the AI benchmark harness and evaluation prompt set (answerable, out-of-lesson, borderline, prompt-injection, and age-appropriate-phrasing cases in Arabic) that runs against any candidate provider behind one interface.
  - **Outcome**: repeatable evaluation, independent of the final provider.
  - **Depends**: T011, T044, T009
  - **Done when**: the harness runs against a stub provider and produces a scored report structure.
  - **Gate**: `[P]`

- [ ] **T046** — Execute the benchmark against the T009 candidate providers/models and capture Arabic quality, decline compliance, latency, and cost per sample.
  - **Outcome**: comparable raw results for Omar's decision.
  - **Depends**: T045, T009
  - **Done when**: results for at least the shortlisted candidates are recorded with the exact prompts and settings used.
  - **Gate**: `[EXT]` — requires candidate-provider access/credentials supplied by Omar; **no credentials are invented**

- [ ] **T047** — Produce the benchmark report with a recommendation and explicit trade-offs (quality vs cost vs data handling) for Omar.
  - **Outcome**: decision-ready document.
  - **Depends**: T046
  - **Done when**: the report names no "default" provider and clearly separates measured facts from recommendation.
  - **Gate**: —

- [ ] **T048** — **APPROVAL GATE (R-4)**: Omar selects the AI provider and model in writing; the selection is recorded in `research.md`-adjacent decision notes (not in code).
  - **Outcome**: an authorized, documented provider/model choice.
  - **Depends**: T047
  - **Done when**: the approved provider/model and data-handling constraints are written down and referenced by T049.
  - **Gate**: `[APPROVAL]` — **blocks all remaining Phase 6 tasks**

- [ ] **T049** — Implement the provider client in `backend/app/modules/tutor/` for the **approved** provider/model only, reading endpoint/model/key from settings.
  - **Outcome**: swappable-by-configuration AI access with no secrets in code.
  - **Depends**: T048, T012
  - **Done when**: a single smoke call succeeds with configuration-supplied credentials and no other provider is referenced.
  - **Gate**: `[EXT]`

- [ ] **T050** — Implement the grounding prompt builder: approved lesson version content + rolling summary + last 2–4 messages + context snapshot, assembled **server-side** with the lesson content in a fixed, non-user-influenced position.
  - **Outcome**: FR-013/FR-017/FR-019/FR-023 in one testable builder.
  - **Depends**: T049, T040
  - **Done when**: unit tests assert the prompt never exceeds the window, never includes the full transcript, and orders student text after grounding instructions.
  - **Gate**: `[P]`

- [ ] **T051** — Implement decline-and-redirect and grounding classification: when the lesson does not cover the question, return a decline+explanation+redirect reply labelled `declined_redirect`; otherwise label `sourced`, `generated`, or `fictional_labelled`.
  - **Outcome**: FR-014/FR-015/FR-016 behavior.
  - **Depends**: T050
  - **Done when**: tests cover all four labels and assert no unsupported factual answer is produced for out-of-lesson questions.
  - **Gate**: `[P]`

- [ ] **T052** — Implement `POST /api/v1/conversations/{id}/messages`: persist the student message, generate the reply, persist it, and update `exchange_count`/`last_activity_at` in one transaction.
  - **Outcome**: FR-011/FR-012 write path with no partial writes.
  - **Depends**: T051, T042
  - **Done when**: a failed generation leaves no orphan student message; a success returns the contract payload with stable sequence numbers.
  - **Gate**: —

- [ ] **T053** — Implement rolling summary refresh every 5 exchanges (`summary_refreshed: true` on that exchange), covering messages through the current sequence.
  - **Outcome**: FR-020 cadence.
  - **Depends**: T052
  - **Done when**: exchanges 5/10/15 refresh exactly once each and other exchanges do not, proven by tests.
  - **Gate**: `[P]`

- [ ] **T054** — Write AI-layer tests: grounding window, summary cadence, decline/redirect, prompt-injection resistance (student text cannot override the system/lesson instruction), and the guarantee that AI output cannot modify grades/enrollment/progress.
  - **Outcome**: Constitution III evidence.
  - **Depends**: T053
  - **Done when**: all tests run green with exit codes recorded; the injection suite includes at least direct-override and role-play attempts.
  - **Gate**: `[P]`

- [ ] **T055** — Run the 100-sampled-reply grounding evaluation using the T045 harness on the approved model and record the SC-004/SC-010 outcome.
  - **Outcome**: measurable grounding evidence (0 invented facts as authentic; ≥95% correctly labelled; 100% out-of-lesson declines in the sample).
  - **Depends**: T054
  - **Done when**: the sample set, scoring, and result are recorded; a failing score blocks Phase 7 and is reported rather than adjusted away.
  - **Gate**: `[EXT]` (uses the approved provider's credentials)

- [ ] **T056** — Build the conversation composer in `frontend/src/features/conversations/`: send Arabic text, render replies with a visible sourcing label, and handle the contract's error codes.
  - **Outcome**: US2 complete in the UI, text-only.
  - **Depends**: T055, T044
  - **Done when**: a full exchange renders in RTL with its label; no voice, upload, or non-text input exists.
  - **Gate**: —

- [ ] **T057** — Verify frontend conversation persistence and resume through the UI (send → navigate away → reopen) and record the result.
  - **Outcome**: SC-005 demonstrated end-to-end at the UI layer.
  - **Depends**: T056
  - **Done when**: the reopened conversation shows summary + recent messages and accepts a new message without re-explaining context.
  - **Gate**: `[P]`

**Checkpoint**: US2 verified → Phase 7.

---

## Phase 7 — Session Lifecycle, Hardening & Verification

**Goal**: the approved session/profile semantics, plus security, performance, and
end-to-end evidence before any release claim.

- [ ] **T058** — Implement session tracking and the configurable inactivity timeout (default 15 minutes) so activity extends the session and expiry ends it while keeping the conversation resumable.
  - **Outcome**: FR-022 behavior driven by `SESSION_INACTIVITY_MINUTES`.
  - **Depends**: T052
  - **Done when**: tests with a shortened timeout show expiry exactly at the boundary and a successful resume afterwards.
  - **Gate**: —

- [ ] **T059** — Implement the session-end learning-profile write, exactly once per session, using the `profile_written` guard, and never mid-session.
  - **Outcome**: FR-021 behavior.
  - **Depends**: T058
  - **Done when**: repeated/concurrent end triggers produce one profile update; no profile write occurs during an active session.
  - **Gate**: `[P]`

- [ ] **T060** — Write lifecycle tests: timeout, single profile write, resume after expiry, and conversation history unaffected by session end.
  - **Outcome**: SC-008 evidence.
  - **Depends**: T059
  - **Done when**: tests run green with commands and exit codes recorded.
  - **Gate**: `[P]`

- [ ] **T061** — Add per-student message rate limiting and input size limits, returning the contract's `429 rate_limited` / `413 message_too_large`.
  - **Outcome**: ordinary abuse protection without changing product scope.
  - **Depends**: T052
  - **Done when**: tests hit both limits and assert no message is persisted on rejection.
  - **Gate**: `[P]`

- [ ] **T062** — Harden prompt-injection defenses end-to-end: fixed instruction content, student text confined to a user turn, output contract validated before persistence.
  - **Outcome**: student input cannot alter grounding or system behavior (Constitution III).
  - **Depends**: T051, T054
  - **Done when**: the injection suite passes against the real provider and any residual risk is documented.
  - **Gate**: `[EXT]`

- [ ] **T063** — Write the security/privacy test suite: token tampering, cross-student transcript attempts, no credentials/service-role keys in responses, and no message bodies in logs.
  - **Outcome**: Constitution V evidence.
  - **Depends**: T042, T061
  - **Done when**: tests pass; a log-capture check proves message content is absent.
  - **Gate**: `[P]`

- [ ] **T064** — Add tests for startup configuration validation: missing, malformed, and placeholder-equal values all fail boot with actionable messages.
  - **Outcome**: misconfiguration cannot silently start the service.
  - **Depends**: T012
  - **Done when**: each failure mode is asserted with a non-zero exit.
  - **Gate**: `[P]`

- [ ] **T065** — Measure the planning-level performance targets (lesson open, first reply, resume) and record actual numbers with the environment described.
  - **Outcome**: measured performance, not asserted performance.
  - **Depends**: T056, T058
  - **Done when**: a table of measured values exists; misses are reported as gaps, not hidden.
  - **Gate**: —

- [ ] **T066** — Run the full end-to-end journey from `quickstart.md` §3 and record evidence for SC-001…SC-010, including the out-of-context, non-owner, and out-of-lesson cases.
  - **Outcome**: single verification record covering all success criteria.
  - **Depends**: T062, T063, T064, T065
  - **Done when**: each SC has an explicit pass/fail with evidence; any fail blocks a "complete" claim.
  - **Gate**: —

- [ ] **T067** — Execute the `quickstart.md` runbook verbatim (backend install, migrations, boot, quality gates, frontend run) and report exact commands, outputs, and exit codes.
  - **Outcome**: reproducible onboarding proven now, not assumed.
  - **Depends**: T066, T007
  - **Done when**: the runbook is confirmed accurate or corrected; unexecuted steps are declared unexecuted.
  - **Gate**: `[EXT]`

- [ ] **T068** — Write the deployment/configuration runbook for the backend (build, migrate with the migration role, start with the runtime role, set `API_BASE_URL`), leaving the hosting target explicitly undecided (R-10).
  - **Outcome**: provider-neutral operational notes; no invented target.
  - **Depends**: T067
  - **Done when**: the runbook names no hosting vendor and states that R-10 remains an open decision.
  - **Gate**: `[APPROVAL]` — R-10 decision remains Omar's

**Checkpoint**: all SCs evidenced → feature ready for `/speckit.analyze`.

---

## Dependencies & Execution Order

### Phase-level chain (mandatory)

```
Phase 0 (T001–T010)  ── gate ──►  Phase 2 (T011–T021)
                                        │
                                        ▼
                                  Phase 3 (T022–T027)
                                        │
                                        ▼
                                  Phase 4 (T028–T035)
                                        │
                                        ▼
                                  Phase 5 (T036–T044)
                                        │
                          R-4 gate (T045–T048)
                                        ▼
                                  Phase 6 (T049–T057)
                                        │
                                        ▼
                                  Phase 7 (T058–T068)
```

**Hard gates**

1. **Phase 0 → Phase 2**: blocked until T001–T008 complete, `verification.md`
   written, and T010 approved. No exceptions.
2. **T048 → T049–T057**: no AI implementation before Omar approves the
   provider/model.
3. **T032**: seed-vs-admin-approval approach (R-8) confirmed before seeding.
4. **T007**: Node.js installation approved before any frontend task.
5. **T068**: deployment target (R-10) remains undecided by design.

### Intra-phase dependencies (non-obvious)

- T002 ⇐ T001; T004 ⇐ T003; T008 ⇐ T001–T007.
- T012 ⇐ T001, T005; T013 ⇐ T002; T014 ⇐ T003.
- T021 ⇐ T005 (auth path) and T020.
- T024 ⇐ T023; T026 ⇐ T025; T027 ⇐ T025, T026.
- T031 ⇐ T030 (same query path); T033 ⇐ T030–T032; T035 ⇐ T034.
- T040/T041 ⇐ T038; T042 ⇐ T040, T041; T043 ⇐ T042; T044 ⇐ T043, T035.
- T046 ⇐ T045, T009; T048 ⇐ T047; T050 ⇐ T049, T040; T052 ⇐ T051, T042.
- T055 ⇐ T054; T056 ⇐ T055, T044; T057 ⇐ T056.
- T059 ⇐ T058; T060 ⇐ T059; T062 ⇐ T051, T054; T066 ⇐ T062–T065.

### Parallel opportunities

- Phase 0: T001/T003/T005/T006/T009 are independent (T002 ⇐ T001, T004 ⇐ T003).
- Phase 2: T011 first; then T016/T017/T018 in parallel; T019–T021 (frontend) in
  parallel with backend T013–T015.
- Phase 3: T023 ∥ T024 groundwork is not possible (T024 ⇐ T023), but T027 can
  start once T025/T026 land.
- Phase 4: T028–T029 sequential; T034 (frontend) can start once T033 is green.
- Phase 5: T036–T037 sequential; T039/T041 are parallel reads after T038.
- Phase 6: T050/T051 parallel after T049; T053 parallel after T052.
- Phase 7: T061/T063/T064 parallel; T065–T068 sequential.

---

## MVP Boundary Guard

Reject any work item that introduces: voice or audio, animation/video,
multi-agent orchestration, teacher/parent/admin dashboards, student-facing
authoring or approval UI, conversation rename/delete/export/search, transcript
sharing or oversight, grading/progress mutation by AI, additional lessons, or
non-Arabic UI. These are out of scope for this feature (FR-025 assumptions,
`spec.md` Assumptions, Constitution VIII).

---

## Requirement Coverage Map

| Requirement | Tasks |
|---|---|
| FR-001, FR-002 | T024, T025, T030 |
| FR-003, FR-004, FR-005 | T030, T031, T033 |
| FR-006, FR-007 | T038, T040, T043 |
| FR-008, FR-009 | T039, T038 |
| FR-010 | T038, T042 |
| FR-011 | T056 |
| FR-012 | T041, T043 |
| FR-013, FR-017 | T050, T054 |
| FR-014, FR-015, FR-016 | T051, T054, T055 |
| FR-018 | T054 |
| FR-019, FR-023 | T040, T050, T054 |
| FR-020 | T053 |
| FR-021 | T059, T060 |
| FR-022 | T058, T060 |
| FR-024 | T024, T025, T026 |
| FR-025 | T042, T043, T063 |

| Success criterion | Tasks |
|---|---|
| SC-001 | T034, T035, T066, T065 |
| SC-002 | T027, T031, T033 |
| SC-003 | T033, T066 |
| SC-004 | T045, T055 |
| SC-005 | T040, T043, T057 |
| SC-006 | T057, T066 |
| SC-007 | T056, T066 |
| SC-008 | T059, T060 |
| SC-009 | T055, T066 |
| SC-010 | T042, T043, T051, T055, T063 |

---

## Implementation Strategy

1. **Nothing before Phase 0 clears.** Verification first; document it; gate it.
2. **Walking skeleton to US1** (Phase 2 → 3 → 4): boot, migrate, authenticate,
   resolve context, open the one published lesson. Stop and verify before
   persistence.
3. **Persistence before AI** (Phase 5): conversations and memory tables must be
   correct and authorization-tested before any model call exists.
4. **AI last, gated** (Phase 6): benchmark → Omar's approval → grounded tutor →
   100-sample evaluation.
5. **Harden and prove** (Phase 7): lifecycle semantics, security suite,
   performance measurement, full SC evidence, runbook executed verbatim.
6. **Task hygiene**: one task = one verifiable change; record the exact command
   and exit code when a task claims to be done; never mark a task done on
   assumption or by adjusting evidence.

---

## Phase 8: Convergence

> Added 2026-12-07 by `speckit-converge` for **V1.1–V1.4**
> (see `docs/ROADMAP.md`; T069–T072 = V1.1 local hardening, ticked with evidence on 2026-12-07). Earlier tasks are left unchanged and **no checkbox among T001–T068 is
> ticked**, because the demo was built while the Phase 0 gate was bypassed (D-1)
> and no task has gate-approved evidence yet. The status map below is guidance
> for review only. It does not claim completion.

### Status map of T001–T068 (evidence = file in repo; not a completion claim)

| Status | Tasks | Evidence / reason |
|---|---|---|
| **done-in-demo** (code + executed tests on SQLite) | T011–T020, T022–T044, T049–T054, T056, T058–T064 | `backend/app/core/*`, `backend/app/modules/{identity,curriculum,conversations,tutor}/*`, `backend/alembic/versions/0001–0003`, `backend/tests/{unit,integration,contract}/*`, `frontend/src/app/*`, `frontend/src/lib/*`. T049 is a generic OpenAI-compatible client, not one for an *approved* provider (D-3). T054 was tested with the mock only. T032 seed content is unapproved (D-4). |
| **pending-external** (needs Supabase / provider / Omar) | T001–T005, T008, T010, T021 (real Supabase sign-in), T045–T048, T055, T057, T065–T068 | `specs/001-student-text-learning/verification.md` (marked PENDING); `docs/DECISIONS.md` D-1…D-4 |
| **done, needs record** | T006 (Python 3.12.15 via uv: D-10), T007 (Node in `.tools/node`: D-11), T009 (`docs/AI_EVALUATION_RUBRIC.md`, but see T070) | `docs/DECISIONS.md` |

### Remaining work

- [x] T069 Add bounded retries to `OpenAICompatibleProvider._chat` in `backend/app/modules/tutor/provider.py`: retry only on HTTP 429, 5xx, and timeouts, with a capped number of attempts and backoff configured in settings. Never retry 4xx validation errors. Add unit tests with a mocked transport for each case. Per brief §9 / plan: AI layer reliability (missing)
- [x] T070 Update the candidate shortlist in `docs/AI_EVALUATION_RUBRIC.md` §4 to the brief's approved candidates (Groq and Gemini, two models each), and confirm each one can be called through the client from T049/T069. If Gemini needs a non-OpenAI-compatible path, raise it to Omar before writing code. Per T009 / brief §9 (contradicts)
- [x] T071 Run the backend test suite against a disposable PostgreSQL (pgvector image) as well as SQLite. Add a documented command or compose service and record the results, including the CHECK/UNIQUE constraint tests and Alembic `upgrade head` → `downgrade base` → `upgrade head`. Per plan: Testing "integration against a disposable PostgreSQL" / D-9 (missing)
- [x] T072 Add an API-level test proving `POST /api/v1/dev/login` is refused when `APP_ENV=production` or `AUTH_MODE=supabase` (see `backend/app/api/dev.py:33`), alongside the existing settings test `tests/unit/test_security.py::test_production_config_rejects_dev_auth`. Per D-2 / Constitution V (partial)
- [ ] T073 Record curriculum-owner approval of the seed lesson «حرب أكتوبر 1973», or replace it with approved content. Then update `approved_by` in `backend/scripts/seed.py` from `seed:demo` to the real approver reference and close D-4 in `docs/DECISIONS.md`. Requires Omar. Per FR (approved content only) / Constitution II (partial)
- [ ] T074 Write the deployment-target decision record (hosting for backend and frontend, environments, secret management, how the migration role is used) as a short options note for Omar. Do not choose a target; decide only after Omar approves. Per brief §19 / T068 dependency (missing)
- [ ] T075 Reconcile `specs/001-student-text-learning/contracts/api.md` with the demo's additive behaviour from D-5…D-8 (`subject_ids`, `candidates`, stateless context selection, `502 tutor_unavailable`, `409 session_expired` retry). Do this after Omar accepts or rejects each item. Per contracts/api.md (partial)
- [ ] T076 After Phase 0 evidence exists, tick T001–T068 one by one, each with its evidence (command + exit code or file path) in `verification.md`. Then run `speckit-converge` again to confirm convergence. Per Constitution VII (partial)
