# Version 1 — OpenCode Hand-off (V1.1 → V1.4)

**Prepared by**: Claude Code (planner/reviewer) · **Date**: 2026-12-07
**Scope source**: `docs/ROADMAP.md` §"V1.x" and `specs/001-student-text-learning/tasks.md`
(original T001–T068 plus Phase 8 Convergence T069–T076).
**Workspace for OpenCode**: the `tut_002` git worktree (branch `tut_002`), not the main checkout.

Version 1 is finished in **4 small versions**. Each version ends at a stop point:
Omar sends the report to Claude for review, and the next version starts only after
the review and Omar's go.

| Version | Tasks | Needs from Omar first | Ends with |
|---|---|---|---|
| **V1.1 Local hardening** | T069–T072 | — | ✅ done 2026-12-07 (implemented and verified by Claude; evidence in `verification.md`) |
| **V1.2 Supabase foundation** | T001–T005, T008, T021 | Supabase dev project + credentials in the worktree's `.env` | T010 gate review (Omar/ChatGPT) |
| **V1.3 AI provider selection** | T045, T046, T047 | Groq + Gemini API keys in `.env`; the 4 model names | T048: Omar selects provider/model |
| **V1.4 Production close-out** | T049, T055, T057, T065–T068, T073–T076 | R-4 decision; content approval (D-4); deployment decision (T074) | V1 complete (exit gate) |

**Approval line**: _Omar — sign and date each version before pasting it to OpenCode, e.g. "V1.2 approved 2026-12-__"._

---

## Rules for every version (paste with each prompt)

```text
You are OpenCode, the implementation worker for EDU_SAAS. Read AGENTS.md and
.specify/memory/constitution.md first; they override anything below.

Hard rules:
- Work ONLY on the task IDs listed in this version. Do not expand scope.
- Work only inside the tut_002 worktree. Do NOT stage, commit, push, reset, stash, revert,
  or switch branches; Omar/Claude commit after review. Stay on branch tut_002.
- Do NOT modify LICENSE (its line endings are intentionally preserved).
- Do NOT modify specs/*/spec.md or plan.md. Do not change approved decisions.
- Never put secrets in tracked files, logs, or your report. .env stays untracked.
- Schema changes only through Alembic.
- If a requirement is ambiguous or conflicts with an approved decision: STOP and report.
- Never claim a command ran or a test passed without its real output.
- Do not tick a checkbox in tasks.md unless the evidence is recorded in
  specs/001-student-text-learning/verification.md.

Report format (required, at the end):
1. Tasks attempted → status (done / blocked / partial) and why.
2. Changed files (full list, one per line).
3. Every command executed with its exit code.
4. Test results: counts passed/failed/skipped, per suite, with the summary lines copied verbatim.
5. Evidence entries added to verification.md.
6. Open questions / risks for Omar.
Then STOP.
```

---

## V1.1 — Local hardening ✅ done

Implemented and verified by Claude on 2026-12-07 (Omar asked Claude to do it
directly). See `specs/001-student-text-learning/verification.md`
§"V1.1 — Local hardening evidence": 81 tests pass on SQLite and PostgreSQL 16,
ruff/mypy/tsc/vitest are clean, and the Alembic round-trip passes. OpenCode has nothing to do here.

---

## V1.2 — Supabase foundation (next; after Omar creates the Supabase dev project)

**Omar first**: create the Supabase dev project and put `DATABASE_URL`,
`SUPABASE_URL`, `SUPABASE_JWT_SECRET`/JWKS and the anon key **only** in the
untracked `.env`. Disable Data API exposure of `public` (brief §11.3). Create a
test user.

```text
Version V1.2 (Supabase foundation). Tasks: T001, T002, T003, T004, T005, T008, T021 from
specs/001-student-text-learning/tasks.md (Phase 0 and Phase 2). Follow each task's
"Done when" literally. Credentials are in .env; never print them.
- T001: record connection mode/host shape/port/sslmode and the source (Supabase dashboard docs), no secrets.
- T002: real connect + SELECT 1 + repeated parameterized query via SQLAlchemy async + psycopg3; record output.
- T003: inspect roles/grants; prove the runtime role cannot run DDL (negative test output). Propose app_backend/app_migrator grant SQL as a file for Omar to run; do NOT run grant changes yourself unless Omar explicitly says so.
- T004: inspect RLS state; record it. Do not enable or disable RLS.
- T005: validate a real Supabase access token through backend/app/core/security.py; show tampered and expired tokens rejected.
- T021: frontend sign-in through Supabase JS (AUTH_MODE=supabase); data still only through FastAPI.
- T008: consolidate all evidence in verification.md (replace PENDING rows with real results).
Then STOP. Omar/ChatGPT run T010 (gate review).
```

---

## V1.3 — AI provider selection (after T010 go + API keys)

```text
Version V1.3 (AI provider selection). Tasks: T045, T046, T047. Use docs/AI_EVALUATION_RUBRIC.md
(updated in T070) and the candidate models Omar approved. API keys are in .env.
- T045: harness + prompt set (answerable, out-of-lesson, borderline, prompt-injection, age-tone) as a script under backend/scripts/; no product code changes.
- T046: run every candidate on the identical set; capture raw outputs, latency, token usage and cost estimate to a results file under docs/ (no secrets, no student data).
- T047: write docs/AI_BENCHMARK_REPORT.md with scores per rubric dimension, trade-offs, and a recommendation clearly labelled "recommendation, not a decision".
Do NOT change AI_PROVIDER defaults and do NOT wire any provider. STOP for T048 (Omar's decision).
```

---

## V1.4 — Production close-out (after T048 decision, D-4 approval, T074 decision)

```text
Version V1.4 (production close-out). Tasks: T049, T055, T057, T065, T066, T067, T068, T073, T074 (record Omar's decision only), T075, T076.
- T049: configure the approved provider/model via settings only (no hard-coded model names in code).
- T055: 100-sample grounding evaluation on the approved model; record SC-004/SC-010 numbers.
- T057, T065–T067: UI resume check, performance numbers, full E2E evidence for SC-001…SC-010, quickstart verbatim run.
- T068: deployment runbook for the target Omar chose in T074.
- T073: update seed approved_by only with the approval reference Omar gives you.
- T075: amend contracts/api.md only for the D-5…D-8 items Omar accepted.
- T076: tick T001–T076 only where evidence exists in verification.md, then run speckit-converge and report.
STOP. The V1 exit gate is Omar's decision.
```

---

## After V1.4 (V1 complete)

V2 (`specs/002-academic-administration/`) is fully planned: spec, clarifications,
plan, research, data model, contracts, quickstart and 60 tasks. It is **not**
handed off until V1.4's exit gate passes and Omar records the 5 🟥 approvals in
`specs/002-academic-administration/plan.md`.
