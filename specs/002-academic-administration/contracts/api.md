# API Contract: Academic Administration (002)

**Feature**: `002-academic-administration` | **Date**: 2026-12-07
**Authority**: `spec.md`, `data-model.md` · conventions inherited from
`specs/001-student-text-learning/contracts/api.md` (base path, bearer auth,
error body `{ "error": { "code", "message" } }`, Arabic-safe messages).

## Admin conventions

- Every `/api/v1/admin/*` endpoint requires a verified token **and** an active
  `admin_users` row for the token subject (FR-001/002). Otherwise
  `403 admin_required`, and the response never reveals whether the resource exists.
- Every write is a single transaction that also writes `admin_audit_log`
  (FR-019, FR-028).
- Lists accept `?q=&limit=&cursor=` (limit ≤ 100) and return
  `{ "items": [...], "next_cursor": string|null }`.
- Archiving uses `POST …/archive`. `DELETE` is allowed only on records with no
  dependants inside a **draft** version. Otherwise `409 has_dependants` (FR-013).
- No admin endpoint returns conversation messages, summaries or learning
  profiles (FR-005).

## Common error codes

| HTTP | code | When |
|---|---|---|
| 403 | `admin_required` | caller is not an active admin |
| 404 | `not_found` | entity missing (admin callers only) |
| 409 | `version_not_draft` | structural write on an active or archived version (FR-012) |
| 409 | `invalid_version_transition` | e.g. archived → active |
| 409 | `duplicate` | uniqueness violation (offering, slug, sequence, …) |
| 409 | `has_dependants` | delete or archive blocked |
| 409 | `prerequisite_cycle` | body includes `details.path: [lesson_id…]` (FR-011) |
| 422 | `cross_version_prerequisite` | lessons in different versions |
| 422 | `term_dates_invalid` | outside the year, or overlapping within the offering |
| 409 | `enrollment_conflict` | another open enrollment exists for student + year (FR-016/017) |
| 422 | `term_not_in_offering` | active term from another offering (FR-018) |
| 409 | `invalid_enrollment_transition` | e.g. reactivate a closed enrollment |
| 422 | `transfer_target_invalid` | target version has no offering for same year + grade (FR-021) |
| 409 | `transfer_pending_exists` | a pending request already exists for this enrollment |
| 403 | `four_eyes_violation` | decider is the submitter (FR-022) |
| 409 | `request_not_pending` | already decided (FR-024) |
| 409 | `last_admin` | revoking the last active admin (FR-004) |

Codes added during implementation (2026-12-10, 002 T066; same envelope, Arabic message):

| HTTP | code | When |
|---|---|---|
| 409 | `version_incomplete` | activate a version that has no offering with a term (FR-012) |
| 409 | `already_revoked` | revoke an admin who is already revoked |
| 409 | `invalid_enrollment_transition` | also: transfer from an enrollment that is no longer open |
| 422 | `reason_required` | suspend, close, change term, transfer submit or reject without a reason (FR-018, FR-024) |
| 422 | `version_not_active` | enroll into an offering whose version is not active (FR-012) |
| 422 | `archived_target` | enroll into an archived offering, curriculum or country (FR-013) |
| 422 | `order_mismatch` | a reorder list that is not exactly the current items once each |
| 422 | `year_dates_invalid` | academic year end not after its start |
| 422 | `invalid_kind` | prerequisite kind outside required/recommended/related |

## Endpoints

### Identity

| Method | Path | Purpose | Refs |
|---|---|---|---|
| GET | `/api/v1/admin/me` | `{ user_id, email, is_admin: true }`, or 403. Used by the admin UI guard | FR-001 |
| GET | `/api/v1/admin/admins` | list admins (active + revoked) | FR-004 |
| POST | `/api/v1/admin/admins` | `{ user_id, email }` grant | FR-004 |
| POST | `/api/v1/admin/admins/{user_id}/revoke` | revoke; `409 last_admin` | FR-004 |

Bootstrap is **CLI only** (`backend/scripts/bootstrap_admin.py`), not HTTP (research R-7).

### Reference data

| Method | Path | Purpose | Refs |
|---|---|---|---|
| GET/POST | `/api/v1/admin/countries` | list / create `{code, name_ar}` | FR-006 |
| PATCH | `/api/v1/admin/countries/{id}` | rename | FR-006 |
| POST | `/api/v1/admin/countries/{id}/archive` | archive | FR-013 |
| GET/POST | `/api/v1/admin/curricula` | `?country_id=`; create `{country_id, name_ar}` | FR-006 |
| PATCH, POST archive | `/api/v1/admin/curricula/{id}` | rename / archive | FR-006, FR-013 |
| GET/POST | `/api/v1/admin/academic-years` | create `{label, starts_on, ends_on}` | FR-007 |
| POST | `/api/v1/admin/academic-years/{id}/make-current` | sets the only current year (audited) | FR-031 |
| GET/POST | `/api/v1/admin/grades` | `{label, stage, sort_order}` | FR-007 |
| GET/POST | `/api/v1/admin/subjects` | global subjects `{code, label}` | FR-009 |

### Curriculum versions

| Method | Path | Purpose | Refs |
|---|---|---|---|
| GET | `/api/v1/admin/curricula/{id}/versions` | list with status | FR-006 |
| POST | `/api/v1/admin/curricula/{id}/versions` | create empty draft `{version_label}` | FR-006 |
| POST | `/api/v1/admin/curriculum-versions/{id}/copy` | `{version_label, academic_year_id?}` → new draft deep copy | FR-032 |
| POST | `/api/v1/admin/curriculum-versions/{id}/activate` | draft → active; requires ≥1 offering with ≥1 term | FR-012 |
| POST | `/api/v1/admin/curriculum-versions/{id}/archive` | active → archived; refused while open enrollments use it | FR-012, FR-013 |
| GET | `/api/v1/admin/curriculum-versions/{id}/tree` | full structure: offerings → terms → subjects → units → lessons (+ prerequisites) | FR-007…011 |

### Structure (all require version `draft`, else `409 version_not_draft`)

| Method | Path | Body | Refs |
|---|---|---|---|
| POST | `/api/v1/admin/curriculum-versions/{id}/offerings` | `{academic_year_id, grade_id}` | FR-007 |
| POST | `/api/v1/admin/offerings/{id}/terms` | `{label_ar, sequence, starts_on, ends_on}` | FR-008 |
| PATCH/DELETE | `/api/v1/admin/offering-terms/{id}` | | FR-008 |
| POST | `/api/v1/admin/offering-terms/{id}/subjects` | `{subject_id, sequence}` | FR-009 |
| DELETE | `/api/v1/admin/offering-subjects/{id}` | | FR-009 |
| POST | `/api/v1/admin/offering-subjects/{id}/units` | `{title_ar, sequence}` | FR-010 |
| PATCH/DELETE | `/api/v1/admin/units/{id}` | | FR-010 |
| POST | `/api/v1/admin/units/{id}/lessons` | `{title, slug, sequence}` (structure only; no content) | FR-010, FR-014 |
| PATCH/DELETE | `/api/v1/admin/lessons/{id}` | title, slug | FR-010 |
| PUT | `/api/v1/admin/units/{id}/lesson-order` | `{lesson_ids: [...]}`: full reorder, atomic | FR-010 |
| PUT | `/api/v1/admin/offering-subjects/{id}/unit-order` | `{unit_ids: [...]}` | FR-010 |
| POST | `/api/v1/admin/lessons/{id}/prerequisites` | `{prerequisite_lesson_id, kind}` | FR-011 |
| DELETE | `/api/v1/admin/lesson-prerequisites/{id}` | | FR-011 |

### Students & enrollments

| Method | Path | Purpose | Refs |
|---|---|---|---|
| GET | `/api/v1/admin/students?q=` | search by email or name (no conversation data) | FR-015 |
| GET | `/api/v1/admin/students/{id}/enrollments` | enrollments + history | FR-018 |
| POST | `/api/v1/admin/enrollments` | `{student_id, offering_id, active_offering_term_id}`; offering version must be `active` | FR-015, FR-016 |
| POST | `/api/v1/admin/enrollments/{id}/suspend` | `{reason}` | FR-017 |
| POST | `/api/v1/admin/enrollments/{id}/reactivate` | `{reason?}` | FR-017 |
| POST | `/api/v1/admin/enrollments/{id}/close` | `{reason}` | FR-017 |
| POST | `/api/v1/admin/enrollments/{id}/change-term` | `{offering_term_id, reason}` | FR-018 |
| GET | `/api/v1/admin/enrollments/{id}/history` | ordered history | FR-018 |

### Transfers

| Method | Path | Purpose | Refs |
|---|---|---|---|
| GET | `/api/v1/admin/transfer-requests?status=` | list | FR-021 |
| POST | `/api/v1/admin/transfer-requests` | `{source_enrollment_id, target_curriculum_version_id, reason}`, submitted by the admin on the student's behalf | FR-021 |
| POST | `/api/v1/admin/transfer-requests/{id}/approve` | `{target_offering_term_id, decision_reason?}`; four-eyes; atomic | FR-022, FR-023 |
| POST | `/api/v1/admin/transfer-requests/{id}/reject` | `{decision_reason}` | FR-024 |

**Approve → 200**
```json
{
  "request": { "id": "uuid", "status": "approved", "decided_by": "uuid", "decided_at": "…" },
  "source_enrollment": { "id": "uuid", "status": "transferred" },
  "target_enrollment": { "id": "uuid", "status": "active", "offering_id": "uuid", "active_offering_term_id": "uuid" }
}
```

### Audit

| Method | Path | Purpose | Refs |
|---|---|---|---|
| GET | `/api/v1/admin/audit-log?entity_type=&entity_id=&actor=` | read-only | FR-028 |

## Student-facing endpoints (001) — compatibility

- `GET /api/v1/me/context`, `GET /api/v1/lessons`, `GET /api/v1/lessons/{id}`,
  and conversation endpoints keep their **exact 001 response shape** (FR-026).
- `academic_context.term_id` now carries the `offering_term_id`. Additive
  fields: `offering_id`, `curriculum_id`, `country_code`.
- Lessons are listed for the subjects of the enrollment's **active offering
  term**, ordered by unit sequence then lesson sequence.
- No student endpoint exposes prerequisites in V2 (FR-030).
