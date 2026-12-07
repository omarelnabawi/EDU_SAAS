"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Guard } from "@/components/Guard";
import { Header } from "@/components/Header";
import { api, ApiError } from "@/lib/api";
import { formatArabicDate, groundingLabel } from "@/lib/format";
import type { ChatMessage, ResumePayload, SendMessageResponse } from "@/lib/types";

function ConversationView() {
  const params = useParams<{ id: string }>();
  const conversationId = params.id;

  const [resume, setResume] = useState<ResumePayload | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [fullHistory, setFullHistory] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const load = useCallback(async () => {
    try {
      const payload = await api.get<ResumePayload>(`/api/v1/conversations/${conversationId}`);
      setResume(payload);
      setMessages(payload.recent_messages);
      setFullHistory(false);
    } catch (loadError) {
      setError((loadError as ApiError).message);
    }
  }, [conversationId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  async function showFullHistory() {
    try {
      const payload = await api.get<{ messages: ChatMessage[] }>(
        `/api/v1/conversations/${conversationId}/messages?limit=200`,
      );
      setMessages(payload.messages);
      setFullHistory(true);
    } catch (historyError) {
      setError((historyError as ApiError).message);
    }
  }

  async function send(event: React.FormEvent) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || sending) return;

    setSending(true);
    setError(null);
    setNotice(null);
    try {
      const response = await api.post<SendMessageResponse>(
        `/api/v1/conversations/${conversationId}/messages`,
        { content },
      );
      setDraft("");
      setMessages((current) => [...current, response.student_message, response.tutor_message]);
      if (response.summary_refreshed) {
        setNotice("تم تحديث ملخص المحادثة تلقائيًا بعد هذا التبادل.");
      }
      if (resume) {
        setResume({ ...resume, session: { ...resume.session, active: true } });
      }
    } catch (sendError) {
      const apiError = sendError as ApiError;
      if (apiError.code === "session_expired") {
        setNotice("بدأنا جلسة جديدة بعد انتهاء الجلسة السابقة لعدم النشاط.");
        await load();
      } else {
        setError(apiError.message);
      }
    } finally {
      setSending(false);
    }
  }

  if (error && !resume) {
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

  if (!resume) {
    return (
      <>
        <Header />
        <main className="container" style={{ padding: "2rem 0" }}>
          <p className="meta">جارٍ تحميل المحادثة…</p>
        </main>
      </>
    );
  }

  return (
    <>
      <Header />
      <main className="container stack" style={{ padding: "2rem 0 3rem" }}>
        <div className="row" style={{ justifyContent: "space-between" }}>
          <Link className="btn btn-ghost" href={`/lessons/${resume.lesson.lesson_id}`}>
            → {resume.lesson.title}
          </Link>
          <span className={`chip`} style={{ background: resume.session.active ? "#e4f3ea" : "#f6e9e9" }}>
            {resume.session.active ? "جلسة نشطة" : "الجلسة منتهية — أرسل رسالة لبدء جلسة جديدة"}
          </span>
        </div>

        <section className="card">
          <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
            <div>
              <h1 style={{ fontSize: "1.4rem" }}>{resume.lesson.title}</h1>
              <p className="meta">
                نسخة الدرس {resume.lesson.version_number} · محادثة محفوظة
              </p>
            </div>
            <span className="chip">
              {typeof resume.academic_context_snapshot["grade_label"] === "string"
                ? String(resume.academic_context_snapshot["grade_label"])
                : "المرحلة الإعدادية"}
            </span>
          </div>

          {resume.rolling_summary ? (
            <div className="alert alert-info" style={{ marginTop: "1rem" }}>
              <strong>ملخص ما سبق:</strong> {resume.rolling_summary.text}
            </div>
          ) : null}
        </section>

        <section className="card stack">
          {!fullHistory ? (
            <div className="row" style={{ justifyContent: "space-between" }}>
              <span className="meta">
                نعرض آخر {messages.length} رسالة للسياق السريع.
              </span>
              <button className="btn btn-ghost" type="button" onClick={showFullHistory}>
                عرض المحادثة كاملة
              </button>
            </div>
          ) : (
            <span className="meta">المحادثة كاملة ({messages.length} رسالة).</span>
          )}

          <div className="chat" aria-live="polite">
            {messages.length === 0 ? (
              <p className="meta">ابدأ بسؤال مُعلّمك عن سبب أو حدث أو نتيجة وردت في الدرس.</p>
            ) : null}

            {messages.map((message) => {
              const label = groundingLabel(message.grounding);
              return (
                <div
                  key={message.sequence}
                  className={`bubble ${message.role === "student" ? "bubble-student" : "bubble-tutor"}`}
                >
                  <p>{message.content}</p>
                  <div className="row" style={{ justifyContent: "space-between", gap: "0.5rem" }}>
                    <span className="meta" style={{ fontSize: "0.7rem" }}>
                      {message.role === "student" ? "أنت" : "مُعلّم"} · #{message.sequence}
                    </span>
                    {label ? <span className={`badge ${label.tone}`}>{label.text}</span> : null}
                  </div>
                </div>
              );
            })}

            {sending ? (
              <div className="bubble bubble-tutor">
                <p className="meta">مُعلّم يكتب…</p>
              </div>
            ) : null}
            <div ref={bottomRef} />
          </div>

          {notice ? <p className="alert alert-info">{notice}</p> : null}
          {error ? (
            <p className="alert alert-error" role="alert">
              {error}
            </p>
          ) : null}

          <form className="composer" onSubmit={send}>
            <label className="sr-only" htmlFor="message">
              اكتب سؤالك
            </label>
            <textarea
              id="message"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="اكتب سؤالك عن الدرس هنا…"
              maxLength={2000}
              disabled={sending}
            />
            <button className="btn btn-primary" type="submit" disabled={sending || !draft.trim()}>
              {sending ? <span className="spinner" /> : null}
              {sending ? "جارٍ الإرسال…" : "أرسل"}
            </button>
          </form>
          <p className="meta" style={{ marginBottom: 0 }}>
            الإجابات مقيّدة بمحتوى الدرس المعتمد. الأسئلة خارج الدرس يتم رفضها بلطف وإعادة
            توجيهك إلى ما يغطيه الدرس.
          </p>
        </section>

        <p className="meta">
          هذه المحادثة خاصة بحسابك فقط. لا يمكن للمعلمين أو أولياء الأمور أو أي طالب آخر
          قراءتها في هذه النسخة.
        </p>
      </main>
      <footer className="footer">محادثاتك محفوظة ويمكنك العودة إليها في أي وقت.</footer>
    </>
  );
}

export default function ConversationPage() {
  return (
    <Guard>
      <ConversationView />
    </Guard>
  );
}
