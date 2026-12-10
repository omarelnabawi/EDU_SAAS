"use client";

import { useCallback, useEffect, useState } from "react";

import { useAdmin } from "@/components/AdminGuard";
import { Messages, useAdminAction } from "@/components/AdminForm";
import { adminApi } from "@/lib/admin-api";
import type { TransferRequest, VersionTree } from "@/lib/admin-types";
import { formatArabicDate } from "@/lib/format";

const STATUS = {
  pending: { text: "معلّق", tone: "badge-generated" },
  approved: { text: "تمت الموافقة", tone: "badge-sourced" },
  rejected: { text: "مرفوض", tone: "badge-declined" },
};

export default function TransfersPage() {
  const me = useAdmin();
  const [rows, setRows] = useState<TransferRequest[]>([]);
  const [trees, setTrees] = useState<Record<string, VersionTree>>({});
  const [decide, setDecide] = useState<{ id: string; mode: "approve" | "reject"; term: string; reason: string } | null>(null);

  const load = useCallback(async () => {
    const items = (await adminApi.transfers()).items;
    setRows(items);
    const ids = [...new Set(items.filter((r) => r.status === "pending").map((r) => r.target_curriculum_version_id))];
    const loaded = await Promise.all(ids.map(async (id) => [id, await adminApi.tree(id)] as const));
    setTrees(Object.fromEntries(loaded));
  }, []);
  const { busy, error, notice, run } = useAdminAction(load);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.5rem" }}>طلبات النقل بين المناهج</h1>
      <p className="meta">
        يقدّم مسؤول الطلب من صفحة الطالب، ويوافق عليه أو يرفضه مسؤول آخر (مبدأ العينين الأربع). عند
        الموافقة يُغلق التسجيل القديم كـ«منقول» ويُفتح التسجيل الجديد في نفس اللحظة.
      </p>
      <Messages error={error} notice={notice} />
      {rows.map((row) => {
        const status = STATUS[row.status];
        const mine = row.submitted_by === me?.user_id;
        const terms = trees[row.target_curriculum_version_id]?.offerings.flatMap((o) =>
          o.terms.map((t) => ({ id: t.id, label: `${o.grade_label} · ${t.label_ar}` })),
        ) ?? [];
        return (
          <section className="card stack" key={row.id}>
            <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
              <strong>طلب بتاريخ {formatArabicDate(row.created_at)}</strong>
              <span className={`badge ${status.tone}`}>{status.text}</span>
            </div>
            <p className="meta">السبب: {row.reason}</p>
            {row.decision_reason ? <p className="meta">قرار المراجِع: {row.decision_reason}</p> : null}
            {row.status === "pending" ? (
              mine ? (
                <p className="alert alert-info">قدّمتَ هذا الطلب بنفسك، لذا يجب أن يراجعه مسؤول آخر.</p>
              ) : decide?.id === row.id ? (
                <form className="row inline-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void run(
                      () => decide.mode === "approve"
                        ? adminApi.approveTransfer(row.id, decide.term, decide.reason)
                        : adminApi.rejectTransfer(row.id, decide.reason),
                      decide.mode === "approve" ? "تم النقل بنجاح." : "تم رفض الطلب.",
                    ).then((ok) => ok && setDecide(null));
                  }}>
                  {decide.mode === "approve" ? (
                    <select aria-label="الفصل في المنهج الجديد" required value={decide.term}
                      onChange={(e) => setDecide({ ...decide, term: e.target.value })}>
                      <option value="">الفصل في المنهج الجديد</option>
                      {terms.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
                    </select>
                  ) : null}
                  <input aria-label="سبب القرار" placeholder={decide.mode === "reject" ? "سبب الرفض (مطلوب)" : "ملاحظة (اختياري)"}
                    required={decide.mode === "reject"} value={decide.reason}
                    onChange={(e) => setDecide({ ...decide, reason: e.target.value })} />
                  <button className="btn btn-gold" type="submit" disabled={busy}>
                    تأكيد {decide.mode === "approve" ? "الموافقة" : "الرفض"}
                  </button>
                  <button className="btn btn-ghost" type="button" onClick={() => setDecide(null)}>إلغاء</button>
                </form>
              ) : (
                <div className="row" style={{ gap: "0.4rem" }}>
                  <button className="btn btn-primary" type="button" onClick={() => setDecide({ id: row.id, mode: "approve", term: "", reason: "" })}>
                    موافقة
                  </button>
                  <button className="btn btn-ghost" type="button" onClick={() => setDecide({ id: row.id, mode: "reject", term: "", reason: "" })}>
                    رفض
                  </button>
                </div>
              )
            ) : null}
          </section>
        );
      })}
      {rows.length === 0 ? <p className="meta">لا توجد طلبات نقل.</p> : null}
    </div>
  );
}
