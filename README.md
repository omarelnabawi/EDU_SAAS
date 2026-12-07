# EDU_SAAS — مُعلّم

## 🇪🇬 ابدأ من هنا (بالعربي)

**المشروع إيه؟** منصة تعليمية عربية لطلاب المرحلة الإعدادية في مصر. الطالب بيفتح درس معتمد
(النسخة الحالية فيها درس واحد: «حرب أكتوبر 1973») ويتحاور مع «مُعلّم» ذكي **مقيّد بنص الدرس فقط** —
لو سألته عن حاجة برّه الدرس بيرفض بلطف ويرجّعك للدرس.

**أشغّله إزاي؟** (من داخل WSL Ubuntu وببيئة miniconda `EDU_env` بـ Python 3.12 — التفاصيل في [`how_to_make_it_work.md`](how_to_make_it_work.md) §0 و§2)

```bash
# Terminal 1 — الـ API (من جذر المشروع)
cd backend
conda activate EDU_env && uv sync --frozen --inexact && uv run alembic upgrade head && uv run python -m scripts.seed
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — الواجهة (من جذر المشروع)
conda activate EDU_env && cd frontend
npm install && npm run dev
```

افتح <http://localhost:3000> وادخل بـ `student@example.com` (من غير باسورد).

**الملفات اللي تقراها:**

| الملف | فيه إيه |
|-------|---------|
| [`how_to_make_it_work.md`](how_to_make_it_work.md) | دليل التشغيل الكامل بالعربي: كل أمر بيعمل إيه، **وإيه اللي تعمله مع كل تحديث**، وحل المشاكل |
| [`system_workflow.md`](system_workflow.md) | شرح المشروع للفريق: كل ملف في الواجهة والـ API والداتابيز بيعمل إيه ولماذا اخترنا الحل ده |
| [`claude_overview_system.md`](claude_overview_system.md) | نتيجة المراجعة: المشاكل اللي اتلاقت واتحلّت، والاختبارات، وإيه اللي لسه مفتوح |
| [`EDU_system_Architecture.md`](EDU_system_Architecture.md) | دليل مراجعة الكود المعمّق (إنجليزي) |

**اختبارات سريعة:** `cd backend && uv run pytest` (81 اختبار) — `cd frontend && npx vitest run` (6 اختبارات).

---

Arabic-first educational SaaS for preparatory-stage students in Egypt.
This repository contains the first MVP feature: **student text-based learning**
— one approved, published historical-event lesson, read inside the student's
academic context, with a **lesson-grounded Arabic tutor** that refuses and
redirects questions outside the lesson.

> **Current state: demo-ready MVP, with governance gates open.**
> The demo runs with zero external credentials (SQLite + offline tutor).
> Supabase and the real AI provider are wired but **not yet verified** against
> live services. Read [`docs/DECISIONS.md`](docs/DECISIONS.md) before presenting
> it as production-ready.

---

## What you need to present it

| Need | Status |
|------|--------|
| Python 3.12 + `uv` | required (installed) |
| Node 22+ | required (project-local Node 26 in `.tools/node`) |
| Supabase project | **not required for the demo**; required for production auth |
| AI provider key | **not required for the demo** (`AI_PROVIDER=mock`) |
| Docker Desktop | optional (compose files ready, not executed here) |

Everything the backend needs is read from `.env`; copy the template:

```bash
cp .env.example .env
```

---

## Run the demo in two terminals

Terminal 1 — backend:

```bash
cd backend
uv sync --frozen --inexact
uv run alembic upgrade head
uv run python -m scripts.seed
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 — frontend:

```bash
export PATH="$PWD/.tools/node/bin:$PATH"   # project-local Node
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000> and sign in with the demo account:

```
student@example.com
```

(Development mode signs in by email only. No password, no Supabase account.)

> **Both terminals must stay running.** If login shows «Failed to fetch», the API
> is not reachable: check that terminal 1 is alive and that
> `curl http://localhost:8000/health` returns `{"status":"ok"}`. If you open the
> UI through the WSL IP from Windows, dev mode already allows that origin.

API docs: <http://localhost:8000/docs>

### Docker alternative

```bash
cp .env.example .env
docker compose up --build
```

Frontend on <http://localhost:3000>, API on <http://localhost:8000>.

Full operational details, Supabase switch-over, rollback, and troubleshooting:
[`how_to_make_it_work.md`](how_to_make_it_work.md).

---

## The 3-minute demo script

1. **Sign in** with `student@example.com` → the app resolves one academic
   context (2026/2027 · الصف الثالث الإعدادي · الدراسات الاجتماعية).
2. **Open the lesson** «حرب أكتوبر 1973» → the approved, published content shows
   in Arabic RTL. The version number is visible and immutable.
3. **Ask something in the lesson** — «متى عبرت القوات المصرية قناة السويس؟» →
   the answer is labelled **«معلومات من الدرس»** and quotes the lesson.
4. **Ask something outside the lesson** — «ما هي عاصمة أستراليا؟» → the tutor
   declines, explains why, and redirects to the lesson. Label:
   **«خارج نطاق الدرس»**.
5. **Leave and come back** — the conversation is listed under the lesson and
   resumes with the rolling summary + last messages.
6. **Wait out the session** (or show the test) — an expired session is reported,
   the learning profile is written once, and the conversation stays resumable.

Talking points and likely questions are prepared in
[`EDU_system_Architecture.md`](EDU_system_Architecture.md) §17.

---

## What is implemented

- **Identity & context** — token-derived identity, one eligible enrollment per
  academic year, explicit refusal when none exists.
- **Lesson read path** — published-only, versioned, immutable content; direct
  links to foreign or unpublished lessons are refused with no content leakage.
- **Conversations** — owned by one student, pinned to the lesson version they
  started on, append-only messages, resumable.
- **Grounded tutor** — server-built prompt, lesson content in a fixed position,
  decline-and-redirect, visible sourcing labels, bounded memory.
- **Memory & lifecycle** — rolling summary every 5 exchanges, 15-minute session
  timeout, learning profile written exactly once per session.
- **Hardening** — rate limiting, message size limits, no message bodies in logs,
  ownership checks on every conversation route, fail-fast production config.

### Deliberately not implemented (MVP boundary)

Voice, file upload, multi-agent flows, teacher/parent/admin surfaces, RLS-based
authorization, and any second lesson are out of scope for this feature.

---

## Verify it yourself

```bash
# backend — from backend/
uv run pytest                      # 81 tests (SQLite); add TEST_POSTGRES_URL for PostgreSQL, see docker-compose.test.yml
uv run ruff check app tests scripts
uv run mypy app
uv run alembic check               # schema drift check
uv run python -m scripts.smoke_api --base-url http://127.0.0.1:8000

# frontend — from frontend/
npx tsc --noEmit
npx vitest run                     # 6 tests
npx next build
```

Recorded evidence:

- [`docs/api_snapshot.json`](docs/api_snapshot.json) — exact API responses from a
  full live journey
- [`docs/performance.json`](docs/performance.json) — measured local latencies
- [`docs/IMPLEMENTATION_CHECKLIST.md`](docs/IMPLEMENTATION_CHECKLIST.md) — all 68
  tasks with honest status
- [`specs/001-student-text-learning/verification.md`](specs/001-student-text-learning/verification.md)
  — Phase 0 evidence and open items

---

## Repository layout

```
backend/                  FastAPI (Python 3.12, async SQLAlchemy, Alembic)
  app/core/               settings, DB, auth, errors, deps, rate limiting
  app/modules/            identity · curriculum · conversations · tutor
  alembic/versions/       0001 identity · 0002 curriculum · 0003 conversations
  scripts/                seed · API smoke test · performance sample
  tests/                  unit · integration · contract
frontend/                 Next.js 15 + React 19 + TypeScript, Arabic RTL
  src/app/                routes: login, lessons, lesson, conversation
  src/lib/                API client, auth, types, labels
docs/                     decisions · checklist · rubric · snapshots · performance
specs/001-.../            approved Spec Kit artifacts (spec, plan, tasks, contracts)
how_to_make_it_work.md    operations runbook
EDU_system_Architecture.md  guided code review + study guide
```

---

## Decisions that need Omar's approval

| # | Decision | Why it matters |
|---|----------|----------------|
| D-1 | Phase 2 started before the Phase 0 Supabase gate closed | Governance bypass, disclosed |
| D-2 | Development-only login endpoint exists | Demo needs it; disabled in production |
| D-3 | AI provider remains unselected; offline `mock` is the default | R-4 gate stays intact |
| D-4 | Seed lesson content is demo content, not curriculum-approved | Replace before real use |
| D-5 | Context selection is stateless | Avoided changing the approved data model |

Details and the complete list: [`docs/DECISIONS.md`](docs/DECISIONS.md).

---

## License

See [`LICENSE`](LICENSE).
