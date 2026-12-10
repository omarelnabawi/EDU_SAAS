"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { adminApi } from "@/lib/admin-api";
import type { StudentRow } from "@/lib/admin-types";

export default function StudentsPage() {
  const [query, setQuery] = useState("");
  const [rows, setRows] = useState<StudentRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const search = useCallback(async (q: string) => {
    try {
      setRows((await adminApi.students(q)).items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذّر البحث.");
    }
  }, []);

  useEffect(() => {
    void search("");
  }, [search]);

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.5rem" }}>الطلاب والتسجيل</h1>
      <p className="meta">البحث يعرض بيانات التعريف فقط، ولا يعرض محادثات الطلاب.</p>
      <form className="row" style={{ gap: "0.5rem" }}
        onSubmit={(e) => {
          e.preventDefault();
          void search(query);
        }}>
        <input aria-label="بحث" placeholder="ابحث بالبريد أو الاسم" value={query}
          onChange={(e) => setQuery(e.target.value)} style={{ flex: 1 }} />
        <button className="btn btn-primary" type="submit">بحث</button>
      </form>
      {error ? <p className="alert alert-error" role="alert">{error}</p> : null}
      <div className="card table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>البريد الإلكتروني</th>
              <th>الاسم</th>
              <th aria-label="إجراءات" />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td dir="ltr" style={{ textAlign: "start" }}>{row.email ?? "—"}</td>
                <td>{row.display_name ?? "—"}</td>
                <td>
                  <Link className="btn btn-ghost" href={`/admin/students/${row.id}`}>التسجيلات</Link>
                </td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr>
                <td colSpan={3} className="meta">لا يوجد طلاب مطابقون.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
