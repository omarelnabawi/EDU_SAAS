# Feature Specification: Student Text-Based Learning Experience

**Feature Branch**: `001-student-text-learning`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "Allow an authenticated student to access an available published lesson and interact with an AI Tutor through a text-based learning conversation grounded in the approved lesson content. Arabic-first, text-first MVP starting with one historical-event lesson for Egyptian preparatory-stage students."

## Clarifications

### Session 2026-12-06

- Q: When the lesson does not cover a question, may the tutor answer from
  general knowledge, or must it decline and redirect to the lesson?
  → A: Decline to provide an unsupported factual answer and redirect the
  student to relevant approved lesson content. It may explain that the
  requested information is not covered by the current lesson, and it must not
  present general model knowledge as approved or verified historical content.
  (FR-016)
- Q: When a student has several concurrent active enrollments, should the
  system ask the student to choose a context, show all lessons merged, or
  auto-select one? → A: Multiple open enrollments are not a normal supported
  scenario. The approved enrollment model permits only one open enrollment
  (`active` or `suspended`) per student per academic year; the learning context
  is resolved from the eligible enrollment for the current academic year. If an
  unexpected data condition yields multiple eligible contexts, the student is
  asked to select one rather than being shown a merged list or an auto-selected
  context. If no eligible enrollment exists, the existing no-active-enrollment
  message is shown. (FR-024)
- Q: May teachers, parents, or administrators read a student's conversation
  transcripts in the MVP, and under what role? → A: Only the owning student may
  read their conversation transcripts in the MVP. Admins, teachers, and parents
  must not have transcript-reading access in this feature; any future oversight
  or sharing capability requires a separately approved feature and explicit
  privacy rules. (FR-025)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Access an authorized published lesson (Priority: P1)

A student signs in and immediately sees the lessons that belong to their own
academic context. They open one published lesson and read it, ready to start
learning. The student never sees, and cannot reach, a lesson that sits outside
their enrollment.

**Why this priority**: Without lesson access there is no product at all; every
other journey depends on the student reaching the right published content for
their own grade, term, and subject.

**Independent Test**: Sign in as a student with an active enrollment, verify
only that student's published lessons are listed, open one, and confirm the
lesson content is displayed. Attempt to open an out-of-context lesson by direct
link and confirm it is refused.

**Acceptance Scenarios**:

1. **Given** a student with an active enrollment, **When** they sign in,
   **Then** only lessons within their curriculum version, academic year, grade,
   term, and subject are listed.
2. **Given** a student, **When** they open a published lesson,
   **Then** the lesson content is displayed and readable.
3. **Given** a student, **When** they request a lesson outside their academic
   context or a lesson that is not published, **Then** access is denied with a
   clear message and no lesson content is shown.
4. **Given** a student with no active enrollment, **When** they sign in,
   **Then** they see an explanatory message instead of a lesson list.
5. **Given** an unexpected data condition that leaves more than one eligible
   context for the current academic year, **When** the student signs in,
   **Then** they are asked to select one context, and lessons are listed only
   for the context they select — never merged and never silently chosen.

---

### User Story 2 - Hold a text conversation with the AI Tutor (Priority: P1)

The student asks questions about the open lesson in Arabic and receives
explanations grounded in that lesson's approved content. The student can follow
up, ask for simpler explanations, and discuss the historical event without the
tutor inventing facts, sources, or quotations.

**Why this priority**: This is the feature's core value — a personal Arabic
tutor for the lesson. It is worthless without US1 and is the reason the product
exists.

**Independent Test**: Open a published lesson, start a conversation, send
several Arabic questions, and verify replies are grounded in the lesson content,
age-appropriate, and clearly distinguish sourced facts from generated
explanation.

**Acceptance Scenarios**:

1. **Given** an open published lesson, **When** the student sends a question,
   **Then** the tutor replies in Arabic using relevant approved lesson content.
2. **Given** a question whose answer is covered by the lesson, **When** the
   tutor replies, **Then** sourced information is presented as coming from the
   lesson and is distinguishable from the tutor's own explanation.
3. **Given** a question about something the lesson does not cover, **When** the
   tutor replies, **Then** the tutor does not present invented historical facts,
   sources, or quotations as true.
4. **Given** the tutor uses illustrative or fictional dialogue, **When** it is
   shown to the student, **Then** it is explicitly labelled as such and never
   framed as an authentic historical quotation.
5. **Given** an Egyptian preparatory student, **When** they read any reply,
   **Then** the wording is understandable and age-appropriate for that stage.
6. **Given** a question the current lesson does not cover, **When** the tutor
   replies, **Then** it declines to give an unsupported factual answer,
   explains that the information is not covered by the current lesson, and
   redirects the student to relevant approved lesson content — without
   presenting general model knowledge as approved or verified historical
   content.

---

### User Story 3 - Save and resume a conversation later (Priority: P2)

A student can leave a conversation, come back hours or days later, and continue
where they stopped: the earlier messages, a summary of what was discussed, and
the original lesson context are all restored without the student re-explaining
anything.

**Why this priority**: Learning happens in short sessions; without persistence
the student loses their place and the tutor loses context, which degrades the
experience but does not block the first lesson conversation.

**Independent Test**: Start a conversation, send several messages, close the
session, wait past the inactivity timeout, reopen the same lesson, resume the
conversation, and confirm prior context is restored.

**Acceptance Scenarios**:

1. **Given** an existing conversation, **When** the student resumes it,
   **Then** the latest rolling summary, the most recent messages (2–4), and the
   original lesson/version context are loaded.
2. **Given** a student with several conversations for one lesson, **When** they
   view the lesson, **Then** they can choose which conversation to resume or
   start a new one.
3. **Given** a conversation, **When** the student resumes it after the session
   inactivity timeout (initial target 15 minutes, configurable), **Then** the
   long-term learning profile reflects the session that ended and the resumed
   conversation continues coherently.
4. **Given** any exchange, **When** the conversation is saved, **Then** closing
   the application and returning later still shows the full history.
5. **Given** a student's saved conversation, **When** any other account —
   including an administrator, teacher, or parent — attempts to read that
   transcript, **Then** access is refused, and only the owning student can read
   it.

---

### User Story 4 - Keep history faithful when a lesson is updated (Priority: P3)

If the lesson content is later revised and republished, a student's older
conversation still refers to the exact lesson version it started with, so past
learning records remain truthful.

**Why this priority**: Academic integrity requires historical accuracy, but in
the MVP only one lesson version exists, so this matters most as the content
library grows.

**Independent Test**: Update and republish a lesson, then reopen an older
conversation and confirm it still shows the original lesson/version context and
its original messages.

**Acceptance Scenarios**:

1. **Given** a conversation started on lesson version A, **When** version B is
   published, **Then** the conversation remains associated with version A.
2. **Given** an old conversation, **When** the student reopens it, **Then** the
   lesson context displayed is the one recorded when the conversation started.

---

### Edge Cases

- Student has no eligible enrollment for the current academic year → the
  existing no-active-enrollment message, no lesson list, no access.
- An unexpected data condition leaves more than one eligible context for the
  current academic year → the student is asked to select one; contexts are
  never merged and never silently auto-selected.
- Student requests a lesson by direct link that belongs to another academic
  context → denied, no content leaked.
- Lesson exists but is not published → invisible and inaccessible to students.
- Lesson is unpublished or superseded while a conversation is open → the
  conversation stays bound to the version it started with.
- No approved lesson content covers a question → the tutor declines to give an
  unsupported factual answer, notes the topic is not covered by the current
  lesson, and redirects to approved lesson content (FR-016).
- Any account other than the owning student requests a conversation transcript
  → refused; no transcript content is returned (FR-025).
- Student sends empty, extremely long, or non-Arabic messages → handled without
  error and without breaking the conversation.
- AI service fails or times out mid-reply → the student sees a clear failure
  message, and no partial or fabricated answer is stored as an answer.
- Session inactivity timeout expires → session ends, learning profile is
  updated at session end, conversation remains resumable.
- Student signs out or their session expires while typing → the draft is not
  silently sent or lost without notice.
- Student opens the same lesson in two windows → both operate on their own
  session state without corrupting the saved conversation.

## Requirements *(mandatory)*

### Functional Requirements

**Academic Context**

- **FR-001**: System MUST identify the student's active enrollment and current
  academic context after sign-in.
- **FR-002**: System MUST scope lesson access to the applicable curriculum
  version, academic year, grade, term, subject, and lesson.
- **FR-003**: System MUST deny access to any lesson outside the student's
  authorized academic context.
- **FR-004**: System MUST present only lessons the student is entitled to see
  in their lesson list.

**Lesson Content**

- **FR-005**: System MUST make only published lesson versions available to
  students.
- **FR-006**: System MUST bind each conversation to the exact lesson version
  and academic context under which it started.
- **FR-007**: System MUST retain the original lesson/version context of a
  conversation even if the lesson is later updated.

**Learning Conversations**

- **FR-008**: System MUST allow a student to start multiple conversations for
  the same lesson.
- **FR-009**: System MUST allow a student to resume any of their existing
  conversations for that lesson.
- **FR-010**: System MUST ensure each conversation belongs to exactly one
  student and one lesson version.
- **FR-011**: System MUST provide a text-only interaction interface for the
  initial MVP.
- **FR-012**: System MUST persist conversation history so it can be reloaded
  later in full.

**AI Tutor**

- **FR-013**: System MUST ground AI responses in the relevant approved lesson
  content whenever that content is available.
- **FR-014**: System MUST NOT fabricate historical facts, sources, or
  quotations.
- **FR-015**: System MUST produce explanations that are understandable and
  age-appropriate for Egyptian preparatory-stage students, in Arabic.
- **FR-016**: System MUST distinguish sourced information from generated
  explanations and from fictional dialogue, and MUST label fictional dialogue
  as such. When the lesson does not cover a question, the tutor MUST decline to
  provide an unsupported factual answer, MAY explain that the requested
  information is not covered by the current lesson, MUST redirect the student
  to relevant approved lesson content, and MUST NOT present general model
  knowledge as approved or verified historical content.
- **FR-017**: System MUST perform AI orchestration and prompt construction on
  the server side so the client cannot bypass grounding, authorization, or
  prompt rules.
- **FR-018**: System MUST NOT allow the AI to change grades, enrollment,
  academic progress, or learning-profile records.

**Conversation Context and Memory**

- **FR-019**: System MUST load, on reopening a conversation, its latest rolling
  summary, the last 2–4 messages, and the original lesson/version context.
- **FR-020**: System MUST update the rolling summary every 5 exchanges.
- **FR-020a** *(amended by Omar, 2026-12-10, D-17)*: Each AI request MUST include
  the latest rolling summary plus every message not yet covered by it (at least
  the last exchange), so no message is lost between the summary and the recent
  messages. Each refresh MUST merge the previous summary with the new exchanges
  and keep explained topics, review questions with the student's answers and
  correctness, confusions, and the last open offer.
- **FR-021**: System MUST update the long-term learning profile at session end
  only.
- **FR-022**: System MUST apply a session inactivity timeout that is
  configurable, with an initial target of 15 minutes.
- **FR-023**: System MUST NOT load the entire transcript into every AI request.

**Academic Context — Enrollment Resolution**

- **FR-024**: System MUST resolve the student's learning context from the
  eligible enrollment for the current academic year. The approved enrollment
  model permits only one open enrollment (`active` or `suspended`) per student
  per academic year, so multiple open enrollments within the same academic year
  MUST NOT be treated as a normal supported scenario. If an unexpected data
  condition results in more than one eligible context, System MUST ask the
  student to select one rather than silently merging contexts or
  auto-selecting one. If no eligible enrollment exists, System MUST show the
  existing no-active-enrollment message. Whether a suspended enrollment grants
  lesson access follows the existing enrollment-state rules and is unchanged by
  this specification.

**Privacy of Conversations**

- **FR-025**: System MUST treat conversations as private data of the owning
  student, and in the MVP only the owning student MUST be able to read their
  conversation transcripts. Administrators, teachers, and parents MUST NOT have
  transcript-reading access in this feature. Any future oversight or sharing
  capability requires a separately approved feature and explicit privacy rules.

### Key Entities

- **Student**: A learner with an active enrollment; owner of conversations.
- **Academic Context**: The scope of study — curriculum version, academic
  year, grade, term, subject — derived from the student's active enrollment.
- **Lesson**: A unit of learning content within a subject.
- **Lesson Version**: An immutable, published revision of a lesson; a
  conversation is permanently bound to the version it started with.
- **Learning Conversation**: One student's text dialogue about one lesson
  version; holds messages, the rolling summary, and the original academic
  context.
- **Conversation Message**: A single student or tutor entry in a conversation,
  with authorship, order, and whether its content is sourced or generated.
- **Rolling Summary**: A condensed record of the conversation so far, refreshed
  every 5 exchanges, used to restore context without reloading the transcript.
- **Learning Profile**: Long-term record of the student's learning progress and
  characteristics, updated only when a session ends.
- **Session**: A period of active conversation that ends on inactivity
  timeout, sign-out, or explicit closure.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A student with an active enrollment reaches an available
  published lesson within 2 minutes of signing in, on first attempt.
- **SC-002**: 100% of unauthorized lesson-access attempts (outside academic
  context or unpublished) are denied, with zero content leakage in testing.
- **SC-003**: 95% of authorized lesson-open attempts succeed without an error.
- **SC-004**: In a review of 100 sampled tutor replies, 0 present invented
  historical facts, sources, or quotations as authentic, and at least 95
  correctly distinguish sourced information from generated explanation.
- **SC-005**: 100% of conversations are fully restored after closing and
  reopening, including the original lesson/version context.
- **SC-006**: 90% of resumed conversations require no re-explanation of prior
  context by the student (validated by asking the student afterwards).
- **SC-007**: At least 80% of test students complete a full lesson conversation
  from start to finish without assistance.
- **SC-008**: After a session ends, the learning profile reflects that session
  in 100% of observed cases, and is not updated mid-session.
- **SC-009**: Students rate explanations as understandable for their grade in
  at least 4 out of 5 cases during moderated testing.
- **SC-010**: Across testing, 0 unauthorized transcript reads succeed — every
  access attempt by an administrator, teacher, parent, or other student is
  refused — and 100% of out-of-lesson questions receive a decline-and-redirect
  response rather than an unsupported factual answer.

## Assumptions

- Sign-in is provided by the platform's existing authentication service; this
  feature begins after a student is successfully authenticated.
- Arabic is the only interface and conversation language for the MVP.
- Exactly one historical-event lesson is approved and published before release,
  so the lesson list is expected to be small.
- The approved enrollment model permits only one open enrollment (`active` or
  `suspended`) per student per academic year; the learning context is resolved
  from that single eligible enrollment for the current academic year (FR-024).
  Multiple open enrollments are treated as an unexpected data condition, not a
  supported scenario.
- Conversation transcripts are readable only by the owning student in the MVP
  (FR-025); any oversight or sharing capability is out of scope and requires a
  separately approved feature with explicit privacy rules.
- Conversation rename, delete, export, and search are out of scope for the MVP;
  students may only start, resume, and read conversations.
- Message rate limiting and ordinary platform abuse protections apply by
  default and are not re-specified here.
- Delivery must follow the project's approved architecture and governance in
  `AGENTS.md` and `.specify/memory/constitution.md` (modular monolith,
  backend-owned authorization and AI orchestration, frontend limited to
  authentication); those constraints are carried into planning rather than
  restated as user requirements here.
- The long-term learning profile stores progress and characteristics, not raw
  transcripts; the full transcript stays with the conversation.
