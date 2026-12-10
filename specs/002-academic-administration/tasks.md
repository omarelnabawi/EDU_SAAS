# Tasks: Academic Administration

**Feature**: `002-academic-administration` | **Branch**: `tut_001` (no branch switch)
**Inputs**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md), [quickstart.md](./quickstart.md)

Tests are **required** here. Constitution VII asks for tests of meaningful business
rules, and SC-002…SC-007 can only be proven by tests.

## Format

`- [ ] T### [P?] [US#?] Description with file path`
- **[P]**: can run in parallel (different files, no unfinished dependency).
- **[US#]**: user story from spec.md (US1 admin access, US2 structure, US3
  enrollment, US4 transfer, US5 migration/continuity).
- A task is complete only with evidence (command + exit code, or file path)
  recorded in `specs/002-academic-administration/verification.md`.
  Never mark a task complete on assumption.
- No `git` staging, commits, branch switches, resets or stashes.
- T059–T060 were added after `speckit-analyze` (2026-12-07). They sit in Phase 2 by position; IDs are never renumbered.

---

## Phase 1: Setup & Gate (BLOCKS EVERYTHING)

- [x] T001 Confirm V1 is complete (V1.4 exit) in `specs/001-student-text-learning/verification.md`: T010 go recorded, R-4 approved, 001 T071 Postgres test job runnable. If any is missing, STOP and report to Omar.
- [x] T002 Record Omar/ChatGPT decisions on the five 🟥 approvals listed in `specs/002-academic-administration/plan.md` §"Approvals needed" (R-2, R-3, R-6, R-7, R-10) in `specs/002-academic-administration/research.md`. Any rejection → STOP and replan.
- [x] T003 Create `specs/002-academic-administration/verification.md` with sections for each phase below and an "Evidence" table (task, command, exit code, output excerpt).
- [x] T004 [P] Register a `postgres` pytest marker and a `backend/tests/postgres/conftest.py` fixture that skips unless `TEST_POSTGRES_URL` is set, reusing the 001 T071 database setup, in `backend/pyproject.toml` and `backend/tests/postgres/conftest.py`.
- [x] T005 [P] Add `BOOTSTRAP_DATABASE_URL` (empty value) to `.env.example` and the optional `bootstrap_database_url` setting to `backend/app/core/settings.py`. Production validation must not require it for the API process.

---

## Phase 2: Foundational (BLOCKS ALL USER STORIES)

- [x] T006 Write migration `backend/alembic/versions/0004_academic_model_expand.py`. Create the new tables only, with columns and constraints exactly as in `data-model.md`: `countries` (`code` UNIQUE), `curricula` (UNIQUE (country_id, name_ar)), `academic_offerings` (**UNIQUE (academic_year_id, grade_id, curriculum_version_id)**), `offering_terms` (UNIQUE (offering_id, sequence); CHECK ends_on > starts_on; nullable `legacy_term_id`), `offering_subjects` (UNIQUE (offering_term_id, subject_id)), `units` (UNIQUE (offering_subject_id, sequence)), `lesson_prerequisites` (CHECK lesson_id <> prerequisite_lesson_id; UNIQUE pair; `kind` CHECK IN ('required','recommended','related')), `enrollment_history` (action CHECK per data-model), `transfer_requests` (status CHECK IN ('pending','approved','rejected'); **CHECK decided_by IS NULL OR decided_by <> submitted_by**; partial UNIQUE (source_enrollment_id) WHERE status='pending'), `admin_users`, `admin_audit_log`. Add **nullable** columns: `curriculum_versions.curriculum_id`, `status` (default 'draft', CHECK IN ('draft','active','archived')), `copied_from_version_id`, `activated_at`, `archived_at`; `subjects.code`; `lessons.unit_id`, `curriculum_version_id`, `sequence`, `copied_from_lesson_id`; `enrollments.offering_id`, `active_offering_term_id`, `closed_at`. All FKs `ON DELETE RESTRICT`. Write an exact `downgrade()`. Use text + CHECK, no native ENUM. **Every constraint and index here must also be declared in the SQLAlchemy models' `__table_args__`** (with `sqlite_where`/`postgresql_where` for partial indexes), because tests build their schema with `Base.metadata.create_all` (`backend/tests/conftest.py:62`).
- [x] T007 [P] Add `StrEnum`s mirroring every CHECK set (version status, prerequisite kind, enrollment status incl. `transferred`, history action, transfer status) in `backend/app/modules/curriculum/enums.py` and `backend/app/modules/enrollment/enums.py`, plus `backend/tests/unit/test_enum_check_sync.py`, which parses the migration CHECK strings and asserts equality.
- [x] T008 [P] Create the `modules/admin` package: `AdminUser`, `AdminAuditLog` models in `backend/app/modules/admin/models.py`, and `record_audit(session, *, actor_user_id, action, entity_type, entity_id, changes)` in `backend/app/modules/admin/audit.py`. `changes` must drop keys named like token/secret/password/content/message. Register the models in `backend/app/models_registry.py`.
- [x] T009 [P] Add curriculum structure models `Country`, `Curriculum`, `AcademicOffering`, `OfferingTerm`, `OfferingSubject`, `Unit`, `LessonPrerequisite`, and the new columns on `CurriculumVersion`, `Subject`, `Lesson`, in `backend/app/modules/curriculum/models.py`. Mark deprecated attributes with a `# deprecated (002 R-1)` comment. Declare the same CHECKs, UNIQUEs and partial indexes as T006/T026 in `__table_args__`.
- [x] T010 Create `backend/app/modules/enrollment/` and **move** `Enrollment` from `backend/app/modules/identity/models.py` into `backend/app/modules/enrollment/models.py` (adding `offering_id`, `active_offering_term_id`, `closed_at`), plus `EnrollmentHistory` and `TransferRequest`. Update every import (`identity/service.py`, `core/deps.py`, `scripts/seed.py`, tests). Run the full 001 suite with `uv run pytest` and record the exit code.
- [x] T011 Add the admin error codes from `contracts/api.md` §"Common error codes" (Arabic messages) to `backend/app/core/errors.py`, and map `IntegrityError` for the named constraints (`uq_one_open_enrollment_per_student_year`, offering/slug/sequence uniques, four-eyes CHECK) to their contract codes in one helper in `backend/app/core/errors.py`.
- [x] T012 Add `require_admin` to `backend/app/core/deps.py`. It resolves the active `admin_users` row (revoked_at IS NULL) for `current_user.user_id`, **ignores the token `role` claim**, never calls `get_or_create_student`, and raises `403 admin_required` otherwise. Also add `admin_write_session` (one `session.begin()` transaction per request).
- [x] T013 Create `backend/app/api/admin/__init__.py` with an `admin_router` (prefix `/admin`, dependency `require_admin`) and include it in `backend/app/main.py` under `settings.api_prefix`.
- [x] T014 Run `uv run alembic upgrade head` → `downgrade 0003` → `upgrade head` on SQLite and Postgres, plus `uv run pytest`, `ruff`, `mypy`. Record the evidence in `verification.md`.

- [x] T059 [P] Schema parity test `backend/tests/postgres/test_schema_parity.py` (`@pytest.mark.postgres`): compare the schema produced by `alembic upgrade head` with `Base.metadata` (tables, columns, nullability, unique/check constraints, indexes incl. partial-index predicates), using `alembic.autogenerate.compare_metadata` plus explicit index and constraint inspection. Zero differences are required. Re-run it after T026.
- [x] T060 Apply the RLS stance recorded by 001 T004 to every new table in `0004_academic_model_expand.py` (e.g. `ENABLE ROW LEVEL SECURITY` with no policies for client roles, if T004 decides so), and note in `research.md` that RLS is defense-in-depth only and FastAPI authorization stays mandatory. If T004 has no recorded decision, STOP and ask Omar.

**Checkpoint**: new tables exist, 001 behaviour is unchanged, admin router mounted.

---

## Phase 3: User Story 1 — Bootstrap the first Admin and protect admin access (P1) 🎯 MVP

**Goal**: one controlled bootstrap, admin-only access, admin management.
**Independent test**: spec US1 "Independent Test".

- [x] T015 [US1] Implement `bootstrap_first_admin(session, user_id, email)` in `backend/app/modules/admin/service.py`. Take an exclusive table lock on `admin_users` (PostgreSQL `LOCK TABLE … IN EXCLUSIVE MODE`; no-op on SQLite), refuse if any row exists, insert with `granted_by=NULL`, and `record_audit(actor='bootstrap' system UUID, action='admin.bootstrap')`.
- [x] T016 [US1] Create the CLI `backend/scripts/bootstrap_admin.py` (`--user-id`, `--email`). It connects with `BOOTSTRAP_DATABASE_URL` (falling back to `DATABASE_URL` only when `APP_ENV=dev`). With `AUTH_MODE=supabase` it MUST first confirm the user id exists in `auth.users` with the given email (read-only query) and refuse otherwise (spec US1/AC1 "verified identity"). It exits 0 on create and non-zero with an Arabic+English message if an admin exists. There is no HTTP endpoint.
- [x] T017 [P] [US1] Implement `grant_admin` and `revoke_admin` in `backend/app/modules/admin/service.py`. Revoke locks the active admin rows `FOR UPDATE`, refuses the last active admin with `409 last_admin`, and audits both actions.
- [x] T018 [US1] Add routes `GET /admin/me`, `GET/POST /admin/admins`, `POST /admin/admins/{user_id}/revoke` per `contracts/api.md`. Grant accepts `{user_id, email}`; with `AUTH_MODE=supabase` the user must exist in `auth.users` (same check as T016), otherwise `404 not_found`, in `backend/app/api/admin/admins.py`, using Pydantic request/response schemas in `backend/app/api/admin/schemas.py`.
- [x] T019 [P] [US1] Add `GET /admin/audit-log` (filters entity_type, entity_id, actor; cursor pagination) in `backend/app/api/admin/audit.py`.
- [x] T020 [P] [US1] Tests in `backend/tests/integration/test_admin_access.py`: bootstrap creates exactly one admin and the second run refuses (US1/AC1–2); a student token gets `403 admin_required` on **every** route in `admin_router` (iterate `app.routes`, SC-002); a token with `role=admin` claim but no DB row is refused (FR-001); last-admin revoke refused; audit row written per write.
- [x] T021 [P] [US1] Test in `backend/tests/integration/test_admin_no_transcripts.py`: walk the OpenAPI schema for `/api/v1/admin/*` and assert no response model exposes message, summary or learning-profile fields. An admin calling any 001 conversation route for another student's conversation gets refused (FR-005, US1/AC5). Also assert that no **student** endpoint response model exposes prerequisite fields (FR-030).
- [x] T022 [US1] Frontend: `frontend/src/lib/admin-types.ts` and `frontend/src/lib/admin-api.ts` (typed client using the existing `lib/api.ts` fetch + auth token), plus `frontend/src/components/AdminGuard.tsx` calling `GET /admin/me` and showing an Arabic "غير مصرح" page on 403.
- [x] T023 [US1] Frontend: `frontend/src/app/admin/layout.tsx` (`dir="rtl"`, `lang="ar"`, sidebar nav), `frontend/src/app/admin/page.tsx` (overview), `frontend/src/app/admin/admins/page.tsx` (list/grant/revoke) and `frontend/src/app/admin/audit/page.tsx`. Map each error code to an Arabic message.

**Checkpoint**: an admin exists, students are locked out, and the audit trail works.

---

## Phase 4: User Story 5 — Move to the approved model without disrupting students (P1)

**Goal**: backfill demo data and switch the student path to the new model, so
every 001 journey behaves the same.
**Independent test**: spec US5 "Independent Test" + quickstart §1.
**Must finish before Phases 5–7** (enrollment and structure services depend on the switched columns).

- [x] T024 [US5] Create `backend/scripts/snapshot_counts.py`. It prints JSON counts of enrollments, lessons, lesson_versions, conversations, messages, rolling_summaries, learning_profiles, and a hash of each conversation's `academic_context_snapshot` + `lesson_version_id`.
- [x] T025 [US5] Write data migration `backend/alembic/versions/0005_academic_model_backfill.py` implementing **exactly** the mapping table in `research.md` R-2: countries (`EG` → name_ar «مصر»), curricula, version `curriculum_id` + `status='active'`, offerings, offering_terms (`legacy_term_id`), offering_subjects for every term of the offering, a default unit «الوحدة الأولى» per offering subject, lesson `unit_id`/`curriculum_version_id`/`sequence`, enrollment `offering_id`/`active_offering_term_id`, and one `enrollment_history` row `action='migrated'` per enrollment. If several academic years have `is_current=true`, keep only the one with the latest `starts_on` (log which ones were cleared). **Abort with a clear error if any academic year has more than one curriculum version.** Idempotent (re-run safe). The downgrade clears the backfilled values and rows.
- [x] T026 [US5] Write migration `backend/alembic/versions/0006_academic_model_switch.py`. Set NOT NULL on `curriculum_versions.curriculum_id`, `lessons.unit_id`, `lessons.curriculum_version_id`, `enrollments.offering_id`, `enrollments.active_offering_term_id`. Make the deprecated columns nullable. Drop `uq_enrollment_student_year` and create **`uq_one_open_enrollment_per_student_year ON enrollments (student_id, academic_year_id) WHERE status IN ('active','suspended')`** (`postgresql_where` + `sqlite_where`). Extend the enrollment status CHECK to `('active','suspended','closed','transferred')`. Replace the global `lessons.slug` UNIQUE with UNIQUE (curriculum_version_id, slug). Add `uq_single_current_academic_year` (partial unique WHERE is_current; T025 has already reduced to one). Write an exact downgrade.
- [x] T027 [US5] Rewrite `_build_context` and `_current_years` in `backend/app/modules/identity/service.py` per research R-10: enrollment → offering → curriculum version + active offering term → offering subjects of that term. Remove the `default_academic_year_label` fallback (and the setting, if unused). Keep the `ResolvedContext.as_payload()` shape and add only `offering_id`, `curriculum_id`, `country_code`. `term_id` = offering_term_id.
- [x] T028 [US5] Update the lesson listing and access checks in `backend/app/modules/curriculum/service.py`: lessons are those whose unit belongs to an offering subject of the enrollment's active offering term, ordered by unit.sequence then lesson.sequence, with published-only and out-of-context rules unchanged.
- [x] T029 [US5] Add the additive snapshot keys (`offering_id`, `offering_term_id`, `curriculum_id`, `country_code`) to **new** conversations' `academic_context_snapshot` in `backend/app/modules/conversations/service.py`. Never update existing snapshots.
- [x] T030 [US5] Update `backend/scripts/seed.py` to create data in the new model (country, curriculum, active version, offering, offering term, offering subject, unit, lesson, enrollment with active term), mark the year current, and stay idempotent.
- [x] T031 [P] [US5] Test `backend/tests/integration/test_migration_backfill.py`: build a 0003-state DB with the old seed, run snapshot → upgrade head → snapshot, and assert equal counts and hashes, every enrollment mapped, one `migrated` history row each, abort on two versions in one year, and downgrade → upgrade round-trip (FR-026, FR-027, SC-007).
- [x] T032 [P] [US5] Run the 001 suites (`tests/integration/test_identity.py`, `test_lessons.py`, `test_conversations.py`, `test_student_persistence.py`, `test_lifecycle.py`, `tests/contract/test_openapi_contract.py`) against the new model and record the results. **Allowed changes**: update `seed_world` in `backend/tests/conftest.py` to build new-model data (offering, offering term, unit, enrollment with `offering_id`/`active_offering_term_id`), and rewrite `test_duplicate_enrollment_in_same_year_is_rejected` in `tests/integration/test_constraints.py` to the partial-index rule (second **open** enrollment refused; closed + new allowed). **No assertion** in the student-journey tests may change. Show the diff of every test file to Omar for approval (US5/AC2–3, SC-007).

**Checkpoint**: students see no difference, and the data now lives in the approved model.

---

## Phase 5: User Story 2 — Manage the academic structure (P1)

**Goal**: admins build and version curricula.
**Independent test**: spec US2 "Independent Test" + quickstart §4 steps 1–4.

- [x] T033 [P] [US2] Reference-data service in `backend/app/modules/curriculum/admin_reference.py`: create/rename/archive for countries and curricula; academic years (dates CHECK) and `make_current` (unset others, then set, in one transaction); grades; global subjects (`code` UNIQUE). Audit every write.
- [x] T034 [US2] Version lifecycle service in `backend/app/modules/curriculum/versions.py`: `create_draft`, `activate` (draft→active only; requires ≥1 offering with ≥1 term; sets `activated_at`), `archive` (active→archived; refused while open enrollments reference its offerings). Add `lock_version_for_structure(session, version_id)`, which does `SELECT … FOR UPDATE` and raises `409 version_not_draft` unless the status is `draft` (FR-012).
- [x] T035 [US2] Deep copy `copy_version(session, source_id, version_label, academic_year_id|None)` in `backend/app/modules/curriculum/versions.py`. In one transaction, create a new draft (`copied_from_version_id`) and copy offerings (re-targeted to `academic_year_id` if given), offering terms, offering subjects, units, lessons (`copied_from_lesson_id`, same slug and sequence) and prerequisites with remapped ids. Never modify the source and do not copy lesson_versions (FR-032).
- [x] T036 [US2] Structure service in `backend/app/modules/curriculum/structure.py`. Every function first calls `lock_version_for_structure`. Covers: offerings (UNIQUE year+grade+version), offering terms (dates within the academic year, no overlap inside the offering → `422 term_dates_invalid`), offering subjects, units, lessons (structure only: title, slug, sequence; FR-014), atomic full reorder of units and lessons, and delete only without dependants (`409 has_dependants`).
- [x] T037 [US2] Prerequisites in `backend/app/modules/curriculum/prerequisites.py`: `add_prerequisite` locks the version, rejects cross-version pairs (`422 cross_version_prerequisite`), and runs a recursive CTE from `prerequisite_lesson_id` over `lesson_prerequisites`. If it reaches `lesson_id` (or the ids are equal) → `409 prerequisite_cycle` with `details.path` (research R-5). Also `remove_prerequisite`.
- [x] T038 [US2] Routes in `backend/app/api/admin/reference.py`, `backend/app/api/admin/versions.py` (list/create/copy/activate/archive/tree) and `backend/app/api/admin/structure.py`, exactly as listed in `contracts/api.md` §Reference data, §Curriculum versions and §Structure. Every write goes through `admin_write_session` and `record_audit`.
- [x] T039 [P] [US2] Unit tests `backend/tests/unit/test_prerequisite_cycles.py`: self-loop, 2-cycle, 3-cycle, 5-cycle refused; a DAG with diamonds accepted; all three kinds count as edges (SC-004).
- [x] T040 [P] [US2] Integration tests `backend/tests/integration/test_admin_structure.py`: US2/AC1–9. Hierarchy create and list; offering uniqueness; term overlap refused; subject reused across offerings; order scoped per version; structural write on active → `version_not_draft`; copy produces equal tree shape with new ids and an untouched source; archive refused while enrollments are open; delete with dependants refused.
- [x] T041 [US2] Frontend `frontend/src/app/admin/structure/page.tsx` (countries → curricula → versions with status badges, create, copy, activate and archive with an in-page confirmation step since `confirm()` is unavailable) and `frontend/src/app/admin/versions/[id]/page.tsx` (tree editor: offerings, terms, subjects, units, lessons, up/down reorder, prerequisite add/remove, read-only when not draft).
- [x] T042 [P] [US2] Frontend `frontend/src/app/admin/reference/page.tsx`: academic years (make current), grades, global subjects.

**Checkpoint**: admins can build a curriculum version and activate or copy it.

---

## Phase 6: User Story 3 — Administer enrollments and term progression (P1)

**Goal**: governed and audited enrollment lifecycle.
**Independent test**: spec US3 "Independent Test" + quickstart §4 step 5.

- [x] T043 [US3] Enrollment service in `backend/app/modules/enrollment/service.py`: `enroll` (the offering's version must be `active` and its year must equal `academic_year_id`; the term must belong to the offering), `suspend` (reason required), `reactivate` (refuse if another open enrollment exists → `409 enrollment_conflict`), `close` (reason required; sets `closed_at`), `change_term` (same offering, else `422 term_not_in_offering`; reason required). Every function writes **exactly one** `enrollment_history` row and one audit row in the same transaction, following the transitions in `data-model.md` (`invalid_enrollment_transition` otherwise). Map the partial-index violation to `409 enrollment_conflict`.
- [x] T044 [US3] Student search and enrollment routes in `backend/app/api/admin/enrollments.py` per `contracts/api.md` §Students & enrollments. Student search returns id, email, display_name and status only.
- [x] T045 [P] [US3] Integration tests `backend/tests/integration/test_admin_enrollment.py`: US3/AC1–6. Second open enrollment refused; suspended holds the slot; reactivate conflict; closed then new enrollment in the same year allowed; term from another offering refused; history count equals operation count (SC-005); a forced failure after the history insert leaves no change (FR-019); the student sees the new term's lessons and old conversations unchanged.
- [x] T046 [P] [US3] Postgres concurrency test `backend/tests/postgres/test_enrollment_concurrency.py` (`@pytest.mark.postgres`): 50 concurrent `enroll` calls for the same student and year → exactly 1 success and 49 `enrollment_conflict` (SC-003). Also a concurrent make-current on two years → exactly one current.
- [x] T047 [US3] Frontend `frontend/src/app/admin/students/page.tsx` (search) and `frontend/src/app/admin/students/[id]/page.tsx` (enrollments, actions with a required reason field, history timeline, current-term change).

**Checkpoint**: enrollment is fully administrable with history.

---

## Phase 7: User Story 4 — Transfer between curriculum versions with four-eyes approval (P2)

**Goal**: atomic, four-eyes transfers entered by admins.
**Independent test**: spec US4 "Independent Test" + quickstart §4 step 6–7.

- [x] T048 [US4] Transfer service in `backend/app/modules/enrollment/transfers.py`. `submit` validates that the source is open and the target version is `active` with an offering for the same academic year **and** grade (`422 transfer_target_invalid`); one pending per enrollment (`409 transfer_pending_exists`). `approve(request_id, decider, target_offering_term_id)`: refuse `decider == submitted_by` (`403 four_eyes_violation`); conditional `UPDATE … WHERE status='pending'` (0 rows → `409 request_not_pending`); then in the same transaction set the source to `transferred` + `closed_at`, create the target enrollment `active`, write history `transferred_out`/`transferred_in` with `transfer_request_id`, set `target_enrollment_id`/`decided_by`/`decided_at`, and audit. `reject` requires `decision_reason` and changes no enrollment.
- [x] T049 [US4] Routes in `backend/app/api/admin/transfers.py` per `contracts/api.md` §Transfers, including the approve response shape.
- [x] T050 [P] [US4] Integration tests `backend/tests/integration/test_admin_transfers.py`: US4/AC1–6. Different year or grade refused; self-approval refused; approval by a different admin swaps atomically; reject changes nothing; a suspended source is closed as transferred; old conversations keep their lesson_version_id and snapshot (FR-025); a simulated exception after closing the source leaves both enrollments and the request unchanged (SC-006).
- [x] T051 [P] [US4] Postgres concurrency test `backend/tests/postgres/test_transfer_concurrency.py`: two different admins approve the same request concurrently → one success and one `request_not_pending`; exactly one target enrollment exists.
- [x] T052 [US4] Frontend `frontend/src/app/admin/transfers/page.tsx`: submit on a student's behalf (from the student page link), pending list, and approve/reject with a reason. Hide approve for the submitter, while the server still enforces four-eyes.

**Checkpoint**: all user stories complete.

---

## Phase 8: Polish & Verification

- [x] T053 [P] Performance: extend `backend/scripts/measure_performance.py` to seed 5 curricula / 50 offerings / 2,000 lessons and measure admin tree, list and search endpoints, plus 001 student endpoints, against the 001 baseline in `docs/performance.json`. Record the results (SC-009). Add indexes only if measured over target.
- [ ] T054 [P] RTL/Arabic review of every admin page at 390 px and 1280 px. Record defects and fixes with screenshots or notes in `verification.md` (SC-008, FR-029).
- [x] T055 [P] Security review: grep logs and audit rows produced by the test suite for tokens or secrets. Confirm the runtime DB role has no UPDATE/DELETE on `admin_audit_log` and `enrollment_history` (grant SQL per 001 T003 role names) in the migration or runbook.
- [x] T056 Update `how_to_make_it_work.md` (bootstrap admin, new seed) and the student-context section of `specs/001-student-text-learning/contracts/api.md` (additive fields only, linked to 002).
- [ ] T057 Execute `quickstart.md` §1–4 verbatim on Postgres. Record every command, exit code and outcome in `verification.md`, and list anything that did not pass.
- [ ] T058 Run `speckit-converge` on `specs/002-academic-administration` and report the result to Omar for the V2 exit gate.

---

## Dependencies & Execution Order

```
Phase 1 (gate) → Phase 2 (foundation) → Phase 3 US1 ─┐
                                      → Phase 4 US5 ──┼→ Phase 5 US2 → Phase 6 US3 → Phase 7 US4 → Phase 8
```

- US1 and US5 can run in parallel after Phase 2 (different files). Both are P1.
- US2 needs US5 (switched NOT NULL columns, per-version slug) and US1 (admin auth).
- US3 needs US2 (active versions and offerings exist to enroll into).
- US4 needs US3.
- Postgres tests (T046, T051) need T004 and the 001 T071 job.

### Parallel examples

- Phase 2: T007, T008, T009 together, then T010 → T011 → T012 → T013 → T014; T059 and T060 after T006/T009 (T059 needs T004).
- US1: T017, T019, T020, T021 in parallel after T015/T018.
- US5: T031 and T032 in parallel after T025–T030.
- US2: T033, T039 in parallel. T040 and T042 after the routes exist (T038).
- Polish: T053, T054, T055 in parallel.

## Requirement Coverage Map

| Requirement | Tasks |
|---|---|
| FR-001–003 | T012, T015, T016, T020 |
| FR-004 | T017, T018, T020 |
| FR-005 | T021 |
| FR-006–011 | T033–T040 |
| FR-012 | T034, T036, T040 |
| FR-013 | T033, T036, T040 |
| FR-014 | T036 |
| FR-015–019 | T043–T046 |
| FR-020 | T027, T028 |
| FR-021–025 | T048–T051 |
| FR-026–027 | T024–T032 |
| FR-028 | T008, T019, T055 |
| Constitution V/VI (RLS, schema parity) | T059, T060 |
| FR-029 | T023, T041, T047, T052, T054 |
| FR-030 | T028 (no student exposure), T032 |
| FR-031 | T026, T033 |
| FR-032 | T035, T040 |
| SC-001 | T057 (timed manual run) |
| SC-002 | T020, T021 |
| SC-003 | T046 |
| SC-004 | T039 |
| SC-005 | T045 |
| SC-006 | T050, T051 |
| SC-007 | T031, T032 |
| SC-008 | T054 |
| SC-009 | T053 |

## Implementation Strategy

1. **Gate first** (Phase 1). Nothing starts without V1 complete (V1.4 exit) and the 🟥 approvals.
2. **MVP = Phase 2 + US1 + US5**: admin access exists and the data lives in the
   approved model with zero student regression. Stop and review here.
3. Then US2 → US3 → US4. Each ends at a checkpoint with executed tests.
4. Hand off to OpenCode in phase-sized batches. Claude reviews each batch
   (`/code-review`, pytest/ruff/mypy, frontend checks) before the next starts.

## Phase 9: Convergence

- [ ] T061 Get Omar's approval for the T032 assertion change in `backend/tests/integration/test_identity.py` (two-current-years scenario replaced by "second current year is refused") per SC-007 (contradicts)
- [x] T062 Refuse enrollment into archived offerings, curricula or countries in `backend/app/modules/enrollment/service.py` and hide archived items from the enrollment pickers per FR-013 (partial)
- [ ] T063 (SQL written in docs/supabase_roles.sql 2026-12-10; applying it on Supabase is Omar's step) Define the `app_bootstrap` role in `docs/supabase_roles.sql` and apply the append-only revokes (`admin_audit_log`, `enrollment_history`) on Supabase per plan R-7 / T055 (partial)
- [x] T064 Support `?q=&limit=&cursor=` on every admin list endpoint (countries, curricula, years, grades, subjects, versions, admins, transfer requests) per contracts/api.md "Admin conventions" (partial)
- [x] T065 Add up/down unit reordering to `frontend/src/app/admin/versions/[id]/page.tsx` using `PUT /offering-subjects/{id}/unit-order` per FR-010 / T041 (partial)
- [x] T066 Document the extra error codes (`version_incomplete`, `already_revoked`, `reason_required`, `version_not_active`, `order_mismatch`, `year_dates_invalid`, `invalid_kind`) in `contracts/api.md`, or justify them, per plan: contracts (unrequested)
- [x] T067 Record the previously current academic year in the `academic_year.make_current` audit entry (before/after) per FR-028 (partial)

