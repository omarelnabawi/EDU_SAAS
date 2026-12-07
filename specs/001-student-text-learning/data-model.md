# Phase 1 — Data Model: Student Text-Based Learning Experience

**Feature**: `001-student-text-learning` | **Date**: 2026-12-06
**Source**: `/speckit.plan` Phase 1 · **Authority**: `spec.md` Key Entities +
Constitution VI · **Status**: design-level (no DDL in this file; Alembic owns
all schema changes)

> Logical model only: entities, attributes, relationships, invariants, and
  lifecycle states. Column types/indexes are finalized when migrations are
  written in Phase 2, and any change here goes back through review.

## 1. Entity relationship overview

```text
Student 1 ──── * Enrollment * ──── 1 AcademicYear
                     │
                     └── resolves ──> AcademicContext (grade/term/subject)
                                          │
                                          └── * Lesson * ── 1 Subject
                                                             │
                                                             └── * LessonVersion (immutable)
                                                                      │
Student 1 ──── * Conversation * ──── 1 LessonVersion                 │
      │                │                                             │
      │                ├── * Message                                 │
      │                ├── 0..1 RollingSummary                       │
      │                └── 0..1 ConversationSession                  │
      │                                                             │
      └── 0..1 LearningProfile                                      │
                                                                     │
SourceDocument * ──── approval/publish workflow ────> LessonVersion ─┘
```

## 2. Entities

### Student
Represents an authenticated learner. Identity comes from Supabase Auth; this
table holds only application-side attributes.

| Attribute | Notes |
|---|---|
| `id` (PK) | matches Supabase Auth user id — never accepted from the client as an identity claim |
| `display_name` | optional |
| `status` | active/suspended (application-level) |
| `created_at`, `updated_at` | audit |

### Enrollment *(approved constraint: one open enrollment per student per academic year)*

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `student_id` (FK → Student) | |
| `academic_year_id` (FK) | |
| `grade_id`, `term_id` (FK) | |
| `status` | `active` \| `suspended` \| `closed` — "open" = active or suspended |
| `created_at`, `updated_at` | |

**Invariants**
- **UNIQUE (student_id, academic_year_id)** — enforces the approved rule that a
  student has at most one enrollment (open or otherwise) per academic year;
  multiple open enrollments are therefore an unexpected data condition, not a
  supported state (FR-024).
- Lesson access additionally requires an `active` enrollment (FR-001/FR-003);
  a `suspended` enrollment yields context but not access unless the existing
  enrollment-state rules say otherwise — **not decided in this feature**
  (research R-2/R-12 confirmation).

### Academic structure
`AcademicYear`, `Grade`, `Term`, `Subject`, `CurriculumVersion` — reference
tables that together form the **academic context** required by FR-002 and
Constitution II (country, curriculum, curriculum version, academic year,
grade, term, subject as applicable).

| Entity | Key attributes |
|---|---|
| `CurriculumVersion` | `id`, `country`, `curriculum_name`, `version_label`, `academic_year_id` |
| `AcademicYear` | `id`, `label`, `starts_on`, `ends_on` |
| `Grade` | `id`, `label`, `stage` (preparatory) |
| `Term` | `id`, `academic_year_id`, `grade_id`, `label`, `starts_on`, `ends_on` |
| `Subject` | `id`, `grade_id`, `label`, `curriculum_version_id` |

**Invariants**: terms belong to exactly one year+grade; subjects belong to
exactly one grade and curriculum version (prevents lessons appearing in the
wrong context).

### Lesson

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `subject_id` (FK) | |
| `slug` / `title` | title stored in Arabic (primary language) |
| `created_at` | |

### LessonVersion — **immutable once approved/published**

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `lesson_id` (FK) | |
| `version_number` | **UNIQUE (lesson_id, version_number)** |
| `status` | `draft` → `approved` → `published` (state machine below) |
| `content` | approved lesson content used for grounding (storage choice R-11) |
| `source_document_id` (FK → SourceDocument, nullable) | provenance |
| `approved_by`, `approved_at` | admin approval record (Constitution II) |
| `published_at` | set once on publish |
| `created_at` | |

**Invariants**
- Transition only forward: `draft → approved → published`; no transition out of
  `approved`/`published` (Constitution II immutability). A content change
  creates a **new** `version_number`; rows are never updated in place after
  approval and never deleted.
- Students may only read `published` rows (FR-005).
- Conversations reference `lesson_version_id`, never `lesson_id` (FR-006).

### SourceDocument *(approval workflow)*

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `storage_path` | Supabase Storage object reference (R-11) |
| `status` | `pending` → `approved` → `archived` |
| `approved_by`, `approved_at` | admin approval required before use (Constitution II) |

*Admin UI/API for approval is out of scope for this MVP (research R-8); the
state machine and audit fields exist so the workflow can be exercised later
without schema change.*

### Conversation

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `student_id` (FK) | exactly one owning student (FR-010) |
| `lesson_version_id` (FK) | pinned forever (FR-006, FR-007) |
| `academic_context_snapshot` | curriculum version, academic year, grade, term, subject as of conversation start (FR-006) |
| `status` | `open` \| `ended` (session lifecycle) |
| `started_at`, `last_activity_at`, `ended_at` | |
| `exchange_count` | drives rolling-summary refresh (FR-020) |

**Invariants**: a conversation's `lesson_version_id` and context snapshot are
set at creation and never rewritten — later lesson publication cannot alter
historical conversations (US4, FR-007). Multiple conversations per
(student, lesson version) are allowed (FR-008); uniqueness is deliberately
absent there.

### Message

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `conversation_id` (FK) | |
| `sequence` | **UNIQUE (conversation_id, sequence)** — stable ordering |
| `role` | `student` \| `tutor` |
| `content` | text only (FR-011) |
| `grounding` | `sourced` \| `generated` \| `declined_redirect` \| `fictional_labelled` (FR-013/FR-016) |
| `created_at` | |

**Invariant**: messages are append-only; no update or delete path in this
feature.

### RollingSummary

| Attribute | Notes |
|---|---|
| `conversation_id` (PK, FK) | at most one per conversation |
| `summary_text` | regenerated every 5 exchanges (FR-020) |
| `covered_through_sequence` | which messages the summary covers |
| `updated_at` | |

**Invariant**: on resume, the request context = latest summary + last 2–4
messages + original lesson/version context, never the whole transcript
(FR-019, FR-023).

### ConversationSession *(inactivity timeout)*

| Attribute | Notes |
|---|---|
| `id` (PK) | |
| `conversation_id` (FK) | |
| `started_at`, `last_activity_at`, `ended_at` | |
| `end_reason` | `inactivity` \| `signout` \| `explicit` |
| `profile_written` | ensures the session-end profile write happens exactly once (FR-021, research R-9) |

**Invariant**: timeout is read from configuration (initial target 15 minutes,
FR-022); expiry ends the session, performs the single profile write, and
leaves the conversation resumable.

### LearningProfile

| Attribute | Notes |
|---|---|
| `student_id` (PK, FK) | one per student |
| `profile_json` | progress and characteristics derived from ended sessions only |
| `last_updated_at`, `last_session_id` | |

**Invariant**: written only when a session ends (FR-021); never mid-session;
never contains raw transcripts (assumption in `spec.md`).

## 3. Lifecycle states

```text
LessonVersion:  draft ──approve──> approved ──publish──> published  (terminal, immutable)
SourceDocument: pending ──approve──> approved ──> archived
Enrollment:     active <──> suspended ──> closed        (open = active|suspended)
Conversation:   open ──session end──> ended (resumable → new session)
Session:        active ──inactivity|signout|explicit──> ended  (profile write once)
```

## 4. Constraints, indexing, and integrity (Constitution VI)

- **Referential integrity**: FKs on every relationship above; `ON DELETE`
  restricted for academic history — no cascade that could erase historical
  records.
- **Uniqueness**: enrollment per (student, year); lesson version per
  (lesson, version_number); message sequence per conversation; one summary and
  one learning profile per owner.
- **Transactional boundaries**: creating a conversation with its context
  snapshot, appending a message + incrementing `exchange_count`, and the
  session-end profile write are each single-transaction operations.
- **Indexes** (minimum): `conversation(student_id, lesson_version_id)`,
  `message(conversation_id, sequence)`, `enrollment(student_id, status)`,
  `lesson_version(lesson_id, status)`, `lesson(subject_id)`.
- **pgvector**: no vector column is required for this MVP (research R-5 —
  full lesson content is grounded directly). The extension remains part of the
  approved platform and may be enabled at migration time without affecting
  this model.
- **Migrations**: every statement above lands only via Alembic; no ad-hoc DDL,
  no destructive down-migrations that drop historical tables.

## 5. Privacy and access implications (Constitution V, FR-025)

- Transcript tables (`conversation`, `message`, `rolling_summary`) are readable
  only through endpoints authorized for the owning student; no role in this
  feature grants admin/teacher/parent read.
- Student text and profiles are private data: no logging of message bodies in
  application logs.
- The runtime database role is least-privilege and separate from the migration
  role (research R-2); RLS, if enabled, is defense in depth only.

## 6. Open items tied to this model

| ID | Item | Effect if unresolved |
|---|---|---|
| R-11 | `LessonVersion.content` in PostgreSQL vs Storage | column design finalization |
| R-2 | runtime/migration roles and RLS | grant statements in migrations |
| R-12 | academic-year boundaries for Egypt | seed data correctness |
| R-8 | seed path vs future admin API for the single lesson | Phase 4 seeding approach |
