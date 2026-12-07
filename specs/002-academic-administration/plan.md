# Implementation Plan: Academic Administration

**Branch**: `tut_001` (spec folder `002-academic-administration`; no branch switch per Omar) | **Date**: 2026-12-07 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-academic-administration/spec.md`

## Summary

Add an Admin role and the approved academic model from brief §4.2–4.3 to the
running 001 product.

Admins manage:
- the structure: country → curriculum → curriculum version (draft/active/archived,
  deep copy) → offering (year + grade + version) → offering terms → offering
  subjects → units → lessons, plus prerequisites without cycles;
- enrollments, with one open enrollment per student per year, a suspended
  enrollment holding the slot, and audited term changes;
- curriculum-version transfers with four-eyes approval, applied atomically.

The demo schema is moved to this model with additive Alembic migrations and a
deterministic backfill. Student endpoints keep their 001 behaviour, and
conversations stay pinned to their original lesson version and context
snapshot.

Technical approach: the same modular monolith.
- Extend `modules/curriculum`; add `modules/enrollment` and `modules/admin`.
- Admin routers go under `app/api/admin/`.
- Every write is one transaction that also writes its audit entry. Invariants
  are enforced by DB constraints (partial unique indexes, CHECKs) plus
  row-locked service checks (draft status, cycles, four-eyes).
- Arabic RTL admin UI under `frontend/src/app/admin/`.

## Technical Context

**Language/Version**: Python 3.12.15 (uv, D-10); TypeScript on Node in `.tools/node` (D-11)
**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.x async, psycopg3, Alembic; Next.js, React, Supabase JS (auth only). **No new runtime dependencies.**
**Storage**: Supabase PostgreSQL (production/integration); SQLite for fast local tests (D-9). Partial indexes are used on both.
**Testing**: pytest (unit, integration, contract); a `postgres` pytest marker for concurrency and partial-index behaviour (depends on 001 T071); vitest for the frontend
**Target Platform**: Linux server + browser (desktop and mobile web, RTL)
**Project Type**: web service + web application (modular monolith)
**Performance Goals**: admin list/detail ≤ 2 s at 5 curricula / 50 offerings / 2,000 lessons (SC-009); student endpoints no slower than the 001 baseline
**Constraints**: no admin access to transcripts (FR-005); Alembic-only schema changes; no destructive column drops in V2 (research R-1); no git operations
**Scale/Scope**: a handful of admins, ≤ thousands of students per year, ≤ 2,000 lessons per version

## Constitution Check

*GATE: checked before Phase 0 and again after Phase 1 design.*

| Principle | Status | How |
|---|---|---|
| I. Product & user focus | ✅ | Arabic RTL admin UI (FR-029). Scope limited to brief §10 "Academic Administration". |
| II. Curriculum accuracy & governance | ✅ | Explicit country → … → lesson context. Version lifecycle with lock on activation and copy for change (FR-012/032). No content authoring (FR-014). |
| III. AI safety | ✅ | AI is not involved. Admin and AI paths cannot change enrollment except through audited admin services. |
| IV. Architecture & boundaries | ✅ | Same monolith. New modules have explicit services. Routers in the API layer. Supabase JS remains auth only. |
| V. Security & privacy | ✅ | Admin role from DB, never from token claims (R-7). Backend authorization on every route. Transcripts unreachable (FR-005, test). Bootstrap via separate DB credentials. Audit log has no secrets. |
| VI. Data integrity & versioning | ✅ | DB constraints for the key invariants. Transactional multi-record operations. History and audit are append-only. Expand/backfill/switch migrations with no destructive drops. Old snapshots never rewritten. |
| VII. Quality | ✅ | Typed services and Pydantic schemas. Enum↔CHECK sync tests. Tests per invariant, including PG concurrency. |
| VIII. Change governance | ⚠️ flagged | Supersedes 001's full `UNIQUE(student_id, academic_year_id)` with the brief's partial index, and changes `lessons.slug` uniqueness to per version. Both are listed in **Approvals needed** below. Not changed silently. |

**Post-design re-check**: ✅ no new violations. Data model and contracts
keep all 001 student contracts (contracts/api.md §compatibility).

### Approvals needed before implementation (🟥)

1. Supersede 001 data-model enrollment UNIQUE with the partial index (research R-3).
2. Demo → model backfill rules, including aborting when a year has more than one version (R-2).
3. `lessons.slug` unique per curriculum version instead of globally (R-6).
4. Remove the `default_academic_year_label` fallback (R-10).
5. `app_bootstrap` grants, once 001 T003 has run (R-7).

## Project Structure

### Documentation (this feature)

```text
specs/002-academic-administration/
├── spec.md
├── plan.md              # this file
├── research.md          # R-1 … R-11
├── data-model.md
├── quickstart.md
├── contracts/api.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   ├── 0004_academic_model_expand.py
│   ├── 0005_academic_model_backfill.py
│   └── 0006_academic_model_switch.py
├── app/
│   ├── core/deps.py                 # + require_admin
│   ├── core/errors.py               # + admin error codes
│   ├── api/admin/                   # NEW routers: me, admins, reference, versions, structure, enrollments, transfers, audit
│   └── modules/
│       ├── admin/                   # NEW: AdminUser, AuditLog, record_audit(), grant/revoke, bootstrap service
│       ├── curriculum/              # + Country, Curriculum, Offering, OfferingTerm, OfferingSubject, Unit, LessonPrerequisite; versions/structure/copy/cycle services
│       ├── enrollment/              # NEW: Enrollment (moved from identity), EnrollmentHistory, TransferRequest; services
│       └── identity/service.py      # context resolution via offering + active term (R-10)
├── scripts/
│   ├── bootstrap_admin.py           # NEW (CLI only)
│   ├── snapshot_counts.py           # NEW (migration evidence)
│   └── seed.py                      # updated to new model; marks current year
└── tests/
    ├── unit/                        # enum sync, cycle detection, transitions
    ├── integration/                 # admin authz, structure, enrollment, transfer, migration, student regression
    └── postgres/                    # @pytest.mark.postgres concurrency + partial indexes

frontend/src/
├── app/admin/                       # layout (RTL) + pages: structure, versions/[id], years-grades, students, students/[id], transfers, admins, audit
├── components/AdminGuard.tsx
└── lib/admin-api.ts, lib/admin-types.ts
```

**Structure Decision**: Web application (backend + frontend), extending the
001 layout. New modules follow the existing `models.py / service.py` split.
Routers for this feature live in `app/api/admin/`. Moving the 001 routers
there is a separate follow-up and not part of this feature.

## Implementation phases (for /speckit-tasks)

0. **Gate**: V1 complete (V1.4 exit gate passed), the 🟥 approvals above recorded, 001 T071 Postgres job available.
1. **Foundation**: `modules/admin` (AdminUser, audit), `require_admin`, error codes, bootstrap CLI. Covers US1.
2. **Migrations**: 0004 expand → 0005 backfill → 0006 switch, plus `snapshot_counts`, then reversibility and regression tests. Covers US5. This must complete before any student-path code changes.
3. **Context switch**: `_build_context` and lesson listing use offering + active term. The 001 suite must pass unchanged. Covers US5.
4. **Structure**: reference data, versions (lifecycle, copy), structure CRUD, ordering, prerequisites with cycle check. Covers US2.
5. **Enrollment**: move the model, then create/suspend/reactivate/close/change-term with history and the partial index. Covers US3.
6. **Transfers**: submit, approve (four-eyes, atomic), reject. Covers US4.
7. **Admin UI**: guard, then the pages listed above.
8. **Verification**: PG concurrency, performance (SC-009), RTL review, quickstart run, and `verification.md`.

## Complexity Tracking

| Choice | Why needed | Simpler alternative rejected because |
|---|---|---|
| Keep deprecated columns and the `terms` table during V2 | Exact downgrade and before/after evidence (FR-027, SC-007) | Dropping them now erases demo history (Constitution VI) |
| Denormalized `lessons.curriculum_version_id` | Version-scoped slug uniqueness and prerequisite checks without 4-level joins | Join-only checks are slower and easy to bypass |
| Separate `enrollment` module | Enrollment, history and transfers form one transactional boundary | Leaving them in `identity` mixes authentication with academic records |
