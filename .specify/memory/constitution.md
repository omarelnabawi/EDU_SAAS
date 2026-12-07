<!-- Sync Impact Report (temporary scratch for review — remove before commit)
- Version change: placeholder scaffold (unversioned) -> 1.0.0
- Modified principles:
  - [PRINCIPLE_1_NAME] -> I. Product and User Focus
  - [PRINCIPLE_2_NAME] -> II. Curriculum Accuracy and Content Governance
  - [PRINCIPLE_3_NAME] -> III. AI Safety and Learning Integrity
  - [PRINCIPLE_4_NAME] -> IV. Architecture and Module Boundaries
  - [PRINCIPLE_5_NAME] -> V. Security and Privacy
- Added principles: VI. Data Integrity and Versioning; VII. Quality and
  Maintainability; VIII. Delivery and Change Governance
- Added sections: Additional Constraints (MVP Boundary); Roles and Authority
- Removed sections: none
- Follow-up TODOs: none (no placeholders deferred)
-->

# EDU_SAAS Constitution

## Core Principles

### I. Product and User Focus

Non-negotiable rules:

- The primary audience is Egyptian preparatory-stage students; every feature
  MUST be understandable and age-appropriate for them.
- Arabic is the primary language; the UI MUST support RTL correctly, including
  layout, typography, and input flows.
- No feature may be added outside the approved product scope without explicit
  Project Owner approval.

Rationale: scope and audience discipline is what turns this from a demo into a
maintainable, real SaaS product.

### II. Curriculum Accuracy and Content Governance

Non-negotiable rules:

- Learning content MUST be linked to an explicit country, curriculum,
  curriculum version, academic year, grade, term, subject, and lesson context,
  as applicable to that content.
- AI explanations MUST be grounded in approved educational content whenever
  relevant approved content is available.
- AI MUST NOT fabricate curriculum facts, historical quotations, sources, or
  learning materials.
- Admin approval is REQUIRED before educational documents and lesson versions
  become approved or published.
- Published lesson versions and approved source-document versions are
  immutable; any change MUST create a new version.

Rationale: students are assessed on this content, so provenance and version
integrity are academic requirements, not optional metadata.

### III. AI Safety and Learning Integrity

Non-negotiable rules:

- AI is a learning assistant, not an authority; it MUST NOT alter academic
  records.
- AI output MUST distinguish sourced facts from generated explanations and
  fictional dialogue.
- Fictional dialogue MUST NEVER be presented as an authentic historical
  quotation.
- AI MUST NOT arbitrarily change student grades, enrollment, academic
  progress, or learning-profile records.
- AI orchestration and prompt construction MUST live in the backend, kept
  separate from frontend presentation.

Rationale: trust in the product depends on students never mistaking generated
text for sourced fact or for an official record.

### IV. Architecture and Module Boundaries

Non-negotiable rules:

- The system is a Modular Monolith.
- Frontend: Next.js, React, TypeScript.
- Backend: Python and FastAPI.
- Database: Supabase PostgreSQL with pgvector.
- Data access and business operations MUST go through FastAPI.
- Supabase JS is limited to authentication flows.
- FastAPI owns business logic, authorization, and AI orchestration.
- Premature microservices and unnecessary abstractions MUST be avoided.

Rationale: clear module boundaries inside one deployable keep the codebase
maintainable by a small team while preserving a path to later separation.

### V. Security and Privacy

Non-negotiable rules:

- Service-role keys, database credentials, and secrets MUST NEVER be exposed
  to the frontend.
- Secrets belong in environment variables and MUST NEVER be committed.
- Authorization MUST be enforced on the backend for every protected
  operation.
- Student conversations and learning profiles MUST be treated as private data.
- Database roles and infrastructure MUST operate on least privilege.
- Database RLS MUST NOT be assumed to replace backend authorization.

Rationale: this product processes minors' data; a backend authorization gap
would be a reportable failure, not a bug backlog item.

### VI. Data Integrity and Versioning

Non-negotiable rules:

- Academic relationships MUST be modeled explicitly and enforced with
  database constraints where appropriate.
- Alembic is the sole owner of application-schema migrations.
- Historical academic context and lesson versions MUST be preserved.
- Important multi-step academic operations MUST be transactional.
- Destructive changes that erase historical records MUST be avoided.

Rationale: academic history is the product's source of truth; it must remain
queryable and trustworthy across years.

### VII. Quality and Maintainability

Non-negotiable rules:

- Python code MUST use type hints; inputs and boundaries MUST use Pydantic
  validation; TypeScript MUST have clear types.
- Modules MUST stay cohesive with explicit interfaces.
- Automated tests MUST cover meaningful business rules and critical workflows.
- Configuration MUST be validated at startup.
- Readable, maintainable code MUST be preferred over clever or premature
  abstractions.
- Tests MUST NOT be reported as passing unless they were actually executed
  and their results reported.

Rationale: unverified claims and implicit contracts are the main sources of
regression in long-lived products.

### VIII. Delivery and Change Governance

Non-negotiable rules:

- Approved specifications and plans define implementation scope.
- Approved architecture, requirements, and data models MUST NOT be changed
  silently.
- Conflicts and ambiguities MUST be raised before implementation begins.
- Work MUST stay within the explicitly assigned task.
- Staging, committing, pushing, resetting, stashing, or switching branches
  MUST NOT happen without Omar's explicit authorization.
- Changed files, executed commands, test results, and exit codes MUST be
  reported.

Rationale: multi-agent delivery only stays coherent when scope changes pass
through the defined review gates instead of being absorbed mid-task.

## Additional Constraints

**MVP Boundary**

- The initial MVP is text-first and starts with one historical-event lesson.
- Voice interaction, animation, multi-agent orchestration, and advanced
  agentic workflows are NOT MVP requirements unless separately approved.
- Any MVP-adjacent capability proposed later MUST be routed through the
  Project Owner as a scope change before it enters a plan or task list.

## Roles and Authority

- Omar is the Project Owner and holds final product approval.
- ChatGPT acts as PM and architecture/review gate.
- Claude Web authors planning and Spec Kit artifacts when requested.
- OpenCode implements explicitly authorized tasks.
- No agent may bypass the Project Owner's approval or the defined review
  gates; role boundaries confer responsibility, not autonomy.

## Governance

Amendment procedure: propose the change, document the affected principles and
rationale, obtain Project Owner approval, update this file, bump the version,
and record the change in the Sync Impact Report at the top of the file for
review before commit.

Versioning policy: MAJOR for backward-incompatible governance changes or
principle removal/redefinition; MINOR for new principles or materially
expanded guidance; PATCH for clarifications, wording, and non-semantic
refinements.

Compliance review expectations: every specification, plan, and task review
MUST check conformance with this constitution. Any conflict MUST stop
implementation and be escalated to the Project Owner. Runtime development
guidance MUST accompany this constitution in separate working files rather
than being embedded here.

**Version**: 1.0.0 | **Ratified**: 2026-12-06 | **Last Amended**: 2026-12-06
