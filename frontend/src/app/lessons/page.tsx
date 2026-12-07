"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Guard } from "@/components/Guard";
import { Header } from "@/components/Header";
import { api, ApiError } from "@/lib/api";
import { formatArabicDate } from "@/lib/format";
import type { ContextResponse, LessonSummary } from "@/lib/types";

function LessonsView() {
  const [lessons, setLessons] = useState<LessonSummary[] | null>(null);
  const [context, setContext] = useState<ContextResponse | null>(null);
  const [error, setError] = useState<{ code: string; message: string } | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const contextResponse = await api.get<ContextResponse>("/api/v1/me/context");
        const lessonsResponse = await api.get<LessonSummary[]>("/api/v1/lessons");
        if (cancelled) return;
        setContext(contextResponse);
        setLessons(lessonsResponse);
      } catch (loadError) {
        if (cancelled) return;
        const apiError = loadError as ApiError;
        setError({
          code: apiError.code ?? "unknown",
          message: apiError.message ?? "تعذّر تحميل الدروس.",
        });
        setLessons([]);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const contextLabel = context?.academic_context
    ? `الفصل الدراسي · ${String(context.academic_context.subject_ids.length)} مادة`
    : null;

  return (
    <>
      <Header />
      <main className="container stack" style={{ padding: "2rem 0 3rem" }}>
        <div className="card" style={{ background: "linear-gradient(135deg,#0f5c5a,#0a4341)", color: "#fff" }}>
          <h1 style={{ fontSize: "1.5rem", marginBottom: "0.35rem" }}>دروسك المتاحة</h1>
          <p style={{ margin: 0, opacity: 0.9 }}>
            {context?.academic_context
              ? "هذه الدروس منشورة داخل نطاقك الدراسي المعتمد. اختر درسًا وابدأ الحوار."
              : "جارٍ تحديد نطاقك الدراسي…"}
          </p>
          {contextLabel ? <span className="chip" style={{ marginTop: "0.75rem" }}>{contextLabel}</span> : null}
        </div>

        {error ? (
          <div className="alert alert-error" role="alert">
            {error.code === "no_eligible_enrollment"
              ? "لا يوجد تسجيل دراسي ساري لهذا العام. راجع شؤون الطلاب ثم أعد تسجيل الدخول."
              : error.message}
          </div>
        ) : null}

        {lessons === null ? (
          <p className="meta">جارٍ تحميل الدروس…</p>
        ) : lessons.length === 0 && !error ? (
          <div className="card">
            <h2>لا توجد دروس منشورة بعد</h2>
            <p className="meta">
              سيظهر الدرس هنا بمجرد اعتماده ونشره من فريق المحتوى. لا يمكن الوصول إلى
              أي درس غير منشور حتى لو كان الرابط معروفًا.
            </p>
          </div>
        ) : (
          <div className="grid">
            {lessons.map((lesson) => (
              <article key={lesson.lesson_id} className="card lesson-card">
                <div>
                  <span className="chip">{lesson.subject_label}</span>
                  <h2 style={{ marginTop: "0.75rem" }}>{lesson.title}</h2>
                  <p className="meta">
                    النسخة {lesson.version_number} · نُشرت{" "}
                    {formatArabicDate(lesson.published_at)}
                  </p>
                </div>
                <Link className="btn btn-primary" href={`/lessons/${lesson.lesson_id}`}>
                  افتح الدرس
                </Link>
              </article>
            ))}
          </div>
        )}
      </main>
      <footer className="footer">المحتوى المعروض هو محتوى تجريبي معتمد للنشر.</footer>
    </>
  );
}

export default function LessonsPage() {
  return (
    <Guard>
      <LessonsView />
    </Guard>
  );
}
