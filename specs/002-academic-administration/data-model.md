# Data Model: Academic Administration (002)

Logical model for V2. Enumerations are **text + CHECK constraints** with a
matching Python `StrEnum`, plus a test that keeps the two in sync (brief §11.4).
All ids are UUIDs. All tables have `created_at`/`updated_at` (`TimestampMixin`).
`[new]` = new table. `[changed]` = existing table from 001.
`[deprecated]` = kept nullable and no longer read (research R-1).

```
countries ─< curricula ─< curriculum_versions ─< academic_offerings >─ academic_years
                                                   │         └──────── grades
                                                   ├─< offering_terms ─< offering_subjects >─ subjects
                                                   │                        └─< units ─< lessons ─< lesson_versions
                                                   └─< enrollments ─< enrollment_history
lessons ─< lesson_prerequisites >─ lessons        enrollments ─< transfer_requests
admin_users    admin_audit_log
```

## Academic structure

### countries [new]
| Field | Rules |
|---|---|
| code | text, UNIQUE, e.g. `EG` |
| name_ar | text, required |
| is_archived | bool, default false |

### curricula [new]
| Field | Rules |
|---|---|
| country_id | FK countries RESTRICT |
| name_ar | required; UNIQUE (country_id, name_ar) |
| is_archived | bool |

### curriculum_versions [changed]
| Field | Rules |
|---|---|
| curriculum_id | FK curricula RESTRICT; NOT NULL after 0006 |
| version_label | existing; UNIQUE (curriculum_id, version_label) |
| status | `draft` \| `active` \| `archived` (CHECK); transitions draft→active→archived only |
| copied_from_version_id | FK self, nullable |
| activated_at, archived_at | timestamps, nullable |
| country, curriculum_name, academic_year_id | [deprecated] |

### academic_years [changed]
- `is_current`: at most one true, enforced by a partial unique index
  `uq_single_current_academic_year ON academic_years ((true)) WHERE is_current`
  (FR-031). Changing it is an audited admin action.

### grades — unchanged.

### academic_offerings [new]
| Field | Rules |
|---|---|
| academic_year_id, grade_id, curriculum_version_id | FKs RESTRICT; **UNIQUE (academic_year_id, grade_id, curriculum_version_id)** |
| is_archived | bool |

### offering_terms [new]
| Field | Rules |
|---|---|
| offering_id | FK RESTRICT |
| label_ar, sequence | UNIQUE (offering_id, sequence) |
| starts_on, ends_on | CHECK ends_on > starts_on; service: within the academic year, no overlap inside the offering |
| legacy_term_id | FK terms, nullable (backfill trace) |

### subjects [changed → global]
- `label` stays; `code` added (UNIQUE, nullable until backfilled).
- `grade_id`, `curriculum_version_id` [deprecated] — subjects are global.

### offering_subjects [new]
| Field | Rules |
|---|---|
| offering_term_id | FK RESTRICT |
| subject_id | FK RESTRICT; UNIQUE (offering_term_id, subject_id) |
| sequence | int |

### units [new]
| Field | Rules |
|---|---|
| offering_subject_id | FK RESTRICT |
| title_ar, sequence | UNIQUE (offering_subject_id, sequence) |

### lessons [changed]
| Field | Rules |
|---|---|
| unit_id | FK units RESTRICT; NOT NULL after 0006 |
| curriculum_version_id | FK, denormalized for version-scoped rules (R-6); must equal the unit's version (service + test) |
| sequence | UNIQUE (unit_id, sequence) |
| slug | UNIQUE (curriculum_version_id, slug), replacing the global UNIQUE |
| copied_from_lesson_id | FK self, nullable |
| subject_id | [deprecated] |

### lesson_prerequisites [new]
| Field | Rules |
|---|---|
| lesson_id, prerequisite_lesson_id | FKs; CHECK lesson_id <> prerequisite_lesson_id; UNIQUE pair |
| kind | `required` \| `recommended` \| `related` (CHECK) |
| curriculum_version_id | both lessons must belong to it (service); no cycles (R-5) |

### lesson_versions — unchanged (V4 owns content lifecycle).

## Enrollment

### enrollments [changed; model moves to `modules/enrollment`]
| Field | Rules |
|---|---|
| student_id, academic_year_id | existing |
| offering_id | FK academic_offerings; NOT NULL after 0006; offering's year = academic_year_id (service) |
| active_offering_term_id | FK offering_terms; must belong to offering_id (service + test) |
| status | `active` \| `suspended` \| `closed` \| `transferred` (CHECK) |
| closed_at | nullable |
| grade_id, term_id | [deprecated] |
| **Index** | `uq_one_open_enrollment_per_student_year (student_id, academic_year_id) WHERE status IN ('active','suspended')`; drops `uq_enrollment_student_year` |

State transitions (all write `enrollment_history` in the same transaction):

```
(new) → active
active ⇄ suspended          (reactivate only if no other open enrollment)
active|suspended → closed
active|suspended → transferred   (only via approved transfer)
closed/transferred: terminal
```

### enrollment_history [new] — append-only
| Field | Rules |
|---|---|
| enrollment_id | FK |
| action | `created` \| `suspended` \| `reactivated` \| `closed` \| `term_changed` \| `transferred_out` \| `transferred_in` \| `migrated` (CHECK) |
| from_status, to_status, from_offering_term_id, to_offering_term_id | nullable |
| actor_user_id | required (auth subject; `bootstrap`/`migration` use a fixed system UUID) |
| reason | text, required for suspend/close/term change |
| transfer_request_id | FK, nullable |

### transfer_requests [new]
| Field | Rules |
|---|---|
| source_enrollment_id | FK |
| target_curriculum_version_id | FK; must have an offering with the same year + grade (service) |
| target_offering_id, target_offering_term_id | set on approval |
| status | `pending` \| `approved` \| `rejected` (CHECK) |
| submitted_by, decided_by | auth subjects; **CHECK decided_by IS NULL OR decided_by <> submitted_by** (four-eyes) |
| reason, decision_reason | text |
| decided_at | nullable |
| target_enrollment_id | FK, set on approval |
| Index | partial UNIQUE (source_enrollment_id) WHERE status='pending' — one pending request per enrollment |

## Admin

### admin_users [new]
| Field | Rules |
|---|---|
| user_id | auth subject; PK |
| email | text |
| granted_by, granted_at | `granted_by` null only for bootstrap |
| revoked_by, revoked_at | active = revoked_at IS NULL; cannot revoke the last active admin (service, R-4) |

### admin_audit_log [new] — append-only
| Field | Rules |
|---|---|
| actor_user_id | required |
| action | text (e.g. `curriculum_version.activate`) |
| entity_type, entity_id | required |
| changes | JSON: field diffs, never tokens, secrets or transcript text |

## Invariants → enforcement

| Invariant | Where |
|---|---|
| One open enrollment per student per year | partial unique index + 409 mapping |
| Active term belongs to offering | service + integration test |
| Offering unique per year+grade+version | UNIQUE |
| Structure editable only in draft | version row lock + status check |
| No prerequisite cycles | recursive check under version lock |
| Four-eyes | CHECK + service |
| Transfer applied once | conditional UPDATE on `status='pending'` |
| Exactly ≤1 current year | partial unique index |
| ≥1 active admin | row lock + count |
| History for every enrollment change | single service function writes both; test asserts counts |
| Conversations keep original context | no write path touches `conversations` (test) |
