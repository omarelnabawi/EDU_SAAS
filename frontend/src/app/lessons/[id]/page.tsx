"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Guard } from "@/components/Guard";
import { Header } from "@/components/Header";
import { api, ApiError } from "@/lib/api";
import { formatArabicDate } from "@/lib/format";
import type { ConversationSummary, LessonDetail } from "@/lib/types";

function LessonView() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const lessonId = params.id;

  const [lesson, setLesson] = useState<LessonDetail | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [lessonResponse, conversationsResponse] = await Promise.all([
          api.get<LessonDetail>(`/api/v1/lessons/${lessonId}`),
          api.get<ConversationSummary[]>(`/api/v1/lessons/${lessonId}/conversations`),
        ]);
        if (cancelled) return;
        setLesson(lessonResponse);
        setConversations(conversationsResponse);
      } catch (loadError) {
        if (cancelled) return;
        const apiError = loadError as ApiError;
        setError(
          apiError.code === "out_of_academic_context"
            ? "هذا الدرس خارج نطاقك الدراسي، ولا يمكن عرض محتواه."
            : apiError.code === "lesson_not_found"
              ? "هذا الدرس غير متاح أو لم يُنشر بعد."
              : apiError.message,
        );
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [lessonId]);

  async function startConversation() {
    setStarting(true);
    setError(null);
    try {
      const created = await api.post<{ conversation_id: string }>(
        `/api/v1/lessons/${lessonId}/conversations`,
      );
      router.push(`/conversations/${created.conversation_id}`);
    } catch (startError) {
      setError((startError as ApiError).message);
      setStarting(false);
    }
  }

  if (error) {
    return (
      <>
        <Header />
        <main className="container stack" style={{ padding: "2rem 0" }}>
          <div className="alert alert-error" role="alert">
            {error}
          </div>
          <Link className="btn btn-ghost" href="/lessons">
            العودة إلى الدروس
          </Link>
        </main>
      </>
    );
  }

  if (!lesson) {
    return (
      <>
        <Header />
        <main className="container" style={{ padding: "2rem 0" }}>
          <p className="meta">جارٍ تحميل الدرس…</p>
        </main>
      </>
    );
  }

  return (
    <>
      <Header />
      <main className="container stack" style={{ padding: "2rem 0 3rem" }}>
        <div className="row" style={{ justifyContent: "space-between" }}>
          <Link className="btn btn-ghost" href="/lessons">
            → كل الدروس
          </Link>
          <span className="chip">النسخة {lesson.version_number}</span>
        </div>

        <article className="card">
          <span className="chip">{lesson.subject_label}</span>
          <h1 style={{ marginTop: "0.75rem" }}>{lesson.title}</h1>
          <p className="meta">نُشرت {formatArabicDate(lesson.published_at)}</p>
          <hr style={{ border: 0, borderTop: "1px solid var(--line)", margin: "1rem 0" }} />
          <div className="lesson-body">{lesson.content}</div>
        </article>

        <section className="card stack">
          <div>
            <h2>محادثاتك عن هذا الدرس</h2>
            <p className="meta">
              كل محادثة مرتبطة بنسخة الدرس التي بدأتها، حتى لو نُشرت نسخة أحدث لاحقًا.
            </p>
          </div>

          <button className="btn btn-gold" onClick={startConversation} disabled={starting} type="button">
            {starting ? <span className="spinner" /> : null}
            {starting ? "جارٍ بدء المحادثة…" : "ابدأ محادثة جديدة"}
          </button>

          {conversations.length === 0 ? (
            <p className="meta">لا توجد محادثات بعد. ابدأ أول حوار حول الدرس.</p>
          ) : (
            <div className="stack" style={{ gap: "0.6rem" }}>
              {conversations.map((conversation) => (
                <div
                  key={conversation.conversation_id}
                  className="row"
                  style={{
                    justifyContent: "space-between",
                    border: "1px solid var(--line)",
                    borderRadius: 12,
                    padding: "0.7rem 0.9rem",
                  }}
                >
                  <div>
                    <strong>{conversation.exchange_count} تبادل</strong>
                    <div className="meta">آخر نشاط {formatArabicDate(conversation.last_activity_at)}</div>
                  </div>
                  <Link className="btn btn-ghost" href={`/conversations/${conversation.conversation_id}`}>
                    تابع
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
      <footer className="footer">محتوى الدرس معتمد ومنشور، وغير قابل للتعديل داخل المحادثة.</footer>
    </>
  );
}

export default function LessonPage() {
  return (
    <Guard>
      <LessonView />
    </Guard>
  );
}
