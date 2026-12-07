# Feature Specification: Academic Administration

**Feature Branch**: `002-academic-administration` (spec folder only; work stays on git branch `tut_001` per Omar)

**Created**: 2026-12-07

**Status**: Draft

**Input**: User description: "Introduce an Admin role and the approved academic model so the platform is not hardcoded to one curriculum: first-Admin bootstrap; countries → curricula → curriculum versions; academic offerings (year + grade + curriculum version), offering terms, global subjects via offering subjects, units → lessons (structure only); version-scoped sequence and pedagogical prerequisites without cycles; enrollment administration (one open enrollment per student per academic year); active offering term with audited history; curriculum-version transfer with four-eyes approval; migrate the demo data model without changing the student experience; Arabic RTL admin UI." (Roadmap V2, Project Master Brief §3.2, §4.2, §4.3, §10, §11.3, §14.)

## Clarifications

### Session 2026-12-07

- Q: Do students submit curriculum transfer requests themselves in V2?
  → A: No. In V2 an Admin enters the request on the student's behalf, and a
  different Admin must approve it (four-eyes). A student-facing request
  screen is deferred to a later approved feature. (US4, FR-021)
- Q: Is a single Admin role enough, or are sub-roles needed? → A: A single
  Admin role for V2. Every Admin can perform every V2 admin action, and
  four-eyes still applies to transfers. Sub-roles are deferred. (FR-004)
- Q: How is the current academic year decided, and how do terms progress?
  → A: An Admin explicitly marks exactly one academic year as current. Term
  progression is always a manual Admin action recorded in history. There is
  no automatic date-based rollover. (FR-031, FR-018)
- Q: When does a curriculum version stop allowing structural edits?
  → A: Through explicit activation. Each curriculum version moves draft →
  active → archived. Drafts can be edited freely. Activation by an Admin
  locks the structure (units, lessons, order, prerequisites), and any later
  structural change requires a new version. Only active versions can receive
  offerings with new enrollments. (FR-012, US2/AC7)
- Q: Should a new draft version start as a copy of an earlier version's
  structure? → A: Yes. A new draft is created as a deep copy (new records)
  of a chosen existing version's units, lessons, order and prerequisites.
  Each copied lesson records the lesson it was copied from. The source
  version is never modified. (FR-032, US2/AC9)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bootstrap the first Admin and protect admin access (Priority: P1)

The platform operator creates the very first Admin account through a one-time,
controlled bootstrap step. From then on, only Admins can reach administrative
functions, and the Admin area is fully separate from what students see.

**Why this priority**: Every other story in this feature is an Admin action.
Without a trustworthy way to create the first Admin and to keep everyone else
out of admin functions, nothing else can safely ship.

**Independent Test**: Run the bootstrap on an environment with no Admin,
sign in as that Admin and reach the admin area. Re-run the bootstrap and
confirm it refuses. Sign in as a student and confirm every admin function
is refused.

**Acceptance Scenarios**:

1. **Given** an environment with no Admin, **When** the operator runs the
   bootstrap with a verified identity, **Then** exactly one Admin is created
   and the action is recorded in the audit trail.
2. **Given** an environment that already has an Admin, **When** the bootstrap
   is run again, **Then** it refuses and changes nothing.
3. **Given** a signed-in student, **When** they request any admin function,
   **Then** access is denied and no administrative data is returned.
4. **Given** a signed-in Admin, **When** they open the admin area, **Then**
   all text is in Arabic and the layout is right-to-left.
5. **Given** a signed-in Admin, **When** they try to read any student's
   conversation transcript, **Then** access is refused (001 FR-025 still applies).

---

### User Story 2 - Manage the academic structure (Priority: P1)

An Admin defines where the curriculum comes from (country, curriculum,
curriculum version) and what each offering contains: the academic year, grade
and curriculum version, its terms, the subjects taught in each term, units
within a subject, and lessons within a unit. The Admin orders units and
lessons within a curriculum version and records pedagogical prerequisites
between lessons.

**Why this priority**: This is the core reason for the feature. The platform
must support more than the one hardcoded demo structure before any content
workflow (V3/V4) can be built on top of it.

**Independent Test**: As an Admin, create a country, curriculum, curriculum
version, offering, two terms, a subject linked to one term, a unit and two
lessons. Order them, add a prerequisite, attempt a cyclic prerequisite (it is
refused), then create a new curriculum version and confirm the previous one
remains intact and viewable.

**Acceptance Scenarios**:

1. **Given** an Admin, **When** they create a country, a curriculum in it,
   and a curriculum version of that curriculum, **Then** each is saved and
   listed under its parent.
2. **Given** a curriculum version, an academic year and a grade, **When**
   the Admin creates an offering, **Then** only one offering can exist for
   that combination.
3. **Given** an offering, **When** the Admin adds terms, **Then** each term
   belongs to that offering only and term dates must fall in order without
   overlapping within the offering.
4. **Given** a global subject (e.g. «الدراسات الاجتماعية»), **When** the
   Admin links it to an offering term, **Then** the same subject can be
   reused by other offerings without duplicating the subject itself.
5. **Given** an offering subject, **When** the Admin creates units and
   lessons and sets their order, **Then** the order is kept per curriculum
   version and does not affect any other version.
6. **Given** two lessons, **When** the Admin records a prerequisite of type
   required, recommended or related, **Then** it is saved; **When** a new
   prerequisite would create a cycle, **Then** it is refused with a clear
   message naming the conflict.
7. **Given** an active curriculum version, **When** the Admin attempts a
   structural change (adding, removing or reordering units/lessons, or
   changing prerequisites), **Then** it is refused and the Admin is directed
   to create a new draft version, while the active version and everything
   linked to it stay unchanged and viewable.
8. **Given** a draft curriculum version, **When** the Admin edits its
   structure and then activates it, **Then** edits succeed while it is a draft
   and are refused after activation.
9. **Given** an active curriculum version, **When** the Admin creates a new
   draft from it, **Then** the draft contains a copy of its units, lessons,
   order and prerequisites as new records, each copied lesson references its
   origin, and the source version is unchanged.

---

### User Story 3 - Administer enrollments and term progression (Priority: P1)

An Admin enrolls a student in an offering for an academic year, sets the
student's current term, suspends, reactivates or closes the enrollment, and
moves the student to the next term. Every change is recorded with who did it,
when and why.

**Why this priority**: Enrollment is what connects a student to lessons. The
demo relies on hand-seeded enrollment rows; a real product needs these
operations to be governed and auditable.

**Independent Test**: As an Admin, enroll a student, set term 1, attempt a
second open enrollment in the same year (refused), suspend, attempt a new
enrollment while suspended (refused), reactivate, advance to term 2, and
confirm the history shows every step in order. Sign in as the student and
confirm lessons follow the current term.

**Acceptance Scenarios**:

1. **Given** a student with no open enrollment in an academic year, **When**
   an Admin enrolls them in an offering for that year, **Then** the enrollment
   is created as active with an active term from that offering.
2. **Given** a student with an active or suspended enrollment in an academic
   year, **When** anyone attempts another enrollment for that same year,
   **Then** it is refused, even if attempted concurrently.
3. **Given** a suspended enrollment, **When** an Admin reactivates it,
   **Then** it succeeds only if no other open enrollment exists for that
   student and year.
4. **Given** an active enrollment, **When** an Admin changes the active term,
   **Then** the new term must belong to the enrollment's offering, and the
   change and its reason are recorded in history in the same step.
5. **Given** any enrollment change, **When** part of it fails, **Then** no
   part of it is saved (no half-applied changes).
6. **Given** a student whose active term changed, **When** they next open the
   lesson list, **Then** they see lessons for the new term, while their
   existing conversations remain pinned to their original lesson versions.

---

### User Story 4 - Transfer a student between curriculum versions with four-eyes approval (Priority: P2)

A student moves to a different curriculum version within the same academic
year and grade. A transfer request is submitted, an Admin who is not the
submitter reviews it, and on approval the old enrollment is closed as
transferred and the new one is opened in a single step.

**Why this priority**: Transfers are real but infrequent. They depend on US2
and US3 being in place, and an Admin can handle the rare case manually
until this ships.

**Independent Test**: Submit a transfer request for an enrolled student, try
to approve it as the same person who submitted it (refused), approve it as a
different Admin, and confirm the source enrollment is closed as transferred,
the target enrollment is active, history and request status are updated,
and the student's old conversations are unchanged.

**Acceptance Scenarios**:

1. **Given** a student with an open enrollment, **When** a transfer request
   is submitted to another curriculum version that has an offering for the
   same academic year and grade, **Then** the request is recorded as pending.
2. **Given** a transfer request to a different academic year or grade,
   **When** it is submitted, **Then** it is refused.
3. **Given** a pending request, **When** the person who submitted it tries
   to approve it, **Then** approval is refused (four-eyes).
4. **Given** a pending request, **When** a different Admin approves it,
   **Then** in one indivisible step the source enrollment is closed as
   transferred, the target enrollment is created as active with a chosen
   term, history is written, and the request is marked approved.
5. **Given** a pending request, **When** an Admin rejects it with a reason,
   **Then** no enrollment changes and the request is marked rejected.
6. **Given** a completed transfer, **When** the student resumes an old
   conversation, **Then** it still uses its original lesson version and
   academic context snapshot.
7. **Given** a student who wants a transfer, **When** they ask the school,
   **Then** an Admin enters the request on their behalf. V2 has no
   student-facing request screen.

---

### User Story 5 - Move to the approved model without disrupting students (Priority: P1)

Existing demo data (academic years, grades, terms, subjects, lessons, lesson
versions, enrollments, conversations) is carried into the approved academic
model. Students see the same context, the same lessons and the same
conversations before and after the change.

**Why this priority**: The approved model replaces the simplified demo
structure. If the move breaks existing student journeys or history, it
violates the constitution's data-integrity principle.

**Independent Test**: Take a snapshot of the V1 data, apply the change,
then run the 001 student journey (sign in → context → lessons → resume
conversation → send message) and compare against the snapshot.

**Acceptance Scenarios**:

1. **Given** V1 data, **When** the model change is applied, **Then** every
   enrollment, lesson, lesson version and conversation is still present and
   linked to the equivalent records in the new structure.
2. **Given** a student after the change, **When** they sign in, **Then** they
   see the same academic context and lesson list as before.
3. **Given** a conversation created before the change, **When** it is resumed,
   **Then** it shows the same lesson version, summary and messages.
4. **Given** the change, **When** it is reversed in a non-production
   environment, **Then** the previous structure and data are restored.

---

### Edge Cases

- Two Admins enroll the same student in the same year at the same moment →
  exactly one succeeds; the other receives a clear conflict message.
- Two Admins approve the same transfer request at the same moment → it is
  applied once; the second sees it is no longer pending.
- Transfer target curriculum version has no offering for the student's year
  and grade → submission refused.
- A source enrollment is suspended when the transfer is approved → the
  suspended enrollment is closed as transferred (it holds the slot, so it
  must be released in the same step).
- Admin tries to delete a country, curriculum, version, offering, term,
  subject link, unit or lesson that has dependants (enrollments, lesson
  versions, conversations) → refused; archiving is used instead of deleting.
- Prerequisite between lessons in different curriculum versions → refused
  (prerequisites are version-scoped).
- A lesson that is its own prerequisite → refused as a cycle.
- Active term set to a term from another offering → refused.
- The only remaining Admin tries to remove their own Admin role → refused.
- A student with a closed enrollment for this year and no open one → sees the
  existing "no active enrollment" message (001 behaviour).

## Requirements *(mandatory)*

### Functional Requirements

**Admin access**

- **FR-001**: System MUST support an Admin role distinct from Student, and
  MUST determine a user's role on the server from their verified identity,
  never from a value the client supplies.
- **FR-002**: System MUST refuse every administrative function to non-Admins.
- **FR-003**: System MUST provide a one-time bootstrap that creates the first
  Admin only when no Admin exists, and refuses otherwise.
- **FR-004**: System MUST allow an Admin to grant or revoke the Admin role for
  another user, and MUST prevent removal of the last remaining Admin.
  V2 has one Admin role with all V2 admin permissions and no sub-roles.
- **FR-005**: System MUST NOT give Admins access to student conversation
  transcripts (001 FR-025 remains in force).

**Academic structure**

- **FR-006**: System MUST let Admins manage countries, curricula (each in one
  country) and curriculum versions (each of one curriculum).
- **FR-007**: System MUST let Admins manage academic years and grades, and
  define academic offerings as a unique combination of academic year, grade
  and curriculum version.
- **FR-008**: System MUST let Admins define terms for each offering, with
  ordered, non-overlapping date ranges inside the offering's academic year.
- **FR-009**: System MUST keep subjects as global entities and link them to
  offering terms through offering subjects, without duplicating the subject.
- **FR-010**: System MUST let Admins create units within an offering subject
  and lessons within a unit, and set their order. Order is scoped to the
  curriculum version.
- **FR-011**: System MUST let Admins record lesson prerequisites classified
  as required, recommended or related, only between lessons of the same
  curriculum version, and MUST refuse any prerequisite that would create a
  cycle.
- **FR-012**: System MUST give each curriculum version a lifecycle of
  draft → active → archived, changed only by Admin action. Structure
  (units, lessons, order, prerequisites) MUST be editable only in draft. Any
  structural change to an active or archived version MUST be refused and
  requires a new draft version. Earlier versions and everything linked to them
  MUST stay unchanged and viewable. New enrollments MUST only target
  offerings of active versions. Archiving an active version MUST be refused
  while any open (active or suspended) enrollment uses one of its offerings.
- **FR-032**: System MUST let an Admin create a new draft curriculum version
  as a deep copy of an existing version's structure (units, lessons, order,
  prerequisites), with each copied lesson recording its origin lesson,
  without modifying the source version. Copying lesson content versions is
  out of scope (V4).
- **FR-013**: System MUST NOT hard-delete academic structure records that
  have dependants. It MUST support archiving so archived items are hidden from
  new enrollments but kept for history.
- **FR-014**: This feature MUST NOT create or edit lesson content or lesson
  versions. Lessons created here have structure only, and content arrives
  through later features (V3/V4).

**Enrollment and terms**

- **FR-015**: System MUST let Admins enroll a student in an offering for an
  academic year with an active term from that offering.
- **FR-016**: System MUST guarantee at most one open (active or suspended)
  enrollment per student per academic year, including under concurrent
  requests. A suspended enrollment holds the slot.
- **FR-017**: System MUST let Admins suspend, reactivate and close
  enrollments. Reactivation MUST be refused if another open enrollment exists
  for the same student and year.
- **FR-018**: System MUST let Admins change an enrollment's active term only
  to a term of the same offering, and MUST record every status and term change
  in enrollment history with actor, time, previous value, new value and reason.
- **FR-019**: System MUST apply each enrollment operation and its history
  record as a single indivisible change.
- **FR-020**: System MUST resolve the student's learning context (001 FR-001)
  from the open enrollment's offering and active term.

**Curriculum transfer**

- **FR-021**: System MUST record transfer requests from a student's open
  enrollment to another curriculum version that has an offering for the same
  academic year and grade, and MUST refuse any other target.
- **FR-022**: System MUST refuse approval by the same person who submitted the
  request (four-eyes).
- **FR-023**: On approval, System MUST in one indivisible step: close the
  source enrollment as transferred, create the target enrollment as active
  with an Admin-chosen term of the target offering, write enrollment history
  for both, and mark the request approved with approver and time.
- **FR-024**: System MUST let an Admin reject a pending request with a reason,
  leaving enrollments unchanged, and MUST apply each request decision at most
  once.
- **FR-025**: System MUST keep conversations created before a transfer bound
  to their original lesson version and academic context snapshot (001 FR-006/FR-007).

**Migration and continuity**

- **FR-026**: System MUST carry all existing demo-model data into the approved
  model with no loss, and MUST keep the 001 student journey (context, lesson
  list, lesson view, conversations, resume) behaving the same as before.
- **FR-027**: The model change MUST be reversible in non-production
  environments.

**Audit and presentation**

- **FR-028**: System MUST record an audit entry for every Admin write action
  (who, what, when, before/after summary) and MUST NOT put tokens, secrets or
  transcript content in that audit entry.
- **FR-029**: The admin interface MUST be in Arabic with correct right-to-left
  layout and MUST show clear Arabic error messages for every refused action.
- **FR-030**: Students MUST NOT see prerequisite relationships in V2. The data
  is administrative until a later approved feature exposes it.
- **FR-031**: System MUST let an Admin mark exactly one academic year as
  current at any time. Changing the current year MUST be an audited Admin
  action. The system MUST NOT roll over years or terms automatically by date.

### Key Entities *(include if feature involves data)*

- **Country**: where a curriculum applies. Has an Arabic name and a code.
- **Curriculum**: a named curriculum in one country.
- **Curriculum Version**: one version of a curriculum's structure, with
  status draft, active or archived. Its structure is locked once active, and
  historical versions are kept.
- **Academic Year**: a school year with start and end dates.
- **Grade**: a school grade within a stage (e.g. preparatory).
- **Academic Offering**: unique academic year + grade + curriculum version.
  The unit students are enrolled in.
- **Offering Term**: an ordered term with dates, belonging to one offering.
- **Subject**: a global subject definition, reusable across offerings.
- **Offering Subject**: a subject taught in a specific offering term.
- **Unit**: an ordered group of lessons within an offering subject.
- **Lesson**: an ordered lesson within a unit. Its content versions come from
  the existing lesson-version model.
- **Lesson Prerequisite**: a directed relation between two lessons of one
  curriculum version, typed required, recommended or related. No cycles.
- **Admin role assignment**: which users hold the Admin role, and since when.
- **Student Enrollment**: student + academic year + offering + active term +
  status (active, suspended, closed, transferred). At most one open per
  student per year.
- **Enrollment History**: append-only record of every status or term change,
  with actor and reason.
- **Curriculum Transfer Request**: source enrollment, target curriculum
  version, submitter, status (pending, approved, rejected), decider, reason,
  times.
- **Admin Audit Entry**: append-only record of administrative write actions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An Admin can set up a complete new offering (curriculum version,
  offering, two terms, one subject, one unit, three lessons) in under 15
  minutes without technical help.
- **SC-002**: In testing, 100% of attempts by non-Admins to reach admin
  functions are refused, and 0 student transcripts are readable by Admins.
- **SC-003**: Under 50 simultaneous conflicting enrollment attempts for the
  same student and year, exactly one succeeds every time.
- **SC-004**: 100% of attempted cyclic prerequisites are refused, including
  indirect cycles of length 3 or more.
- **SC-005**: 100% of enrollment and transfer changes have a matching history
  entry naming who made the change and why. No change exists without one.
- **SC-006**: 0 transfers are approved by their own submitter, and a
  simulated failure partway through approval leaves 0 half-applied transfers.
- **SC-007**: After the data-model change, the 001 student journey test suite
  passes unchanged, and 100% of pre-existing enrollments, lessons, lesson
  versions and conversations are accounted for.
- **SC-008**: Every admin screen passes an Arabic/RTL review with no
  left-to-right layout defects on desktop and mobile widths.
- **SC-009**: Admin list and detail screens show their data within 2 seconds
  for a structure of at least 5 curricula, 50 offerings and 2,000 lessons.

## Assumptions

- V1 is complete (V1.1–V1.4 closed, see `docs/ROADMAP.md`). Real Supabase authentication and
  PostgreSQL are available, so Admin identity is a verified account.
- Admins are trusted staff of the platform operator. A single Admin role is
  the default unless FR-004's clarification says otherwise.
- Archiving replaces deletion for anything with dependants. Records without
  dependants (e.g. a mistaken empty unit) may be deleted.
- Enrollment statuses are active, suspended, closed and transferred. Open means
  active or suspended.
- Student accounts are still created by self sign-up (001). This feature only
  links existing students to offerings. Bulk import is out of scope.
- The existing lesson and lesson-version records from 001 become lessons
  inside a unit. One default unit per subject is created during migration
  for the demo lesson.
- Notifications (email/SMS) about enrollment or transfer decisions are out of
  scope.
- Document processing, lesson content authoring and publishing, teacher and
  parent roles, analytics dashboards, and any brief §20 item are out of scope.
- Performance targets assume the same single backend and database deployment
  as 001.
