# EDU_SAAS — Product Roadmap (Versioned)

**Status**: Draft for Project Owner review · **Created**: 2026-12-07
**Source**: EDU_SAAS Project Master Brief (Omar ↔ ChatGPT), constitution v1.0.0,
`specs/001-student-text-learning/*`, `docs/DECISIONS.md`.

This roadmap splits the long-term product into versions. It is **not**
permission to implement any version. Each version starts only after the
previous version's exit gate passes **and** Omar approves its specification
(Constitution VIII).

Per version the Spec Kit flow is:
`speckit-specify → speckit-clarify → speckit-plan → speckit-tasks →
speckit-analyze → Omar/ChatGPT approval → OpenCode implements → Claude reviews`.

---

## 0. Actual current state (supersedes brief §17–18)

The brief says no implementation has started. That is out of date:

| Item | Actual state (2026-12-07) |
|---|---|
| Demo of `001-student-text-learning` | Built and running: lesson access, tutor conversation, persistence, rolling summary, sessions, learning-profile write |
| Database | Local SQLite only (`backend/demo.db`); Postgres config written, never executed |
| Auth | `AUTH_MODE=dev` login (D-2); Supabase HS256/JWKS paths implemented, never verified with a real token |
| AI | `AI_PROVIDER=mock` extractive provider (D-3); generic OpenAI-compatible client present, inactive |
| Content | One seeded lesson «حرب أكتوبر 1973», `approved_by="seed:demo"`, not curriculum-approved (D-4) |
| Phase 0 gate | **Bypassed** (D-1); T001–T005, T010 PENDING in `verification.md` |
| `tasks.md` | Reconciled 2026-12-07: 76 tasks; T069–T072 (V1.1) done with evidence, T001–T068 statuses in Phase 8 status map |
| Migrations | `0001_academic_identity`, `0002_curriculum_content`, `0003_conversations` |

### Known conflict — demo schema vs approved academic model (OPEN, needs Omar/ChatGPT)

The demo schema is a **simplification** of brief §4.2:

| Approved (brief §4.2–4.3) | Demo schema |
|---|---|
| `countries` → `curricula` → `curriculum_versions` | `curriculum_versions.country` / `curriculum_name` as strings |
| Offering = academic year + grade + curriculum version | no offering table |
| `offering_terms` | `terms` keyed by year + grade |
| Global `subjects` + `offering_subjects` | `subjects` bound to grade + curriculum version |
| `units` between subject and lesson | none (lesson → subject directly) |
| `student_enrollments.active_offering_term_id` + history | `enrollments.term_id`, no history |
| Partial unique index: one **open** (`active`/`suspended`) enrollment per student per year | Full `UNIQUE(student_id, academic_year_id)` (`uq_enrollment_student_year`), as approved in 001's `data-model.md`. It blocks the transfer flow (closed source + new target in the same year), so V2 must replace it. |

V2 resolves this through additive Alembic migrations with data backfill.
It is recorded here so it is never fixed silently.

---

## Version overview

| Version | Spec folder | One-line goal | Entry gate | Exit gate |
|---|---|---|---|---|
| V1.0 MVP demo | `001` | Prove the learning loop | — | ✅ demo runs |
| V1.1 Local hardening | `001` | Retries, AI shortlist, Postgres tests, dev-login guard | Omar approves roadmap | ✅ done 2026-12-07 |
| **V1.2 Supabase foundation** | `001` | Phase 0 on real Supabase + Supabase sign-in | Supabase project from Omar | T010 go |
| V1.3 AI provider selection | `001` | Benchmark Groq/Gemini → Omar picks | V1.2 exit + API keys | T048 decision |
| V1.4 Production close-out | `001` | Real model, evaluation, E2E, runbook, content approval | V1.3 exit | SC-001…SC-010 evidence; D-1…D-4 closed (= V1 complete) |
| **V2 Academic administration** | `002` | Admin manages academic structure, enrollment, terms, transfers | V1 complete (V1.4 exit) | Spec FRs verified with evidence |
| V3 Document processing | `003` | Upload → extract → review → approve source documents | V2 exit + tool evaluation | Approved-document workflow verified |
| V4 Lesson content management | `004` | Assemble, version, approve, publish lessons from approved docs | V3 exit | Seed path retired; multi-lesson publishing |
| V5 Retrieval & AI infrastructure | `005` | Scale grounding + provider resilience | Measured need | Retrieval quality + failover evidence |
| V6 Personas & dialogue engine | `006` | Teaching personas, two-character dialogue | V5 (or V4) exit + safety review | Fictional-labelling evaluation passes |
| V7 Learning profile & progress | `007` | Evidence-based profile + progress tracking | Privacy rules approved | Profile policy tests + dashboard |
| V8 Adaptive learning & practice | `008` | Adaptive explanations and practice activities | V7 exit | Pedagogical evaluation |
| V9 Teacher & parent roles | `009` | Oversight roles with explicit privacy rules | Separate privacy approval | Access-control evidence |
| V10 Voice & animation | `010` | Speech in/out, character animation | Provider + cost approval | Latency/cost/quality evidence |

Ordering after V2 is a recommendation; Omar may reorder V5–V10.

---

## V1.x — Finishing Version 1 (four small versions)

Version 1 is finished through four sequential versions. All of them live in
`specs/001-student-text-learning/` (tasks T001–T076; T069+ added by
`speckit-converge`). No new spec. Each version has its own OpenCode prompt in
`docs/handoff/V1-opencode.md`, and each ends with Claude's review plus Omar's go.

**Out of scope for all of V1.x**: any brief §20 item; admin UI; retrieval; personas.

### V1.1 — Local hardening ✅ done 2026-12-07

- T069 bounded AI retries (429 / 5xx / timeouts only; never other 4xx).
- T070 AI shortlist corrected to Groq ×2 + Gemini ×2 (brief §9).
- T071 test suite + Alembic round-trip on PostgreSQL (`docker-compose.test.yml`).
- T072 dev-login route guard proven by tests (D-2).
- README / doc fixes from the cloud review.
- **Evidence**: `specs/001-student-text-learning/verification.md` § "V1.1 — Local hardening evidence".

### V1.2 — Supabase foundation (Phase 0)

- **Needs from Omar first**: a Supabase dev project, credentials in the untracked
  `.env`, Data API exposure of `public` disabled, one test user.
- T001 connection mode, T002 psycopg3 on Supabase, T003 role audit
  (`app_backend`, `app_migrator`), T004 RLS audit, T005 real-token JWT check,
  T008 evidence, T021 Supabase sign-in on the frontend.
- **Exit gate**: T010 go/no-go recorded by Omar/ChatGPT (closes D-1).

### V1.3 — AI provider selection

- **Needs from Omar first**: Groq and Gemini API keys; the 4 model names.
- T045 benchmark harness, T046 run all candidates, T047 report with a recommendation.
- **Exit gate**: T048, Omar selects the provider/model in writing (closes R-4 / D-3).

### V1.4 — Production close-out

- **Needs from Omar first**: R-4 decision, D-4 content approval, deployment target choice (T074).
- T049 wire the approved provider, T055 grounding evaluation, T057 UI resume
  check, T065–T068 performance / E2E / runbook, T073 content approval
  recorded, T075 contract amendments, T076 tick tasks with evidence + converge.
- **Exit gate (= V1 complete)**: SC-001…SC-010 evidence in `verification.md`;
  D-1…D-4 closed in `docs/DECISIONS.md`; Omar signs off.

**Open questions**: deployment target; whether D-5/D-6 contract amendments
are accepted; who signs off curriculum content (D-4).

---

## V2 — Academic administration

**Goal**: Introduce the Admin role and the full approved academic model so
the platform is no longer hardcoded to one curriculum/lesson structure.

**Brief refs**: §3.2, §4.2, §4.3, §10 "Academic Administration", §11.3 (`app_bootstrap`), §14.

**In scope**
- Admin role and authorization dependency; first-admin bootstrap workflow.
- Countries, curricula, curriculum versions (new version on structural
  change; historical versions kept).
- Academic offerings (year + grade + curriculum version), offering terms,
  global subjects, offering subjects, units, lessons (structure only).
- Version-scoped academic sequence; pedagogical prerequisites
  (required / recommended / related) with cycle prevention.
- Enrollment administration: one open (`active`/`suspended`) enrollment per
  student per academic year (partial unique index); reactivation rules.
- Active offering term + term progression with audited history (transactional).
- Curriculum-version transfer: student request → admin review → four-eyes
  approval → atomic close/create + history.
- Migration of demo schema to the approved model with data backfill; student
  experience (context, lessons, conversations) unchanged.
- Arabic RTL admin UI for the above.

**Out of scope**: document upload, lesson content authoring/publishing (V3/V4),
transcript access for admins (forbidden by FR-025), teacher/parent roles.

**Exit gate**: all 002 FRs verified with executed tests on Postgres; migration
proven on a copy of V1 data; student journey regression passes.

**Open questions**: academic-year boundary rules (brief §19); admin
sub-roles/permissions; whether students see prerequisites in V2; transfer
request UI for students in V2 or admin-entered only.

---

## V3 — Document processing

**Goal**: Admins turn source documents into reviewed, approved educational text.

**Brief refs**: §5.1, §5.3.

**In scope**: upload to Supabase Storage; extraction-tool evaluation
(Docling vs Unstructured vs LangChain tooling on the same representative
Arabic documents) → Omar selects; OCR/extraction; editable review; DOCX
export and re-upload; approve/reject; approved document versions immutable.

**Out of scope**: linking to lessons and publishing (V4).

**Entry gate**: tool-evaluation report approved. **Open**: OCR provider
settings and data-handling terms; file size/type limits.

---

## V4 — Lesson content management

**Goal**: Build lessons from approved documents through a governed lifecycle.

**Brief refs**: §5.1 "Lesson Content Management", §5.2.

**In scope**: link approved documents to lessons; assemble lesson content;
lesson versions draft → review → approved → published (immutable; any change
= new version); conversations stay pinned to their version; retire the seed
path; add more lessons and subjects.

**Exit gate**: curriculum-owner sign-off of published content workflow.
**Open**: reviewer vs publisher separation (four-eyes?); multimedia in content.

---

## V5 — Retrieval & AI infrastructure

**Goal**: Keep grounding accurate and costs controlled as content grows;
make the AI layer resilient.

**Brief refs**: §6.2, §9, §15.

**In scope (only with measured need)**: content chunks + embeddings in
pgvector (no separate vector DB); retrieval into the prompt builder;
ModelRegistry, ModelRouter, failover, circuit breaker, AI request logger;
separate provider settings for text / embeddings / OCR.

**Entry gate**: evidence that full-lesson context is insufficient (size,
cost, or quality). **Open**: embedding model selection (benchmark + approval).

---

## V6 — Personas & dialogue engine

**Goal**: Multiple teaching personas and two-character lesson dialogues on
top of the same grounded dialogue engine.

**Brief refs**: §6.3, §6.4.

**In scope**: persona configuration (data, not code); persona slot in the
prompt builder; two-character dialogue; fictional-dialogue labelling;
personas cannot bypass grounding/safety.

**Entry gate**: safety review. **Open**: who authors personas; per-lesson or global.

---

## V7 — Learning profile & progress

**Goal**: An evidence-based learning profile and visible progress.

**Brief refs**: §8, §2 (progress), §10 "Advanced Learning Experience".

**In scope**: profile fields and controlled update policy; progress
indicators; student progress view.

**Entry gate**: privacy rules for minors' learning data approved.
**Open**: retention period; student visibility of their own profile.

---

## V8 — Adaptive learning & practice

**Goal**: Adaptive explanations and practice workflows driven by the profile.

**In scope**: practice activities; adaptive explanation level. **Out**:
"advanced adaptive-learning algorithms" until separately approved (brief §20).

---

## V9 — Teacher & parent roles

**Goal**: Oversight experiences for teachers and parents.

**Brief refs**: §3.3, §7.3.

**Entry gate**: separately approved privacy rules (transcript access is
forbidden until then — FR-025).

---

## V10 — Voice & animation

**Goal**: Speech input, voice responses, character animation.

**Brief refs**: §10 "Future Interaction Modes".

**Entry gate**: speech provider benchmark + cost approval; separate speech
settings (brief §9).

---

## Cross-cutting rules (all versions)

- Brief §20 items stay out until a version's approved spec includes them.
- Brief §19 open decisions are never assumed; each is resolved at the
  version that first needs it (deployment target → V1.4; academic-year
  boundaries → V2).
- Recommendations in research docs are not decisions until approved.
- Every version: Alembic-only schema changes, backend authorization,
  executed tests with reported results, no git operations without Omar.
