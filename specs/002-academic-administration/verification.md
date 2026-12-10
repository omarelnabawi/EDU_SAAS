# Verification — 002 Academic Administration (V2)

Branch `tut_005` · night run 2026-12-10 (Claude Code, autonomous, with Omar's approvals
given beforehand). Environment: WSL2, Python 3.12.15 (`uv`), PostgreSQL 16 + pgvector
(`docker-compose.test.yml`), Docker Desktop 29.9.3, Playwright 1.49.1 (Docker image).

## Gate (Phase 1)

| Item | Record |
|---|---|
| T001 V1 complete | **Waived by Omar** for this night ("start V2 even though V1.4 is not formally done"). V1.4 items still open: T048 model choice, human review, content approval, deployment target |
| T002 🟥 approvals R-2, R-3, R-6, R-7, R-10 | **Accepted provisionally** by Omar on 2026-12-10, "until I test and see the result" |
| T060 RLS stance | Same as 001 T004: RLS off, FastAPI authorizes every request (noted in 0004) |

## Evidence

| Task / SC | Command | Exit | Result |
|---|---|---|---|
| T006–T014 migrations | `alembic upgrade head` → `downgrade 0003` → `upgrade head` on SQLite **and** PostgreSQL, `alembic check` | 0 | clean, no drift |
| T059 schema parity | `TEST_POSTGRES_URL=… pytest tests/postgres/test_schema_parity.py` | 0 | `compare_metadata` = [] + partial index predicate checked |
| T007 enum/CHECK sync | `pytest tests/unit/test_enum_check_sync.py` | 0 | 4 passed |
| T031 / SC-007 backfill | `pytest tests/integration/test_migration_backfill.py` (SQLite + PG) | 0 | same counts + conversation hashes, one `migrated` history row per enrollment, round trip, abort on two versions per year |
| SC-007 real data | Docker demo DB (Omar's data: 10 conversations, 74 messages) migrated 0003 → 0006 | — | counts equal, **10/10 conversation hashes equal** (backup kept outside the repo) |
| T020/T021 / SC-002 | `pytest tests/integration/test_admin_access.py` | 0 | students and forged `role: admin` tokens refused; no student row created; no learning data in any admin schema |
| T039 / SC-004 | `pytest tests/unit/test_prerequisite_cycles.py` | 0 | self, 2-, 3-, 5-cycles refused; diamond DAG accepted |
| T040 | `pytest tests/integration/test_admin_structure.py` | 0 | hierarchy, duplicates, term dates, reorder, draft-only, deep copy, archive guard |
| T045 / SC-005 | `pytest tests/integration/test_admin_enrollment.py` | 0 | one open enrollment, history count = operations, failure after history insert changes nothing |
| T046 / SC-003 | `pytest tests/postgres/test_concurrency.py` (PG) | 0 | **50 concurrent enrollments → exactly 1 success, 49 `enrollment_conflict`** |
| T050/T051 / SC-006 | transfers tests (SQLite + PG) | 0 | self-approval refused; concurrent approvals → one 200 + one `request_not_pending`; mid-approval failure leaves 0 half-applied transfers |
| Full suite | `uv run pytest` | 0 | **163 passed, 3 skipped** (SQLite; the 3 are PG-only) — after the convergence pass |
| Full suite on PG | `TEST_POSTGRES_URL=… uv run pytest` | 0 | **166 passed** |
| Lint / types | `ruff check .` / `mypy app` | 0 / 0 | clean / no issues (52 files) |
| Frontend | `npx tsc --noEmit` / `npx vitest run` | 0 / 0 | clean / 6 passed |
| E2E (Docker stack) | `./e2e/run.sh` | 0 / 1 | **8/8** at 02:55; final run 9/10: the one failure was the tutor reply (502) after the Groq free daily cap was hit (quota, not code). RTL check 2/2 |
| T053 / SC-009 | `python -m scripts.measure_admin_performance` (5 curricula, 50 offerings, 2,000 lessons) | 0 | tree p95 120 ms; lists/search p95 ≤ 7 ms; student endpoints p95 ≤ 30 ms (target ≤ 2 s). `docs/performance_admin.json` |
| T054 / SC-008 | phone + desktop screenshots of structure, draft editor, student page (E2E) | — | RTL correct on the screens reviewed; a full review of every page is still Omar's |
| T057 quickstart §1 | covered verbatim by `test_migration_backfill.py` on PG (0003 data → head → snapshot equal → round trip) | 0 | PASS |
| T057 quickstart §2 | disposable PG: `bootstrap_admin` twice | 0 / 2 | first creates 1 admin + 1 audit row; second refused, nothing changed |
| T057 quickstart §3 | suites above | 0 | PASS |
| T057 quickstart §4 manual scenario | needs Omar (two admin accounts; see the morning report) | — | **pending Omar** |
| T055 | runbook §4b revokes UPDATE/DELETE on `admin_audit_log`, `enrollment_history` for `app_backend`; audit `changes` drop token/secret/password/content/message keys | — | documented, not applied to Supabase |

## Deviations and open points (for Omar)

1. **T032 assertion change (needs your OK).** `test_unexpected_multiple_contexts_require_explicit_selection`
   is now `test_ambiguous_context_can_no_longer_be_created`. 0006 allows only one current
   academic year and one open enrollment per year, so the old scenario cannot exist any
   more. SC-007 says the 001 suite passes "unchanged": this one test changed.
2. **Prerequisite cycles** use a breadth-first search over the version's edges under the
   version row lock, not a recursive CTE (R-5). The behaviour and the error path are the same.
3. **Single-current-year index** uses `UNIQUE (is_current) WHERE is_current` instead of
   `((true))`. It is equivalent and portable to SQLite.
4. **Copy to another academic year** shifts the term dates by the difference between the
   two years' start dates.
5. **SC-001 (under 15 minutes) and SC-008 (full RTL review)** need a human test.
6. **INCIDENT — Supabase migrated to 0006 by accident.** The Docker backend inherited
   `MIGRATION_DATABASE_URL` from `.env`, so its startup `alembic upgrade head` migrated the
   real Supabase project 0003 → 0006 (data mapped correctly: 2 enrollments, 1 conversation).
   My `alembic downgrade 0003` against Supabase was **blocked by the tool's safety check**,
   so Supabase is still at **0006**. Fixed for the future in `docker-compose.yml` (commit
   f6d2e94). Your decision: keep Supabase at 0006 (it matches `tut_005`/`main` code) or
   run `cd backend && uv run alembic downgrade 0003` (tested round trip) to return to V1.2.
7. Two draft versions named `e2e-desktop-…` and `e2e-phone-…` were created in the Docker
   demo DB by the admin E2E test. They are harmless and can be archived later.
