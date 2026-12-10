# Phase 1 — API Contract: Student Text-Based Learning Experience

**Feature**: `001-student-text-learning` | **Date**: 2026-12-06
**Source**: `/speckit.plan` Phase 1 · **Authority**: `spec.md`
**Boundary rule**: every application operation below is owned by FastAPI;
the frontend calls only these endpoints, and Supabase JS is used solely to
obtain an authentication token.

## Conventions

- Base path: `/api/v1`. JSON in, JSON out. All timestamps ISO-8601 UTC.
- **Authentication**: `Authorization: Bearer <Supabase access token>` on every
  endpoint except `GET /health`. The server verifies the token signature and
  derives the student identity from it — a client-supplied student id is never
  trusted (FR-017, Constitution V).
- **Authorization**: every endpoint enforces ownership/context server-side:
  enrollment eligibility, published-only content, and conversation ownership.
- **Errors**: uniform body `{ "error": { "code": string, "message": string } }`
  with stable machine-readable codes; Arabic user-facing messages are rendered
  by the frontend from the code.
- **Language**: content and tutor replies are Arabic (FR-015); error `message`
  values are safe to display.

## Endpoints

### Health & session

| Method | Path | Auth | Purpose | Spec refs |
|---|---|---|---|---|
| GET | `/health` | none | liveness/readiness (no data) | Phase 2 foundation |
| GET | `/api/v1/me/context` | student | resolved academic context for the current year | FR-001, FR-002, FR-024 |

**`GET /me/context` → 200**
```json
{
  "student_id": "uuid",
  "academic_context": {
    "academic_year_id": "uuid", "curriculum_version_id": "uuid",
    "grade_id": "uuid", "term_id": "uuid", "subject_id": "uuid"
  },
  "enrollment_status": "active",
  "context_selection_required": false
}
```
- `context_selection_required: true` is returned only for the unexpected
  multi-eligible-context condition (FR-024): the client must prompt the
  student to choose; the server never auto-selects or merges.
- **404 `no_eligible_enrollment`** → frontend shows the existing
  no-active-enrollment message (FR-024).

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/me/context/select` | student | record the student's explicit choice when `context_selection_required` is true |

### Lessons

| Method | Path | Auth | Purpose | Spec refs |
|---|---|---|---|---|
| GET | `/api/v1/lessons` | student | lessons published inside the caller's academic context | FR-003, FR-004, FR-005, SC-003 |
| GET | `/api/v1/lessons/{lesson_id}` | student | one published lesson version with its context | FR-005, FR-006 |

**`GET /lessons` → 200**: `[{ lesson_id, title, subject_label, lesson_version_id, published_at }]`
— only rows where the caller's enrollment is active, the lesson's subject is in
the caller's context, and `lesson_version.status = published`.

> **002 compatibility (additive, 2026-12-10)**: `academic_context.term_id` now carries
> the offering term id; new fields `offering_id`, `curriculum_id`, `country_code` are
> added. New conversation snapshots also gain `offering_term_id`. Old snapshots are never
> rewritten. See `specs/002-academic-administration/contracts/api.md`.

**Errors**: `403 out_of_academic_context` (also for direct-link access),
`404 lesson_not_found` for unpublished/nonexistent lessons (no content leak,
SC-002).

### Conversations

| Method | Path | Auth | Purpose | Spec refs |
|---|---|---|---|---|
| GET | `/api/v1/lessons/{lesson_id}/conversations` | student | list caller's conversations for that lesson | FR-008, FR-009 |
| POST | `/api/v1/lessons/{lesson_id}/conversations` | student | start a conversation (pins lesson version + context snapshot) | FR-006, FR-010 |
| GET | `/api/v1/conversations/{id}` | student | resume payload: summary + last 2–4 messages + original context | FR-007, FR-019, FR-023 |
| GET | `/api/v1/conversations/{id}/messages` | student | full persisted history (paged) | FR-012, SC-005 |
| POST | `/api/v1/conversations/{id}/messages` | student | send a student message; returns the tutor reply | FR-011, FR-013, FR-016 |

**`GET /conversations/{id}` → 200 (resume contract)**
```json
{
  "conversation_id": "uuid",
  "lesson": { "lesson_id": "uuid", "title": "...", "lesson_version_id": "uuid" },
  "academic_context_snapshot": { "curriculum_version_id": "uuid", "academic_year_id": "uuid",
    "grade_id": "uuid", "term_id": "uuid", "subject_id": "uuid" },
  "rolling_summary": { "text": "...", "covered_through_sequence": 12 },
  "recent_messages": [ { "sequence": 11, "role": "student", "content": "..." },
                       { "sequence": 12, "role": "tutor", "content": "...", "grounding": "sourced" } ],
  "session": { "active": true, "expires_at": "ISO-8601" }
}
```
`recent_messages` carries at most 4 and at least 2 entries when available;
the full transcript is never part of an AI request context (FR-023).

**`POST /conversations/{id}/messages` → 200**
```json
{
  "student_message": { "sequence": 13, "role": "student", "content": "..." },
  "tutor_message": { "sequence": 14, "role": "tutor", "content": "...",
                     "grounding": "sourced" },
  "exchange_count": 14,
  "summary_refreshed": false
}
```
- `grounding` ∈ `sourced` \| `generated` \| `declined_redirect` \| `fictional_labelled`
  (FR-013/FR-016) — the frontend may render a label from it but never
  rewrites the text.
- `summary_refreshed: true` when this exchange was the 5th (FR-020).
- **Errors**: `404 conversation_not_found`, `403 not_conversation_owner`
  (SC-010), `409 session_expired` (resume required after inactivity timeout,
  FR-022), `413 message_too_large`, `429 rate_limited`.

### Explicitly out of contract (not built in this feature)

Teacher/parent/admin transcript reads (FR-025), lesson authoring or approval
endpoints (R-8), voice/animation endpoints, multi-agent routes, learning
profile read/write endpoints (profile is written by the server at session end
only — FR-021), and any endpoint that lets the client submit grades,
enrollment, or progress changes (FR-018).

## Data shapes referenced by the contract

Defined in [data-model.md](../data-model.md): `Student`, `Enrollment`,
academic structure, `Lesson`/`LessonVersion`, `Conversation`, `Message`,
`RollingSummary`, `ConversationSession`, `LearningProfile`.

## Security requirements carried by every endpoint

1. Token verified server-side; identity derived from the token (R-3).
2. Ownership and context checks executed per request, not per session (V).
3. No service-role or database credentials in any response (V).
4. No message bodies in application logs (V, privacy).
5. Student input can never alter system/lesson grounding instructions
   (Constitution III; Phase 7 hardening).
