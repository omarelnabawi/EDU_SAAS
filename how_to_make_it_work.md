# دليل التشغيل — إزاي أشغّل المشروع وأحدّثه (Runbook)

الدليل ده مكتوب بالعربي علشان تفهم **إيه اللي بيحصل** مع كل أمر، مش بس تنسخه.
الأوامر والأسماء التقنية بتفضل بالإنجليزي زي ما هي علشان تنسخها وتشغّلها مباشرة.

> **ملخص في سطرين:** المشروع عبارة عن **Backend** (FastAPI على بورت 8000) و**Frontend**
> (Next.js على بورت 3000). في وضع الـ Demo مش محتاج Supabase ولا مفتاح AI —
> بيشتغل على SQLite ومعلّم "mock" بدون إنترنت.

---

## 0. أهم حاجتين: اشتغل من WSL، وفعّل بيئة `EDU_env` الأول

المشروع كله بيشتغل على **بيئة miniconda اسمها `EDU_env`** جوّه WSL Ubuntu. البيئة دي فيها:

| الحاجة | النسخة | ملاحظة |
|--------|--------|--------|
| Python | **3.12.15** | المشروع محتاج `>=3.12,<3.14` (من `pyproject.toml`). **3.12 هي الأنسب** (النسخة اللي اتجرّب عليها `uv.lock`)، ومتستخدمش 3.14 ولا 3.11 |
| مكتبات الـ backend | حسب `uv.lock` | FastAPI و SQLAlchemy و Alembic و pytest … (بتتسطّب بـ `uv sync`، القسم 2) |
| Node.js / npm | 22.x / 10.x | للـ frontend (بيتسطّب من conda-forge، القسم 2) |

> البيئة والـ Python الصحيح اتجهّزوا وجرّبتهم: `pytest` طلّع **65 نجحوا** و`tsc` + `vitest` (6) نجحوا من جوّه `EDU_env`.

فاتح PowerShell؟ ادخل WSL وفعّل البيئة:

```powershell
wsl -d Ubuntu
```

```bash
conda activate EDU_env
cd /mnt/h/.Projects/EDU_SAAS
```

**لازم تعمل `conda activate EDU_env` في كل terminal جديد** قبل أي أمر تاني (لو ما عملتهاش هتلاقي `uvicorn: command not found` أو `node: command not found`).
تأكد إنك في البيئة الصح:

```bash
which python && python --version      # .../envs/EDU_env/bin/python  و  Python 3.12.x
```

> `uv` مش جوّه البيئة — هو أداة عامة في `~/.local/bin/uv`. بنستخدمه فقط لتسطيب المكتبات من `uv.lock`، وهو مضبوط يسطّب جوّه `EDU_env` (مش في `backend/.venv`) — القسم 2.
>
> لو `conda: command not found` في الـ terminal: نفّذ `source ~/miniconda3/etc/profile.d/conda.sh` أو `conda init bash` ثم افتح terminal جديد.
>
> التشغيل على Windows مباشرة (من غير WSL) **مش متجرّب** — الطريق المضمون هو WSL.

---

## 1. جدول سريع: عايز أعمل إيه؟

| الهدف | الأمر | بيعمل إيه |
|-------|-------|-----------|
| إنشاء ملف الإعدادات | `cp .env.example .env` | بينسخ القالب لملف `.env` (الإعدادات السرّية، مش بيترفع على git) |
| تفعيل البيئة (**كل terminal**) | `conda activate EDU_env` | بيخلّي Python 3.12 و Node و المكتبات متاحين |
| تسطيب مكتبات الـ backend | `cd backend && uv sync --frozen --inexact` | بيقرا `uv.lock` ويسطّب نفس النسخ بالظبط **جوّه `EDU_env`** |
| بناء الجداول | `uv run alembic upgrade head` | بيطبّق الـ migrations ويعمل كل جداول قاعدة البيانات |
| بذر البيانات التجريبية | `uv run python -m scripts.seed` | بيضيف الطالب التجريبي + السنة الدراسية + درس «حرب أكتوبر 1973» |
| تشغيل الـ backend | `uv run uvicorn app.main:app --port 8000` | بيشغّل الـ API على 8000 |
| تسطيب مكتبات الـ frontend | `cd frontend && npm install` | بينزّل مكتبات Next.js في `node_modules` |
| تشغيل الـ frontend | `npm run dev` | بيشغّل الواجهة على 3000 |
| كل حاجة بـ Docker | `docker compose up --build` | بيبني ويشغّل الاتنين مع بعض |
| تشغيل كل الاختبارات | شوف القسم 6 | |

البورتات: الواجهة **3000** — الـ API **8000**.

---

## 2. المتطلبات (مرة واحدة بس)

داخل WSL. الخطوات دي **مرة واحدة بس**، وبعدها كل terminal جديد محتاج `conda activate EDU_env` فقط.

### 2.1 البيئة والـ Python

لو البيئة موجودة (هي موجودة عندك فعلاً وبـ Python 3.12.15) اتأكد بس:

```bash
conda activate EDU_env
python --version             # لازم 3.12.x   (المسموح: 3.12 أو 3.13 — الأفضل 3.12)
```

لو البيئة مش موجودة أو Python فيها نسخة غلط (مثلاً 3.11 أو 3.14) اعمل/صلّح بالنسخة الصح:

```bash
conda create -n EDU_env python=3.12 -y          # بيئة جديدة
# أو لتغيير نسخة بيئة موجودة:
conda install -n EDU_env python=3.12 -y
```

ليه 3.12 بالذات؟ `pyproject.toml` بيشترط `>=3.12,<3.14`، و`uv.lock` اتبنى على 3.12،
والمكتبات (FastAPI, SQLAlchemy 2, psycopg 3, pydantic 2 …) كلها مجرّبة عليها. أقل من 3.12 هيفشل، و3.14 برّه المسموح.

### 2.2 تسطيب مكتبات الـ backend جوّه `EDU_env`

```bash
conda activate EDU_env
conda env config vars set UV_PROJECT_ENVIRONMENT="$CONDA_PREFIX"   # مرة واحدة: يخلّي uv يستخدم EDU_env
conda deactivate && conda activate EDU_env                         # علشان المتغيّر يتفعّل

cd /mnt/h/.Projects/EDU_SAAS/backend
uv sync --frozen --inexact
```

- `UV_PROJECT_ENVIRONMENT` بيقول لـ `uv` يسطّب ويشغّل جوّه `EDU_env` بدل ما يعمل `backend/.venv` لوحده. (اتظبط فعلاً على البيئة عندك.)
- `--frozen` يلتزم بـ `uv.lock` بالظبط، و`--inexact` ما يمسحش حاجات تانية متسطّبة في البيئة (زي `pip`).
- بعد كده أي `uv run ...` بيشتغل جوّه `EDU_env` تلقائيًا طول ما البيئة مفعّلة. الـ `backend/.venv` القديم ما بقاش مستخدم (تقدر تمسحه لو عايز توفّر مساحة).
- `uv` نفسه أداة عامة: `uv --version` لازم يرجّع رقم (اتجرّب 0.13.x). لو مش موجود: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

### 2.3 Node.js للـ frontend جوّه `EDU_env`

```bash
conda activate EDU_env
conda install -y -c conda-forge nodejs=22     # مرة واحدة
node -v                                       # v22.x
npm -v
```

كده مش محتاج `export PATH=".tools/node/bin..."` تاني — فولدر `.tools/node` القديم (Node لينكس) بقى اختياري.

Docker اختياري: Docker Desktop ← Settings ← Resources ← WSL Integration ← فعّل Ubuntu.

> **ملاحظة سرعة:** المشروع على `/mnt/h` (درايف Windows) فاستيراد Python و `npm install` بيبقوا أبطأ
> (شفنا `next build` بياخد دقايق). لو السرعة بتضايقك انسخ المشروع جوّه WSL:
> `rsync -a --exclude node_modules --exclude .venv --exclude .next /mnt/h/.Projects/EDU_SAAS/ ~/EDU_SAAS/`

---

## 3. ملف الإعدادات `.env`

```bash
cp .env.example .env
```

القيم الافتراضية كافية للـ Demo:

```ini
APP_ENV=dev                 # وضع التطوير (يسمح بتسجيل دخول تجريبي)
AUTH_MODE=dev               # الدخول بالإيميل فقط
DATABASE_URL=sqlite+aiosqlite:///./demo.db    # قاعدة بيانات ملف محلي
AI_PROVIDER=mock            # معلّم تجريبي بدون إنترنت
```

شرح باقي المجموعات:

| المجموعة | المتغيرات | معناها |
|----------|-----------|--------|
| Supabase | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET` ... | مطلوبة للإنتاج فقط. تلاقيها في Supabase Dashboard ← Project Settings ← API |
| قاعدة البيانات | `DATABASE_URL` | SQLite للتجربة، PostgreSQL (Session pooler) للإنتاج بصيغة `postgresql+psycopg://...` |
| الجلسات | `SESSION_INACTIVITY_MINUTES=15`, `ROLLING_SUMMARY_INTERVAL=5` | مهلة الخمول، وكل كام تبادل يتحدّث ملخص المحادثة |
| الـ AI | `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`, `AI_BASE_URL` | `mock` للتجربة؛ `openai`/`groq`/`custom` للحقيقي |
| الـ CORS | `CORS_ORIGINS` | الأصول (origins) المسموح لها تكلّم الـ API من المتصفح |
| الواجهة | `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_AUTH_MODE` ... | **اللي بيبدأ بـ `NEXT_PUBLIC_` هو الوحيد اللي بيوصل للمتصفح** |

أمان: `.env` متجاهَل في git. **مفيش أي مفتاح حقيقي** في الملف الحالي (اتفحصت كل المفاتيح — فاضية).
السيرفر بيقرا `.env` من فولدر `backend/` أو من جذر المشروع تلقائيًا.

---

## 4. التشغيل المحلي (Demo) — تيرمنالين

### Terminal 1 — الـ Backend

```bash
conda activate EDU_env                    # (0) فعّل البيئة (كل terminal)
cd /mnt/h/.Projects/EDU_SAAS/backend
uv sync --frozen --inexact                # (1) سطّب المكتبات في EDU_env (أول مرة / بعد تحديث uv.lock)
uv run alembic upgrade head               # (2) اعمل الجداول
uv run python -m scripts.seed             # (3) حط البيانات التجريبية (آمن تكراره)
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000   # (4) شغّل الـ API
```

ليه كل خطوة؟

0. `conda activate EDU_env` — بيشغّل Python 3.12 والبيئة اللي فيها المكتبات. من غيرها الأوامر هتفشل.
1. `uv sync --frozen --inexact` — من غير المكتبات مفيش FastAPI ولا SQLAlchemy. بيسطّبهم جوّه `EDU_env` بنفس نسخ `uv.lock`.
2. `alembic upgrade head` — قاعدة البيانات جديدة وفاضية؛ الأمر ده بيعمل الجداول (students, lessons, conversations…).
   لازم **قبل** الـ seed.
3. `seed` — من غير طالب ودرس مفيش حاجة تتفتح. **Idempotent**: تشغيله مرتين ما بيعملش تكرار (جرّبناه فعلاً).
4. `uvicorn` — السيرفر نفسه. **لازم يفضل شغّال** طول ما بتستخدم الواجهة.

تأكد إنه شغّال:

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","env":"dev"}
```

وثائق الـ API التفاعلية: <http://127.0.0.1:8000/docs>

### Terminal 2 — الـ Frontend

```bash
conda activate EDU_env                    # نفس البيئة (فيها Node 22)
cd /mnt/h/.Projects/EDU_SAAS/frontend
npm install        # أول مرة بس (ممكن ياخد دقايق على /mnt/h)
npm run dev
```

افتح <http://localhost:3000> وسجّل دخول بـ `student@example.com` (من غير باسورد في الـ dev mode).

### بيانات الـ Demo

| العنصر | القيمة |
|--------|--------|
| الإيميل | `student@example.com` |
| السنة / الصف | 2026/2027 · الصف الثالث الإعدادي · الفصل الأول |
| المادة / الدرس | الدراسات الاجتماعية · «حرب أكتوبر 1973» (نسخة 1 منشورة) |
| الأدمن (V2) | `admin@example.com` (لازم يتعمل مرة واحدة بالأمر تحت) |

### أول أدمن (V2) — مرة واحدة بس

مفيش صفحة تسجيل أدمن، وده مقصود (R-7). من `backend/`:

```bash
# وضع التطوير: الـ id بيتحسب من الإيميل زي dev login
uv run python -m scripts.bootstrap_admin --email admin@example.com --dev
# مع Supabase: id المستخدم من Authentication → Users
uv run python -m scripts.bootstrap_admin --user-id <uuid> --email <email>
```

الأمر بيطبع **اسم قاعدة البيانات** قبل ما يكتب، فاتأكد منه. وبيرفض لو فيه أدمن موجود بالفعل،
والأدمنز التانيين بيتضافوا من صفحة «المسؤولون». داخل Docker:
`docker exec edu_saas-backend-1 python -m scripts.bootstrap_admin --email admin@example.com --dev`.
بعد الدخول بإيميل الأدمن، التطبيق بيفتح `/admin` لوحده.

---

## 5. التشغيل بـ Docker (اختياري)

```bash
cp .env.example .env
docker compose up --build
```

- الـ backend بيبني الصورة، ينفّذ `alembic upgrade head`، يعمل seed، ثم يشغّل uvicorn (ده شغل `docker-entrypoint.sh`).
- الـ frontend بيتبني كـ Next.js standalone، و`NEXT_PUBLIC_*` بتتحط **وقت البناء** (لو غيّرتها لازم `--build` تاني).
- بيانات SQLite محفوظة في volume اسمه `edu_data` فبتعيش بعد إعادة التشغيل.

```bash
docker compose logs -f backend      # متابعة اللوج
docker compose down                 # إيقاف (البيانات تفضل)
docker compose down -v              # إيقاف + مسح البيانات
```

> اتجرّب فعلًا (2026-12-10): الاتنين healthy، والـ E2E عدّى 8/8.
> ⚠️ جوه Docker، `MIGRATION_DATABASE_URL` و`BOOTSTRAP_DATABASE_URL` بيتصفّروا عن قصد
> (يعني يستخدموا `DATABASE_URL`)، عشان الـ migrations متروحش لـ Supabase بالغلط. لو عايز
> تستهدف قاعدة تانية، استخدم `COMPOSE_MIGRATION_DATABASE_URL` صراحةً.

---

## 6. اختبار المشروع (الأوامر دي بتثبت إنه سليم)

> كل الأوامر دي بتتنفّذ بعد `conda activate EDU_env` (القسم 0).

### Backend (من `backend/`)

```bash
uv run pytest                          # 81 اختبار — لازم كلهم يعدّوا
uv run ruff check app tests scripts    # فحص الأسلوب والأخطاء الشائعة
uv run mypy app                        # فحص الأنواع (type hints)
uv run alembic check                   # هل الموديلات متطابقة مع الـ migrations؟ (يحتاج DB مبنية: alembic upgrade head)
```

اختبار حيّ كامل (بيشغّل رحلة الطالب كلها على سيرفر شغّال):

```bash
uv run python -m scripts.smoke_api --base-url http://127.0.0.1:8000    # لازم 13/13
uv run python -m scripts.measure_performance --base-url http://127.0.0.1:8000
```

> تحذير: `smoke_api` و`measure_performance` **بيكتبوا فوق** `docs/api_snapshot.json` و `docs/performance.json`.
> ده طبيعي، بس خد بالك لو بتقارن بين نسخ.

### Frontend (من `frontend/`)

```bash
npx tsc --noEmit        # فحص TypeScript (مفيش مخرجات = نجاح)
npx vitest run          # 6 اختبارات
npx next build          # بناء إنتاج كامل
```

> السكربت `npm run lint` اتشال لأنه كان بيطلب إعداد ESLint مش موجود. بدله استخدم `npm run typecheck`.

### التراجع (Rollback) على قاعدة تجريبية فقط

```bash
cd backend
DATABASE_URL="sqlite+aiosqlite:////tmp/rollback.db" uv run alembic upgrade head
DATABASE_URL="sqlite+aiosqlite:////tmp/rollback.db" uv run alembic downgrade base
DATABASE_URL="sqlite+aiosqlite:////tmp/rollback.db" uv run alembic upgrade head
```

---

## 7. ✅ الأهم: لما تحدّث الكود أعمل إيه؟

كل ما تسحب تحديث (`git pull`) أو تعدّل ملفات، شوف إيه اللي اتغيّر وطبّق الصف المناسب:

| لو اتغيّر… | اعمل | ليه |
|------------|------|-----|
| `backend/pyproject.toml` أو `uv.lock` | `conda activate EDU_env && cd backend && uv sync --frozen --inexact` | مكتبات جديدة/نسخ جديدة |
| أي ملف في `backend/alembic/versions/` أو **موديل** (`models.py`) | `uv run alembic upgrade head` | القاعدة لازم تتطابق مع الكود، وإلا ستظهر أخطاء "no such column/table" |
| عدّلت موديل؟ | `uv run alembic revision --autogenerate -m "وصف"` ثم راجع الملف ثم `upgrade head` | **ممنوع** تعدّل الجداول يدويًا — Alembic هو المسؤول الوحيد عن الـ schema |
| `backend/scripts/seed.py` أو عايز بيانات من الأول | `rm -f backend/demo.db` ثم `alembic upgrade head` ثم `seed` | بيعيد البناء من الصفر |
| أي كود في `backend/app/` | **أعد تشغيل uvicorn** (أو شغّله بـ `--reload`) | من غير reload السيرفر ما بيحسّش بالتغيير |
| `.env` (أي متغير) | **أعد تشغيل الـ backend** | الإعدادات بتتقرا مرة واحدة عند البداية |
| `NEXT_PUBLIC_*` في `.env` | أعد تشغيل `npm run dev` (وفي Docker: `--build`) | القيم دي بتتحط في الـ bundle وقت البناء |
| `frontend/package.json` أو `package-lock.json` | `cd frontend && npm install` | مكتبات جديدة |
| كود الواجهة (`frontend/src`) | مفيش — `npm run dev` بيحدّث لوحده | Hot reload |

**روتين ما قبل أي Commit/عرض:**

```bash
cd backend && uv run pytest && uv run ruff check app tests scripts && uv run mypy app
cd ../frontend && npx tsc --noEmit && npx vitest run
```

كل حاجة لازم تعدّي. لو أي حاجة فشلت **ما تكمّلش** — صلّحها الأول.

---

## 8. التحويل إلى Supabase (طريق الإنتاج)

> ده بيقفل مهام Phase 0 (T001–T005). سجّل اللي تلاحظه في `specs/001-student-text-learning/verification.md`.

### 8.1 قاعدة البيانات

1. املا `SUPABASE_DB_PASSWORD` و `DATABASE_URL` (Session pooler بصيغة `postgresql+psycopg://...`).
2. شغّل الـ migrations **مرة واحدة** من جهاز موثوق:

```bash
cd backend
uv run alembic upgrade head
uv run alembic current
```

الـ driver مضبوط على `prepare_threshold=None` (من غير prepared statements) وده الإعداد الآمن مع الـ poolers.

### 8.2 تسجيل الدخول (Authentication)

في `.env`:

```ini
APP_ENV=production
AUTH_MODE=supabase
SUPABASE_URL=https://YOUR-PROJECT.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_JWT_SECRET=...          # لو مشروعك لسه بيوقّع HS256
SUPABASE_JWT_AUDIENCE=authenticated
DEV_JWT_SECRET=<قيمة عشوائية طويلة>
NEXT_PUBLIC_AUTH_MODE=supabase
NEXT_PUBLIC_SUPABASE_URL=https://YOUR-PROJECT.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=...
```

طريقة التحقق من التوكن:

- لو `SUPABASE_JWT_SECRET` موجود ← تحقق **HS256** مع فحص الـ audience.
- لو فاضي ← الـ backend بيجيب مفاتيح المشروع (JWKS) ويتحقق بـ **RS256 أو ES256**
  (ES256 هو الافتراضي في مشاريع Supabase الجديدة — **ده اتضاف في المراجعة دي**، قبلها كان RS256 فقط)،
  ويفحص الـ issuer لو `SUPABASE_JWT_ISSUER` متحدد.

في وضع `production` التطبيق **بيرفض يشتغل** لو `AUTH_MODE=dev` أو قاعدة SQLite أو `DEV_JWT_SECRET` الافتراضي. ده مقصود.

### 8.3 إنشاء الطالب والتسجيل

لازم `students.id` يساوي الـ UUID بتاع مستخدم Supabase Auth:

```sql
insert into students (id, email, display_name, status, created_at, updated_at)
values ('<auth-user-uuid>', 'student@example.com', 'طالب', 'active', now(), now());

insert into enrollments (id, student_id, academic_year_id, grade_id, term_id, status, created_at, updated_at)
select gen_random_uuid(), '<auth-user-uuid>', y.id, g.id, t.id, 'active', now(), now()
from academic_years y, grades g, terms t
where y.label = '2026/2027'
  and g.label = 'الصف الثالث الإعدادي'
  and t.academic_year_id = y.id and t.grade_id = g.id
limit 1;
```

### 8.4 أول تسجيل دخول حقيقي (T005)

1. سجّل دخول من الواجهة.
2. `GET /api/v1/me/context` لازم يرجّع 200.
3. غيّر حرف واحد في التوكن ← `401`.
4. توكن منتهي ← `401`.

---

## 9. تغيير مزوّد الذكاء الاصطناعي (قرار R-4)

المزوّد **لسه ما اتحددش**. الـ demo بيستخدم `mock` (بيختار جُمل من نص الدرس نفسه — مش نموذج ذكاء اصطناعي حقيقي).

بعد موافقة Omar:

```ini
AI_PROVIDER=openai        # أو groq / custom
AI_MODEL=<اسم الموديل المعتمد>
AI_API_KEY=<المفتاح>
AI_BASE_URL=              # للـ custom فقط
AI_TIMEOUT_SECONDS=45
```

أعد تشغيل الـ backend. لو المفتاح ناقص بيرفض يبدأ بـ `AI_API_KEY is required...` (ده مقصود).
شغّل تقييم `docs/AI_EVALUATION_RUBRIC.md` **قبل** الاستخدام الفعلي.

---

## 10. عمليات قاعدة البيانات

```bash
cd backend
uv run alembic upgrade head       # طبّق كل التحديثات
uv run alembic downgrade -1       # ارجع خطوة
uv run alembic downgrade base     # ارجع للصفر (بيمسح البيانات!)
uv run alembic current            # أنا واقف عند أنهي نسخة؟
uv run alembic check              # لازم يقول: No new upgrade operations detected
```

نسخ احتياطي (PostgreSQL/Supabase):

```bash
pg_dump "$DATABASE_URL" -Fc -f backup_$(date +%F).dump
pg_restore -d "$DATABASE_URL" --clean --if-exists backup_YYYY-MM-DD.dump
```

مفيش لوحة تحكم للمحتوى: الدروس بتتضاف بالـ seed. نشر نسخة جديدة = صف جديد في `lesson_versions`
(رقم النسخة + 1، حالة `published`). المحادثات القديمة بتفضل مرتبطة بالنسخة اللي بدأت عليها.

---

## 11. المشاكل الشائعة وحلولها

| العَرَض | السبب | الحل |
|---------|-------|------|
| الدخول يطلع **«Failed to fetch»** | الـ backend مش شغّال أو على بورت تاني | شغّل Terminal 1 وخليه مفتوح؛ جرّب `curl http://localhost:8000/health`؛ راجع `NEXT_PUBLIC_API_URL` |
| `node: command not found` / `uvicorn: command not found` | ما فعّلتش البيئة | نفّذ `conda activate EDU_env` (في كل terminal جديد) |
| `No module named ...` | البيئة مش مفعّلة أو المكتبات مش متسطّبة في `EDU_env` | `conda activate EDU_env` ثم `cd backend && uv sync --frozen --inexact` |
| `uv: command not found` | بتشغّل من PowerShell أو `uv` مش في الـ PATH | ادخل WSL؛ أو `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| بايثون في البيئة نسخة غلط (3.11 / 3.14) | البيئة اتعملت بنسخة غير مدعومة | `conda install -n EDU_env python=3.12 -y` ثم `uv sync --frozen --inexact` |
| `uv run` بيعمل `backend/.venv` جديد بدل EDU_env | المتغيّر `UV_PROJECT_ENVIRONMENT` مش مفعّل | `conda activate EDU_env` (أو أعد خطوة 2.2) وتأكد: `echo $UV_PROJECT_ENVIRONMENT` |
| `no such table: ...` | ما اشتغلش `alembic upgrade head` على القاعدة دي | نفّذه، وبعده الـ seed |
| `alembic check` يقول *Target database is not up to date* | القاعدة مش على آخر نسخة | `alembic upgrade head` الأول |
| `npm install` → `ETIMEDOUT` | الشبكة/الدرايف بطيء | `npm_config_fetch_retries=5 npm_config_fetch_timeout=600000 npm install` |
| بطء شديد | المشروع على `/mnt/h` | انسخه لـ `~/EDU_SAAS` داخل WSL |
| `Address already in use` | البورت 3000/8000 مشغول | `--port 8001` و `NEXT_PUBLIC_API_URL=http://localhost:8001` |
| `401 unauthorized` | توكن ناقص/منتهي | الواجهة بتمسح التوكن وتحوّلك لصفحة الدخول تلقائيًا؛ سجّل دخول تاني |
| `404 no_eligible_enrollment` | الطالب مالوش تسجيل ساري | شغّل الـ seed أو أضف التسجيل (8.3) |
| `403 out_of_academic_context` | الدرس لصف/مادة تانية | سلوك مقصود |
| `403 not_conversation_owner` | محادثة طالب آخر | سلوك مقصود |
| `409 session_expired` | 15 دقيقة خمول | الواجهة بتعيد المحاولة تلقائيًا |
| `413 message_too_large` | الرسالة > 2000 حرف | اختصرها |
| `429 rate_limited` | أكتر من 20 رسالة/دقيقة | استنى `Retry-After` |
| `502 tutor_unavailable` | مزوّد الـ AI فشل | راجع المفتاح/الرابط؛ مفيش بيانات اتكتبت |
| التطبيق رافض يشتغل في production | تحقق مقصود | اقرا رسالة الخطأ، بتسمّي كل إعداد غلط |
| خطأ CORS | الـ origin مش مسموح | ضيفه في `CORS_ORIGINS` (في dev المسموح تلقائيًا: localhost و 127.0.0.1 وعناوين الشبكة المحلية) |

---

## 12. حدود معروفة

- **الـ Rate limiter في الذاكرة** — بيتصفّر مع كل إعادة تشغيل ومش بيشتغل صح مع أكتر من process (محتاج Redis).
- **إرسال رسالتين في نفس اللحظة لنفس المحادثة**: ممكن واحدة تفشل (تعارض في رقم التسلسل `sequence`) — الواجهة بتمنع الإرسال المزدوج، لكن الـ API نفسه ما بيحوّلش الخطأ لـ 409 لسه.
- **مفيش لوحة اعتماد للمحتوى** — الدروس بالـ seed فقط، والمحتوى الحالي تجريبي.
- **الدخول التجريبي** ممنوع في production (محمي بالتحقق عند البدء).
- **مفيش اختيار لمكان الاستضافة (R-10)** — صور Docker محايدة.

---

## 13. التراجع عن الـ feature بالكامل

```bash
docker compose down            # لو كان شغّال بـ Docker
cd backend && uv run alembic downgrade base   # (خد نسخة احتياطية الأول في أي بيئة حقيقية)
rm -f demo.db                  # بيانات الـ demo المحلية
rm -f ../.env                  # ملف الإعدادات
```

مفيش حاجة خارج جداول الـ feature بتتأثر.
