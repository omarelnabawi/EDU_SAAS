"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Messages, useAdminAction } from "@/components/AdminForm";
import { ENROLLMENT_STATUS_LABEL, HISTORY_ACTION_LABEL, adminApi } from "@/lib/admin-api";
import type { Curriculum, CurriculumVersion, EnrollmentRow, VersionTree } from "@/lib/admin-types";
import { formatArabicDate } from "@/lib/format";

type Pending = { id: string; action: "suspend" | "reactivate" | "close" | "term" } | null;

const ACTION_LABEL = {
  suspend: "إيقاف مؤقت",
  reactivate: "إعادة تفعيل",
  close: "إغلاق",
  term: "تغيير الفصل",
};

export default function StudentPage() {
  const { id } = useParams<{ id: string }>();
  const [enrollments, setEnrollments] = useState<EnrollmentRow[]>([]);
  const [trees, setTrees] = useState<Record<string, VersionTree>>({});
  const [pending, setPending] = useState<Pending>(null);
  const [reason, setReason] = useState("");
  const [termId, setTermId] = useState("");
  // Enroll form
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [versions, setVersions] = useState<CurriculumVersion[]>([]);
  const [pick, setPick] = useState({ curriculum: "", version: "", offering: "", term: "" });
  const [pickTree, setPickTree] = useState<VersionTree | null>(null);
  // Transfer request (four-eyes: another admin approves it on /admin/transfers)
  const [transfer, setTransfer] = useState<{ id: string; version: string; reason: string } | null>(null);
  const [activeVersions, setActiveVersions] = useState<CurriculumVersion[]>([]);

  const load = useCallback(async () => {
    const rows = (await adminApi.studentEnrollments(id)).items;
    setEnrollments(rows);
    const versionIds = [...new Set(rows.map((r) => r.curriculum_version_id).filter(Boolean))] as string[];
    const loaded = await Promise.all(versionIds.map(async (v) => [v, await adminApi.tree(v)] as const));
    setTrees(Object.fromEntries(loaded));
    const allCurricula = (await adminApi.curricula()).items;
    setCurricula(allCurricula);
    const lists = await Promise.all(allCurricula.map((c) => adminApi.versions(c.id)));
    setActiveVersions(lists.flatMap((l) => l.items).filter((v) => v.status === "active"));
  }, [id]);
  const { busy, error, notice, run } = useAdminAction(load);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  useEffect(() => {
    if (!pick.curriculum) return;
    void adminApi.versions(pick.curriculum).then((r) => setVersions(r.items.filter((v) => v.status === "active")));
  }, [pick.curriculum]);

  useEffect(() => {
    if (!pick.version) return;
    void adminApi.tree(pick.version).then(setPickTree);
  }, [pick.version]);

  function termsOf(row: EnrollmentRow) {
    const tree = row.curriculum_version_id ? trees[row.curriculum_version_id] : undefined;
    return tree?.offerings.find((o) => o.id === row.offering_id)?.terms ?? [];
  }

  const pickedOffering = pickTree?.offerings.find((o) => o.id === pick.offering);
  const open = (row: EnrollmentRow) => row.status === "active" || row.status === "suspended";

  return (
    <div className="stack">
      <Link className="btn btn-ghost" href="/admin/students" style={{ alignSelf: "flex-start" }}>
        → العودة إلى الطلاب
      </Link>
      <h1 style={{ fontSize: "1.5rem" }}>تسجيلات الطالب</h1>
      <Messages error={error} notice={notice} />

      {enrollments.map((row) => {
        const status = ENROLLMENT_STATUS_LABEL[row.status];
        const actions: ("suspend" | "reactivate" | "close" | "term")[] =
          row.status === "active" ? ["suspend", "close", "term"] : row.status === "suspended" ? ["reactivate", "close", "term"] : [];
        return (
          <section className="card stack" key={row.id}>
            <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
              <h2>
                {row.grade_label} · {row.academic_year_label}
              </h2>
              <span className={`badge ${status.tone}`}>{status.text}</span>
            </div>
            <p className="meta">
              نسخة المنهج: {row.version_label} · الفصل الحالي: {row.term_label}
            </p>

            {open(row) ? (
              <div className="row" style={{ gap: "0.4rem", flexWrap: "wrap" }}>
                {actions.map((action) => (
                  <button key={action} className="btn btn-ghost" type="button"
                    onClick={() => { setPending({ id: row.id, action }); setReason(""); setTermId(""); }}>
                    {ACTION_LABEL[action]}
                  </button>
                ))}
              </div>
            ) : null}

            {open(row) ? (
              transfer?.id === row.id ? (
                <form className="row inline-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void run(() => adminApi.submitTransfer(row.id, transfer.version, transfer.reason),
                      "تم تقديم طلب النقل. يجب أن يوافق عليه مسؤول آخر من صفحة «طلبات النقل».")
                      .then((ok) => ok && setTransfer(null));
                  }}>
                  <select aria-label="نسخة المنهج المستهدفة" required value={transfer.version}
                    onChange={(e) => setTransfer({ ...transfer, version: e.target.value })}>
                    <option value="">نسخة المنهج المستهدفة</option>
                    {activeVersions.filter((v) => v.id !== row.curriculum_version_id).map((v) => (
                      <option key={v.id} value={v.id}>{v.version_label}</option>
                    ))}
                  </select>
                  <input aria-label="سبب النقل" placeholder="سبب النقل (مطلوب)" required value={transfer.reason}
                    onChange={(e) => setTransfer({ ...transfer, reason: e.target.value })} />
                  <button className="btn btn-gold" type="submit" disabled={busy}>تقديم الطلب</button>
                  <button className="btn btn-ghost" type="button" onClick={() => setTransfer(null)}>إلغاء</button>
                </form>
              ) : (
                <button className="btn btn-ghost" type="button" style={{ alignSelf: "flex-start" }}
                  onClick={() => setTransfer({ id: row.id, version: "", reason: "" })}>
                  طلب نقل إلى منهج آخر
                </button>
              )
            ) : null}

            {pending?.id === row.id ? (
              <form className="row inline-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  const action = pending.action;
                  void run(
                    () => (action === "term" ? adminApi.changeTerm(row.id, termId, reason) : adminApi.enrollmentAction(row.id, action, reason)),
                    "تم تنفيذ الإجراء وتسجيله في السجل.",
                  ).then((ok) => ok && setPending(null));
                }}>
                {pending.action === "term" ? (
                  <select aria-label="الفصل الجديد" required value={termId} onChange={(e) => setTermId(e.target.value)}>
                    <option value="">اختر الفصل</option>
                    {termsOf(row).filter((t) => t.id !== row.active_offering_term_id).map((t) => (
                      <option key={t.id} value={t.id}>{t.label_ar}</option>
                    ))}
                  </select>
                ) : null}
                <input aria-label="السبب" placeholder={pending.action === "reactivate" ? "السبب (اختياري)" : "السبب (مطلوب)"}
                  required={pending.action !== "reactivate"} value={reason} onChange={(e) => setReason(e.target.value)} style={{ minWidth: 220 }} />
                <button className="btn btn-gold" type="submit" disabled={busy}>تأكيد {ACTION_LABEL[pending.action]}</button>
                <button className="btn btn-ghost" type="button" onClick={() => setPending(null)}>إلغاء</button>
              </form>
            ) : null}

            <details>
              <summary className="meta">السجل التاريخي ({row.history?.length ?? 0})</summary>
              <ol className="lesson-list" style={{ marginTop: "0.5rem" }}>
                {(row.history ?? []).map((h) => (
                  <li key={h.id}>
                    <span>
                      {HISTORY_ACTION_LABEL[h.action] ?? h.action}
                      {h.reason ? <span className="meta"> — {h.reason}</span> : null}
                    </span>
                    <span className="meta">{formatArabicDate(h.created_at)}</span>
                  </li>
                ))}
              </ol>
            </details>
          </section>
        );
      })}
      {enrollments.length === 0 ? <p className="meta">لا توجد تسجيلات لهذا الطالب.</p> : null}

      <section className="card stack">
        <h2>تسجيل جديد</h2>
        <p className="meta">يُسمح بتسجيل مفتوح واحد فقط للطالب في كل عام دراسي، وفي نسخة منهج مفعّلة.</p>
        <form className="row inline-form"
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => adminApi.enroll(id, pick.offering, pick.term), "تم تسجيل الطالب.");
          }}>
          <select aria-label="المنهج" required value={pick.curriculum}
            onChange={(e) => setPick({ curriculum: e.target.value, version: "", offering: "", term: "" })}>
            <option value="">المنهج</option>
            {curricula.map((c) => <option key={c.id} value={c.id}>{c.name_ar}</option>)}
          </select>
          <select aria-label="النسخة المفعّلة" required value={pick.version}
            onChange={(e) => setPick({ ...pick, version: e.target.value, offering: "", term: "" })}>
            <option value="">النسخة المفعّلة</option>
            {versions.map((v) => <option key={v.id} value={v.id}>{v.version_label}</option>)}
          </select>
          <select aria-label="العرض الدراسي" required value={pick.offering}
            onChange={(e) => setPick({ ...pick, offering: e.target.value, term: "" })}>
            <option value="">العام والصف</option>
            {pickTree?.offerings.map((o) => (
              <option key={o.id} value={o.id}>{o.grade_label} · {o.academic_year_label}</option>
            ))}
          </select>
          <select aria-label="الفصل" required value={pick.term} onChange={(e) => setPick({ ...pick, term: e.target.value })}>
            <option value="">الفصل</option>
            {pickedOffering?.terms.map((t) => <option key={t.id} value={t.id}>{t.label_ar}</option>)}
          </select>
          <button className="btn btn-primary" type="submit" disabled={busy}>تسجيل</button>
        </form>
      </section>
    </div>
  );
}
