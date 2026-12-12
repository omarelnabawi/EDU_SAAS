# النشر المجاني (V2.1)

| الجزء | المكان | مجاني؟ | ملاحظة |
|---|---|---|---|
| الواجهة (Next.js) | **Vercel** | أيوه | سريعة ومبتنامش |
| السيرفر (FastAPI) | **Render** | أيوه | بينام بعد 15 دقيقة من غير استخدام، وأول طلب بعدها بياخد حوالي دقيقة |
| الداتابيز والدخول | **Supabase** | أيوه (اللي عندك) | المشروع بيتوقف لو فضل 7 أيام من غير استخدام، وبترجعه بضغطة من اللوحة |
| المعلّم | **Groq**، و**Gemini** لو Groq وقع | أيوه | حصص يومية محدودة |

الترتيب مهم: **Render الأول**، عشان الواجهة محتاجة عنوان السيرفر وقت البناء.

## 1. السيرفر على Render
1. ادخل https://render.com، وسجّل بحساب GitHub.
2. **New ← Blueprint**، واختار الريبو `EDU_SAAS`. Render هيقرا `render.yaml` لوحده.
3. هيطلب منك القيم دي. انسخها من ملف `.env` على اللابتوب:
   | الاسم | من `.env` |
   |---|---|
   | `DATABASE_URL` | `DATABASE_URL` |
   | `MIGRATION_DATABASE_URL` | `MIGRATION_DATABASE_URL` |
   | `SUPABASE_URL` | `SUPABASE_URL` |
   | `SUPABASE_JWT_SECRET` | `SUPABASE_JWT_SECRET` |
   | `GROQ_API_KEY` | `GROQ_API_KEY` |
   | `GEMINI_API_KEY` | `GEMINI_API_KEY` |
   | `CORS_ORIGINS` | اكتب مؤقتًا `http://localhost:3000`، وهنغيّره في الخطوة 3 |
4. **Apply**، واستنى البناء يخلص (حوالي 5 دقايق).
5. افتح `https://<اسم-الخدمة>.onrender.com/health`. المفروض تشوف `{"status":"ok","env":"production"}`.

> السيرفر بيشغّل `alembic upgrade head` كل ما يبدأ. Supabase دلوقتي على `0006`، وده مطابق لـ `main`، فمش هيحصل أي تغيير.

## 2. الواجهة على Vercel
1. ادخل https://vercel.com، وسجّل بحساب GitHub.
2. **Add New ← Project**، واختار `EDU_SAAS`.
3. **Root Directory:** `frontend`. الـ Framework هيتعرف لوحده على إنه Next.js.
4. **Environment Variables:**
   | الاسم | القيمة |
   |---|---|
   | `NEXT_PUBLIC_API_URL` | عنوان Render من الخطوة 1، **من غير `/` في الآخر** |
   | `NEXT_PUBLIC_AUTH_MODE` | `supabase` |
   | `NEXT_PUBLIC_SUPABASE_URL` | من `.env` |
   | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | من `.env` |
5. **Deploy**. هتاخد عنوان زي `https://edu-saas-xxxx.vercel.app`.

## 3. اربطهم ببعض
1. في Render: **Environment ← `CORS_ORIGINS`**، وحط عنوان Vercel بالظبط، مثلًا `https://edu-saas-xxxx.vercel.app`، و**Save**. السيرفر هيعيد التشغيل لوحده.
2. افتح عنوان Vercel من التليفون أو أي جهاز، وادخل بإيميلك. هتفتح **لوحة الإدارة** على طول.

## بعد كده
- أي `push` على `main` بيعمل نشر جديد أوتوماتيك على الاتنين.
- الطلاب بيدخلوا بحسابات Supabase. تعمل الحساب من **Supabase ← Authentication ← Users ← Add user**، أو من صفحة تسجيل بعدين.
- لو حد اشتكى إن أول فتحة بطيئة، ده Render وهو بيصحى. ده طبيعي في الخطة المجانية.
