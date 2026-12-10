"use client";

import { useCallback, useEffect, useState } from "react";

import { useAdmin } from "@/components/AdminGuard";
import { adminApi } from "@/lib/admin-api";
import type { AdminUser } from "@/lib/admin-types";
import { formatArabicDate } from "@/lib/format";

export default function AdminsPage() {
  const me = useAdmin();
  const [admins, setAdmins] = useState<AdminUser[]>([]);
  const [userId, setUserId] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setAdmins((await adminApi.admins()).items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذّر تحميل المسؤولين.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function grant(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await adminApi.grant(userId.trim(), email.trim());
      setNotice(`تم منح صلاحية المسؤول إلى ${email.trim()}.`);
      setUserId("");
      setEmail("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذّر منح الصلاحية.");
    } finally {
      setBusy(false);
    }
  }

  async function revoke(target: AdminUser) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await adminApi.revoke(target.user_id);
      setNotice(`تم سحب صلاحية ${target.email}.`);
      setConfirming(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذّر سحب الصلاحية.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.5rem" }}>المسؤولون</h1>
      {notice ? <p className="alert alert-info">{notice}</p> : null}
      {error ? (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      ) : null}

      <div className="card table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>البريد الإلكتروني</th>
              <th>الحالة</th>
              <th>تاريخ المنح</th>
              <th aria-label="إجراءات" />
            </tr>
          </thead>
          <tbody>
            {admins.map((row) => (
              <tr key={row.user_id}>
                <td>
                  {row.email}
                  {row.user_id === me?.user_id ? <span className="chip" style={{ marginInlineStart: 8 }}>أنت</span> : null}
                </td>
                <td>
                  <span className={`badge ${row.is_active ? "badge-sourced" : "badge-declined"}`}>
                    {row.is_active ? "نشط" : "مسحوب"}
                  </span>
                </td>
                <td className="meta">{formatArabicDate(row.granted_at)}</td>
                <td>
                  {row.is_active ? (
                    confirming === row.user_id ? (
                      <span className="row" style={{ gap: "0.4rem" }}>
                        <button className="btn btn-gold" type="button" disabled={busy} onClick={() => revoke(row)}>
                          تأكيد السحب
                        </button>
                        <button className="btn btn-ghost" type="button" onClick={() => setConfirming(null)}>
                          إلغاء
                        </button>
                      </span>
                    ) : (
                      <button className="btn btn-ghost" type="button" onClick={() => setConfirming(row.user_id)}>
                        سحب الصلاحية
                      </button>
                    )
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <form className="card stack" onSubmit={grant}>
        <h2>منح صلاحية مسؤول</h2>
        <p className="meta">
          أدخل معرّف المستخدم من Supabase Auth (Users) وبريده. لا يحصل المستخدم على الصلاحية إلا بعد هذه الخطوة.
        </p>
        <div className="field">
          <label htmlFor="grant-user">معرّف المستخدم (UUID)</label>
          <input id="grant-user" dir="ltr" value={userId} onChange={(e) => setUserId(e.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="grant-email">البريد الإلكتروني</label>
          <input id="grant-email" type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <button className="btn btn-primary" type="submit" disabled={busy}>
          منح الصلاحية
        </button>
      </form>
    </div>
  );
}
