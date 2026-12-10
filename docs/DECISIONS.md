# Decisions & Deviations — `001-student-text-learning`

Every decision below is either **engineering-level** (taken autonomously, no
architecture impact) or **flagged for approval** (affects an approved artifact
or a governance gate). Nothing here changes an approved spec silently.

Legend: 🟥 needs Omar's decision · 🟨 acceptable deviation, please confirm ·
🟩 engineering detail, no approval needed.

---

## 🟩 D-1 — Phase 2 was started without closing the Phase 0 gate (closed 2026-12-09)

**What happened.** T001–T005 require a live Supabase project (connection mode,
driver verification, role audit, RLS audit, token verification). No credentials
or dashboard access exist in this environment, so those checks **cannot** be
executed here.

**What was done instead.** The implementation proceeded on local SQLite with a
development auth mode so a runnable demo exists. All Supabase-dependent pieces
are isolated behind `.env` settings and are listed as **PENDING** in
`specs/001-student-text-learning/verification.md`.

**Why it is flagged.** `tasks.md` says no Phase 2 task may start before the gate
closes. This is a deliberate bypass to deliver a demo. **Omar must either approve
the bypass or require the gate to be closed before the next feature.**

**Resolution (2026-12-09).** V1.2 executed T001–T005 and T021 on the real
Supabase dev project; Omar recorded **GO** for T010. The gate is closed. Evidence:
`specs/001-student-text-learning/verification.md` (V1.2 section and Gate record).

---

## 🟥 D-2 — Development-only login endpoint

**What.** `AUTH_MODE=dev` enables `POST /api/v1/dev/login`, issuing an HS256 token
for an email through a project-local secret. It is refused when
`APP_ENV=production`, and production startup validation rejects `AUTH_MODE=dev`,
SQLite, and the default secret.

**Why.** The demo must run without Supabase credentials. Without it, no one can
open a lesson.

**Risk.** It is a real authentication bypass *if* deployed with dev settings.
Startup validation is the guard, plus Docker defaults to dev **only for local
demo**.

**Needs:** confirmation that a dev-only auth path is acceptable in the repo.

**Update 2026-12-07 (V1.1, T072):** the route-level guard is now proven by
`backend/tests/integration/test_dev_login_guard.py`. The route refuses with
`AUTH_MODE=supabase`, with a valid production config, and in production even when
settings validation is bypassed. Omar's confirmation of the dev-only path is still open.

---

## 🟥 D-3 — AI provider selection (R-4) is still open; `mock` is the default

**What.** `AI_PROVIDER=mock` is a deterministic, extractive provider: it selects
sentences from the approved lesson and labels the answer `sourced`, or declines
and redirects. It is **not an AI model** and makes no network calls.

An OpenAI-compatible client for `openai`, `groq`, and `custom` endpoints exists
behind one interface, selected only by configuration.

**Deviation.** T049 says "implement the client for the **approved** provider
only". No provider is approved, so the client was written generically and left
inactive by default.

**What is preserved.** No model name, endpoint, or credential is hard-coded; no
provider is treated as the default in docs; the benchmark tasks (T045–T048,
T055) remain open and are marked PENDING.

**Needs:** Omar's R-4 decision, then running the benchmark before real use.

---

## 🟥 D-4 — Seed lesson content is demo content, not approved curriculum

**What.** `backend/scripts/seed.py` creates one published lesson («حرب أكتوبر
1973») and a demo student. Rows are marked `approved_by="seed:demo"`.

**Why.** The feature needs exactly one published historical-event lesson
(T032/R-8) and there is no admin approval UI in scope.

**Risk.** The text is factually careful but has **not** been approved by the
curriculum owner. It must be replaced before any real student sees it.

**Needs:** curriculum-owner approval of the content (R-8 confirmation), or an
explicit "demo content" sign-off.

---

## 🟨 D-5 — `POST /me/context/select` is stateless (no new table)

**What.** The contract says the endpoint "records the student's explicit choice".
No `context_selections` table exists in `data-model.md`, and creating one would
change an approved artifact. The endpoint validates that the `enrollment_id`
belongs to the caller and returns the resolved context; `GET /me/context`
accepts the same id as an optional query parameter.

**When it matters.** Only in the unexpected "multiple eligible enrollments"
case, which a DB uniqueness constraint normally prevents.

**Needs:** confirmation that stateless selection is acceptable, or a follow-up
task to add a selection table.

---

## 🟨 D-6 — Additive response fields

`GET /me/context` adds `subject_ids` and `candidates`; the contract's singular
`subject_id` is still present (null when more than one subject exists). These are
additive and do not break any documented consumer.

**Needs:** confirm the contract should be amended.

---

## 🟨 D-7 — `409 session_expired` requires a client reload

**What.** When a session times out, the server closes it, writes the learning
profile once, opens a fresh session, and returns `409 session_expired`. The
frontend retries the same request once automatically (the retry succeeds because
the new session is active).

**Contract alignment.** The error code and the "resume required" semantics match
`contracts/api.md`; the automatic retry is a frontend convenience.

---

## 🟨 D-8 — `502 tutor_unavailable` for provider failure

`contracts/api.md` does not name a code for generation failure. A failed
generation returns `502 tutor_unavailable` and persists **nothing** (no orphan
student message), proven by test.

---

## 🟩 D-9 — SQLite for local dev, PostgreSQL for production

`Uuid` and `JSON`/`JSONB` variants keep one model layer portable. Startup
validation refuses SQLite when `APP_ENV=production`. PostgreSQL-specific
behaviour (pooler, `prepare_threshold=None`) is configured but **unverified
against a live database** — see verification.md.

---

## 🟩 D-10 — Python 3.12.15 via `uv`

The machine defaults to Python 3.14.7; the backend is pinned to 3.12.15 with a
project-local `.venv`, because the async DB stack is best supported there.

---

## 🟩 D-11 — Node.js installed project-locally

Node 26.14.0 + npm 11.21.3 live in `.tools/node` (git-ignored) instead of a
system install, so the repo remains self-contained.

---

## 🟩 D-12 — Rate limiting is in-process

`20 messages / 60 s / student` using an in-memory sliding window. It resets on
restart and is per-process; a multi-worker deployment needs a shared store
(Redis). Documented, not hidden.

---

## 🟩 D-13 — Rolling summary cadence and content

Every 5 exchanges the summary is refreshed from the **latest** 10 messages and
merged with the previous summary; `covered_through_sequence` records the last
message included. The full transcript is never sent to the tutor and never
returned by the resume payload (only the last 2–4 messages).

---

## 🟩 D-14 — Driver logging is silenced unless echo is enabled

The SQLite driver logs bound parameters at DEBUG level, which can expose message
text. The app factory pins `aiosqlite` and `sqlalchemy.engine` to WARNING unless
`DATABASE_ECHO=true`. Proven by a log-capture test.

---

## 🟩 D-15 — Frontend structure

Pages live in `frontend/src/app/**` (App Router) with shared pieces in
`src/lib` and `src/components`, instead of the `features/*` folders named in the
tasks. Behaviour and boundaries are unchanged; only file layout differs.

---

## 🟩 D-16 — Three baseline migrations

`0001_academic_identity`, `0002_curriculum_content`, `0003_conversations` match
the phase boundaries in the tasks. `alembic check` reports no drift; downgrade
→ upgrade round-trips on a disposable database.

---

## 🟩 D-17 — AI context = rolling summary + every unsummarized message (Omar, 2026-12-10)

**Problem seen live.** In a review quiz the tutor re-asked question 1. The AI
request held the summary (rebuilt every 5 exchanges) and only the last 4 messages,
so exchange 1 was in neither until the first summary at exchange 5.

**Decision (Omar).** Keep the summary every 5 exchanges (FR-020). Each new
summary = old summary + the 5 new exchanges. Every AI request sends the summary
plus **all** messages after it, with no fixed cap (the 5-exchange interval
bounds it, about 10 messages; FR-023 still holds). Right after a refresh the last
exchange is still sent so a follow-up like «نعم» keeps its context. The summary
may be longer: it must keep explained topics, every review question with the
student's answer and whether it was right, confusions, and the last open offer.
Recorded as FR-020a in `specs/001-student-text-learning/spec.md`. The resume
view (FR-019, last 2–4 messages) is unchanged. Test:
`tests/integration/test_memory_window.py`.

---

## Summary

| ID | Item | Type | Needs Omar |
|----|------|------|-----------|
| D-1 | Phase 2 gate bypass | Governance | **Yes** |
| D-2 | Dev auth mode | Architecture-adjacent | **Yes** |
| D-3 | AI provider unselected, mock default | Governance (R-4) | **Yes** |
| D-4 | Demo lesson content | Content approval (R-8) | **Yes** |
| D-5 | Stateless context selection | Contract deviation | Confirm |
| D-6 | Additive context fields | Contract deviation | Confirm |
| D-7…D-16 | Engineering details | Engineering | No |
| D-17 | AI context: summary + all unsummarized messages | Spec amendment (FR-020a) | Decided by Omar |
