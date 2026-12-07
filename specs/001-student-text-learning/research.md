# Phase 0 — Research & Technical Unknowns: Student Text-Based Learning Experience

**Feature**: `001-student-text-learning` | **Date**: 2026-12-06
**Source**: `/speckit.plan` Phase 0 · **Status legend**: VERIFIED · UNKNOWN ·
DECISION REQUIRED · RECOMMENDATION

> Purpose: record what is known, what must be verified against real
> infrastructure, and which decisions belong to the Project Owner. Nothing in
> this file is an approved decision unless it says so. No product requirement
> is created here; `spec.md` remains authoritative.

## Environment facts (VERIFIED 2026-12-06)

| Fact | Evidence |
|---|---|
| Spec Kit 1.2.1 installed via `uv tool`; `specify check` passes | `specify --version`, `specify check` |
| Python 3.14.7 (miniconda) present; `uv 0.13.1`, `pip 26.2.1` | `python3 --version`, `uv --version` |
| Git 2.53.0; branch `main` @ `b82c44d`; no staging/commits allowed | `git status`, `git log -1` |
| **Node.js / npm / pnpm / yarn NOT installed** | `command -v node npm pnpm yarn` → not found |
| Workspace has no application code yet (only Spec Kit + governance files) | file inventory |
| Constitution v1.0.0 ratified; spec checklist 16/16 | `.specify/memory/constitution.md`, `checklists/requirements.md` |

## R-1 — Supabase connection mode, pooler, and async driver behavior

- **Status**: **UNKNOWN — blocker for Phase 2**
- **Why it matters**: SQLAlchemy 2.x async + psycopg3 must connect reliably to
  Supabase PostgreSQL. Supabase offers a direct session pool and a transaction
  pool (different hostnames/ports). Transaction poolers typically invalidate
  prepared statements/session state, which changes required driver settings
  (e.g. statement cache / `prepare_threshold`, session-level `SET` avoidance).
  Choosing wrong yields intermittent "prepared statement does not exist"
  failures that look like random 500s.
- **What must be verified** (in the Supabase project, read-only):
  1. Which connection string the backend should use (direct vs pooler) and its
     port and `sslmode`.
  2. Whether psycopg3's prepared-statement/cache defaults are safe on that
     path; if not, the explicit setting to use.
  3. Connection pool sizing appropriate for one backend process.
- **Must NOT be assumed**: that the pooled connection string behaves like a
  direct connection, or that `asyncpg` is the right driver (psycopg3 is the
  working assumption pending verification).
- **Verification owner**: OpenCode (read-only inspection of Supabase settings)
  → confirmed by ChatGPT review.

## R-2 — Database roles, privileges, and RLS

- **Status**: **UNKNOWN — blocker for Phase 3**
- **Why it matters**: Constitution V says backend authorization is mandatory
  and database RLS must not be assumed to replace it. Least privilege applies
  to database roles.
- **What must be verified**:
  1. Whether the backend uses a dedicated least-privilege role (not
     `service_role`) and what grants it holds.
  2. Whether RLS is enabled on academic/conversation tables and, if so, how it
     coexists with backend checks (defense in depth, not substitute).
  3. Who may run migrations (Alembic must run with sufficient rights while the
     runtime role stays limited) — migration role separate from runtime role.
- **Must NOT be assumed**: that RLS policies exist or that they enforce
  student-only transcript access today.
- **Verification owner**: OpenCode (read-only) → Omar/ChatGPT approve the role
  model.

## R-3 — Supabase JWT validation in FastAPI

- **Status**: **UNKNOWN — blocker for Phase 3**
- **Why it matters**: the frontend sends a Supabase access token; FastAPI must
  verify it server-side on every protected operation (Constitution V).
- **What must be verified**: whether verification uses Supabase's published
  JWKS/issuer URL or the project JWT secret; token expiry/refresh behavior the
  frontend already has via Supabase JS; that only verified tokens yield a
  student identity (never a client-supplied student id).
- **Must NOT be assumed**: that the anon key identifies a user, or that
  decoding without signature verification is acceptable.
- **Verification owner**: OpenCode → ChatGPT review.

## R-4 — AI provider and model selection

- **Status**: **DECISION REQUIRED — blocker for Phase 6 — Omar's explicit
  approval required (Constitution VIII / project authority)**
- **Why it matters**: every AI-grounding requirement (FR-013…FR-018, SC-004)
  depends on model behavior in Arabic for a preparatory-age audience; provider
  choice also drives cost, latency, and what data may leave the platform.
- **Criteria to evaluate (not yet scored)**: Arabic output quality and
  dialect/MSA control for ages ~12–15; instruction-following for
  decline-and-redirect; latency and streaming support; per-token cost at MVP
  volume; data-retention/privacy terms for student conversations (Constitution
  V: student conversations are private data); availability from this
  environment.
- **Explicitly NOT chosen here.** No default provider/model is recorded, and
  no code in later phases may hard-code one without this decision.
- **Verification owner**: Omar (decision) → ChatGPT (review) → OpenCode
  (implementation after approval).

## R-5 — Is pgvector retrieval needed for the MVP lesson?

- **Status**: **RECOMMENDATION (low impact, confirm during Phase 1)**
- **Reasoning**: with exactly one published lesson, the entire approved
  lesson content fits comfortably in an AI request alongside summary and
  recent messages. Full-content grounding is simpler, fully faithful to
  "grounded in approved content", and removes an embedding pipeline.
- **Recommendation**: ground on the full published lesson version for this MVP;
  keep pgvector in the approved architecture for later retrieval needs without
  building retrieval now (Constitution IV: avoid premature abstraction).
- **Risk if wrong**: none for this feature's scope; revisiting later requires
  a separate approved change.

## R-6 — Toolchain: Python pin and missing Node.js

- **Status**: **UNKNOWN — blocker for Phase 2 (Python) and Phase 4 (frontend)**
- **Why it matters**: system Python is 3.14.7, ahead of the commonly tested
  range for FastAPI/SQLAlchemy/psycopg3; Node.js is absent so no frontend can
  be built or tested yet.
- **What must be verified/chosen**: pin backend Python to 3.12 or 3.13 via
  `uv` (recommended) and confirm the chosen versions install cleanly; install
  Node.js LTS (an environment change requiring approval — not performed).
- **Must NOT be assumed**: that dependencies support 3.14 today, or that tests
  can run without installing a runtime.
- **Verification owner**: Omar approves environment changes; OpenCode verifies.

## R-7 — Streaming vs non-streaming AI replies

- **Status**: **RECOMMENDATION (low impact)**
- **Reasoning**: `spec.md` requires text-only conversation but never requires
  streaming. Non-streaming request/response is the simplest correct
  implementation and keeps SC-004 review straightforward.
- **Recommendation**: non-streaming for the MVP; revisit only if measured
  latency fails SC-004-adjacent UX expectations in Phase 7.

## R-8 — How the single lesson becomes approved and published

- **Status**: **RECOMMENDATION (medium impact, confirm)**
- **Reasoning**: Constitution II requires admin approval before publishing and
  immutable published versions, but admin dashboards are explicitly out of
  scope for this feature. The approval **state machine** must still exist in
  the data model; only the admin UI is deferred.
- **Recommendation**: a controlled, reviewed seed path that creates one
  `approved` + `published` lesson version for the historical event, using the
  same constraints the future admin API will use. No admin HTTP endpoints in
  this feature.
- **Must NOT be assumed**: that seeding bypasses immutability — published
  versions remain immutable after seeding.

## R-9 — Session activity semantics

- **Status**: **RECOMMENDATION (medium impact, needed for tests)**
- **Reasoning**: FR-022 sets a configurable 15-minute inactivity timeout and
  FR-021 writes the learning profile at session end; tests need a precise
  definition of "activity".
- **Recommendation**: a session is refreshed by a successful student message
  exchange only; timeout expiry ends the session, triggers the session-end
  profile write exactly once, and leaves the conversation resumable.
- **Verification**: confirm the "exactly once" write is testable before Phase 6
  acceptance.

## R-10 — Deployment target for the FastAPI service

- **Status**: **UNKNOWN — medium impact, Phase 7**
- **Note**: Supabase hosts the database, Auth, and Storage; it does not host
  the FastAPI service. No target has been approved (container host, PaaS,
  or VM). Deployment/configuration must remain a runbook until Omar decides.
- **Must NOT be assumed**: any specific provider, region, or domain.

## R-11 — Where lesson content is stored

- **Status**: **RECOMMENDATION (medium impact)**
- **Reasoning**: Supabase Storage is approved for file storage, but the tutor
  must ground on exact approved content, and the lesson must be served with
  its version context on every read. Structured content in PostgreSQL keeps
  one source of truth and trivial version binding.
- **Recommendation**: store lesson-version content in PostgreSQL; reserve
  Supabase Storage for uploaded source documents referenced by the approval
  workflow.

## R-12 — Academic calendar and time zone

- **Status**: **RECOMMENDATION (low impact)**
- **Recommendation**: resolve "current academic year" server-side using the
  academic-structure rows and a configured server time zone; do not infer the
  academic year from the client clock. Confirm the Egyptian academic-year
  boundaries when the academic structure is seeded.

## Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Pooler/driver prepared-statement failures (R-1) | Medium | High | Verify before Phase 2; keep queries simple; integration tests run on the same connection mode |
| AI model cannot hold decline-and-redirect behavior in Arabic (R-4) | Medium | High | Evaluation prompt set built in Phase 6 before UI polish; provider sign-off is a gate |
| Prompt injection via student text overriding grounding (R-4/III) | Medium | High | System/lesson content in fixed prompt positions, strict output contract, Phase 7 hardening tests |
| Python 3.14 incompatibility (R-6) | Medium | Medium | Pin 3.12/3.13 with `uv` |
| Missing Node.js stalls frontend (R-6) | High | Medium | Approve and install Node LTS before Phase 4 |
| Scope creep (voice, dashboards, multi-agent) | Medium | High | Constitution VIII; scope frozen to `spec.md`; reject in review |
| RLS assumed as authorization (R-2) | Low | High | Backend authorization tested directly; RLS treated only as defense in depth |

## Open items requiring an answer before the affected phase

1. **R-4 AI provider/model** — before Phase 6 (Omar).
2. **R-1 connection mode** — before Phase 2.
3. **R-2 role/RLS model** — before Phase 3.
4. **R-3 JWT validation path** — before Phase 3.
5. **R-6 Python pin + Node.js installation approval** — before Phase 2/4.
6. **R-10 deployment target** — before Phase 7.
7. **R-8 seed-vs-admin-approval recommendation** — before Phase 4.
