# Quickstart & Validation Guide: Academic Administration (002)

This is a run and validation guide, not an implementation guide. Commands assume the
001 runbook (`how_to_make_it_work.md`, `specs/001-student-text-learning/quickstart.md`)
already works.

## 0. Prerequisites

- V1 complete (V1.4 exit): real Supabase auth, PostgreSQL reachable, and the 001 T071
  Postgres test job available.
- `.env` (never committed) adds: `BOOTSTRAP_DATABASE_URL` (app_bootstrap role).
- Work in the branch/worktree Omar assigns for V2. No git operations without Omar.

## 1. Migrate and verify reversibility (FR-026, FR-027, SC-007)

```bash
cd backend
uv run alembic upgrade 0003            # V1 final state
uv run python -m scripts.seed          # demo data
uv run python -m scripts.snapshot_counts > /tmp/before.json   # created in tasks
uv run alembic upgrade head            # 0004 → 0006
uv run python -m scripts.snapshot_counts > /tmp/after.json
uv run alembic downgrade 0003 && uv run alembic upgrade head   # non-production only
```

Expected: counts of enrollments, lessons, lesson versions, conversations and
messages are equal before and after. Every enrollment has `offering_id` and
`active_offering_term_id`. One `migrated` history row exists per enrollment.

## 2. Bootstrap the first admin (US1)

```bash
uv run python -m scripts.bootstrap_admin --user-id <supabase-user-uuid> --email <email>
uv run python -m scripts.bootstrap_admin --user-id <other-uuid> --email <email2>
```

Expected: first run exits 0 and creates one admin plus an audit entry. Second run exits
non-zero with "admin already exists" and changes nothing.

## 3. Automated suites

```bash
uv run pytest                          # SQLite: unit + integration + contract
uv run pytest -m postgres              # PostgreSQL: concurrency (SC-003, SC-006), partial indexes
uv run ruff check . && uv run mypy app
cd ../frontend && npm run typecheck && npm test
```

## 4. Manual end-to-end scenario (as admin A, then admin B)

1. Create a country `EG`, curriculum «المنهج المصري», draft version `2027-v1`.
2. Add an offering (current year, الصف الثاني الإعدادي), two terms, subject
   «الدراسات الاجتماعية» in term 1, one unit, three lessons. Reorder them. Add a
   prerequisite L2→L1, then L1→L3 and L3→L2 → expect `prerequisite_cycle` (SC-004).
3. Activate the version. Try to add a lesson → expect `version_not_draft`.
4. Copy the version to `2027-v2` → the draft contains the same tree as new records.
5. Enroll a student in the v1 offering, term 1. Try a second enrollment → `enrollment_conflict`.
   Suspend, then try a new enrollment → `enrollment_conflict`. Reactivate, then change
   the term to term 2 → history shows 4 entries.
6. Activate v2 and add the same year and grade offering. As admin A, submit a transfer to v2.
   Approve as A → `four_eyes_violation`. Approve as B → source `transferred`,
   target `active`.
7. Sign in as the student: context shows v2 and its term. The old conversation
   still opens on its original lesson version (FR-025).
8. As admin, confirm there is no route that returns the student's messages (SC-002).
9. Check every admin screen at 390 px and 1280 px widths for RTL defects (SC-008).

## 5. Evidence

Record commands, exit codes and outputs in
`specs/002-academic-administration/verification.md` (Constitution VII).
