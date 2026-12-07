# Research & Decisions: Academic Administration (002)

All items below are **planning recommendations**. Items marked 🟥 need
Omar's or ChatGPT's approval before the related tasks start.

---

## R-1 Schema migration strategy: expand → backfill → switch (no destructive drop in V2)

**Decision**: three Alembic revisions:
- `0004_academic_model_expand`: new tables and nullable columns only.
- `0005_academic_model_backfill`: data migration, deterministic and idempotent.
- `0006_academic_model_switch`: NOT NULL, the new partial unique index, new
  CHECK values, and dropping the old full UNIQUE constraint.

Legacy columns (`curriculum_versions.country`, `curriculum_versions.curriculum_name`,
`curriculum_versions.academic_year_id`, `subjects.grade_id`,
`subjects.curriculum_version_id`, `enrollments.grade_id`, `enrollments.term_id`) and the
legacy `terms` table become **deprecated and nullable, but are not dropped** in V2.
Application code stops reading them. A later release removes them after
Omar approves.

**Rationale**: Constitution VI forbids destructive changes that erase history.
Keeping the columns makes `downgrade` exact (FR-027) and lets SC-007 compare
before and after.

**Alternatives**: a single "big bang" migration (rejected: not reversible
safely); a new parallel schema (rejected: too much duplication).

## R-2 Mapping demo data to the approved model 🟥 (confirm)

The demo does **not** store a curriculum version on the enrollment.
`identity/service.py::_build_context` picks `versions[0]` for the year. Backfill rules:

| Demo record | Becomes |
|---|---|
| distinct `curriculum_versions.country` | `countries` row (code = value, Arabic name «مصر» for `EG`) |
| distinct (`country`, `curriculum_name`) | `curricula` row |
| `curriculum_versions` row | same row, gains `curriculum_id`, `status='active'` |
| (`academic_year_id`, `grade_id`, version) for every grade that has subjects or enrollments | `academic_offerings` row |
| `terms` row (year + grade) | `offering_terms` row of the matching offering (same dates and label, `sequence` by `starts_on`) |
| `subjects` row | stays as the global subject. An `offering_subjects` row links it to **every** offering term of its (grade, version) offering |
| each `offering_subject` | one default unit «الوحدة الأولى» (`sequence=1`) |
| `lessons` row | gains `unit_id` (default unit of its subject's offering subject in the *first* term) and `sequence` (by title) |
| `enrollments` row | gains `offering_id` and `active_offering_term_id` (mapped from `term_id`), plus one `enrollment_history` row (`action='migrated'`) |

**Ambiguity guard**: if an academic year has more than one curriculum version,
`0005` **aborts with a clear message**. The demo has exactly one, and real data
must be fixed by hand. This keeps the backfill from repeating the demo's
`versions[0]` guess.

## R-3 One open enrollment per student per year

**Decision**: drop `uq_enrollment_student_year` and create
`uq_one_open_enrollment_per_student_year ON enrollments (student_id, academic_year_id)
WHERE status IN ('active','suspended')`. Both PostgreSQL and SQLite support
partial indexes (`postgresql_where` / `sqlite_where`). The service maps the
unique violation to `409 enrollment_conflict`. Status CHECK gains `transferred`.

**Rationale**: matches brief §4.3 exactly. The full UNIQUE approved in 001
would block a transfer, which needs a closed source and a new target in the same year.
This **supersedes 001 data-model.md §Enrollment** and is recorded in
`docs/ROADMAP.md` (conflict table).

## R-4 Concurrency and atomicity

**Decision**: every admin write runs in one transaction:
`async with session.begin()`, plus the audit entry in the same transaction.
Serialization points:
- **Structure edits** (units, lessons, order, prerequisites): `SELECT … FOR UPDATE` on the
  owning `curriculum_versions` row, then re-check `status='draft'`.
- **Transfers**: conditional `UPDATE transfer_requests SET status=… WHERE id=:id AND
  status='pending'`. If 0 rows change, return `409 request_not_pending`.
- **Last-admin protection**: `FOR UPDATE` on the active `admin_users` rows before counting.
- **Current academic year**: a partial unique index `WHERE is_current` (true) allows at most one.

SQLite ignores `FOR UPDATE` but serializes writers, so tests stay correct there.
The concurrency tests for SC-003 and SC-006 run **on PostgreSQL only** (depends on
001 T071).

## R-5 Prerequisite cycle prevention

**Decision**: application check inside the version-locked transaction. Before
inserting `A → B`, run a recursive CTE from `B` over `lesson_prerequisites` in
the same version. If it reaches `A`, or `A = B`, refuse with
`409 prerequisite_cycle`, naming the path. The DB has a CHECK
`lesson_id <> prerequisite_lesson_id` and a UNIQUE on the pair. All three types
(required, recommended, related) count as edges for cycle detection.

**Alternatives**: DB trigger (rejected: logic split across languages, harder
to test on SQLite); closure table (overkill at this scale).

## R-6 Curriculum version lifecycle and deep copy

**Decision**: `status ∈ {draft, active, archived}`. Allowed transitions:
draft→active, active→archived. Structure writes check `draft` under a row lock.
Following brief §4.2, structure hangs off offerings (Offering → Offering Term →
Offering Subject → Unit → Lesson), so a version's structure is the set of its
offerings. `POST …/versions/{id}/copy` (body: target academic year, default
the same year) creates a new draft with new rows for offerings, offering terms,
offering subjects, units, lessons (`copied_from_lesson_id`) and prerequisites
(ids remapped), all in one transaction. Lesson *content* versions are not
copied (V4). Offerings, terms and subject links are structure too, so they
are editable only while the version is draft.

**Consequence**: `lessons.slug` is globally unique today. It becomes
**unique per curriculum version** (`UNIQUE(curriculum_version_id, slug)` via
a denormalized `curriculum_version_id` on lessons, kept consistent by the
service and checked in tests).

## R-7 Admin identity, role and bootstrap

**Decision**: new table `admin_users` keyed by the verified auth subject (`sub`),
with grant and revoke columns. The role is resolved **only from this table**
(FR-001). The token's `role` claim is ignored for authorization. A
`require_admin` dependency sits in `backend/app/core/deps.py`. An admin does
**not** need a `students` row, and admin routes never call
`get_or_create_student`.

**Bootstrap**: CLI `backend/scripts/bootstrap_admin.py --user-id <uuid> --email
<email>`, connecting with a separate `BOOTSTRAP_DATABASE_URL` (brief §11.3
`app_bootstrap`). It takes a table lock (`LOCK TABLE admin_users IN EXCLUSIVE
MODE` on PG), refuses if any admin row exists, inserts, and writes an audit entry
with `actor='bootstrap'`. There is no HTTP bootstrap endpoint.
🟥 Exact grants for `app_bootstrap` depend on the 001 T003 role audit.

## R-8 Audit trail

**Decision**: append-only `admin_audit_log` (actor, action, entity_type,
entity_id, `changes` JSON of non-sensitive field diffs, created_at). It is written by
a single helper `record_audit(session, …)` in the same transaction. The runtime
role gets INSERT/SELECT only (no UPDATE/DELETE), set in the migration's
grants once T003 confirms the role names. Enrollment-specific history stays in
`enrollment_history` (FR-018). The audit log covers every admin write (FR-028).

## R-9 Module and routing layout

**Decision**:
- `modules/curriculum`: extended with structure models and services.
- New `modules/enrollment`: the `Enrollment` model moves here from
  `identity`, plus history and transfers.
- New `modules/admin`: admin users, audit, bootstrap service.
- Admin HTTP routers go under `backend/app/api/admin/` (brief §11.2: routers in
  the API layer).

The existing 001 routers inside modules are **not** moved in V2. That
refactor is out of scope and noted as a follow-up.

## R-10 Student context after migration

**Decision**: `_build_context` resolves enrollment → offering →
curriculum version + active offering term → offering subjects of that term →
lessons via units. `/me/context` and `/lessons` keep their 001 response shape.
New snapshot keys (`offering_id`, `offering_term_id`, `curriculum_id`,
`country_code`) are **added** to new conversations' `academic_context_snapshot`.
Old snapshots are never rewritten.
The `default_academic_year_label` fallback in `_current_years` is removed
(FR-031: Admin marks the current year). The seed marks its year current.

## R-11 Admin UI

**Decision**: Next.js route group `frontend/src/app/admin/…` with an `AdminGuard`
that calls `GET /api/v1/admin/me`. It reuses `lib/api.ts`, adds typed admin
client functions in `lib/admin-api.ts`, uses Arabic RTL, and has no new UI
library. Pages: structure (country → curriculum → versions), version editor
(units, lessons, order, prerequisites), years and grades, offerings and terms and
subject links, students and enrollments, transfers, admins, audit log.
