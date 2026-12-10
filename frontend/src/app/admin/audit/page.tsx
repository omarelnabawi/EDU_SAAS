"use client";

import { useCallback, useEffect, useState } from "react";

import { adminApi, auditActionLabel } from "@/lib/admin-api";
import type { AuditEntry } from "@/lib/admin-types";
import { formatArabicDate } from "@/lib/format";

export default function AuditPage() {
  const [items, setItems] = useState<AuditEntry[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (next?: string | null) => {
    try {
      const page = await adminApi.audit(next);
      setItems((current) => (next ? [...current, ...page.items] : page.items));
      setCursor(page.next_cursor);
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذّر تحميل السجل.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.5rem" }}>سجل العمليات</h1>
      <p className="meta">سجل للقراءة فقط: لا يمكن لأي مسؤول تعديله أو حذفه.</p>
      {error ? (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      ) : null}
      <div className="card table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>الوقت</th>
              <th>العملية</th>
              <th>العنصر</th>
              <th>التفاصيل</th>
            </tr>
          </thead>
          <tbody>
            {items.map((row) => (
              <tr key={row.id}>
                <td className="meta">{formatArabicDate(row.created_at)}</td>
                <td>{auditActionLabel(row.action)}</td>
                <td className="meta" dir="ltr">
                  {row.entity_type}
                </td>
                <td className="meta" dir="ltr" style={{ fontSize: "0.8rem" }}>
                  {JSON.stringify(row.changes)}
                </td>
              </tr>
            ))}
            {items.length === 0 ? (
              <tr>
                <td colSpan={4} className="meta">
                  لا توجد عمليات بعد.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
      {cursor ? (
        <button className="btn btn-ghost" type="button" onClick={() => load(cursor)}>
          عرض المزيد
        </button>
      ) : null}
    </div>
  );
}
