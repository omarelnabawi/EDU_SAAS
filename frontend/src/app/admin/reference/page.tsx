"use client";

import { useCallback, useEffect, useState } from "react";

import { Messages, useAdminAction } from "@/components/AdminForm";
import { adminApi } from "@/lib/admin-api";
import type { AcademicYear, Grade, SubjectRef } from "@/lib/admin-types";

export default function ReferencePage() {
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [grades, setGrades] = useState<Grade[]>([]);
  const [subjects, setSubjects] = useState<SubjectRef[]>([]);
  const [year, setYear] = useState({ label: "", starts_on: "", ends_on: "" });
  const [grade, setGrade] = useState({ label: "", sort_order: 7 });
  const [subject, setSubject] = useState({ code: "", label: "" });

  const load = useCallback(async () => {
    const [y, g, s] = await Promise.all([adminApi.years(), adminApi.grades(), adminApi.subjects()]);
    setYears(y.items);
    setGrades(g.items);
    setSubjects(s.items);
  }, []);
  const { busy, error, notice, run } = useAdminAction(load);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.5rem" }}>الأعوام والصفوف والمواد</h1>
      <Messages error={error} notice={notice} />

      <section className="card stack">
        <h2>الأعوام الدراسية</h2>
        <p className="meta">عام واحد فقط يكون «الحالي»، وهو الذي يرى الطلاب دروسه.</p>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>العام</th>
                <th>من</th>
                <th>إلى</th>
                <th>الحالة</th>
                <th aria-label="إجراءات" />
              </tr>
            </thead>
            <tbody>
              {years.map((row) => (
                <tr key={row.id}>
                  <td>{row.label}</td>
                  <td className="meta">{row.starts_on}</td>
                  <td className="meta">{row.ends_on}</td>
                  <td>{row.is_current ? <span className="badge badge-sourced">الحالي</span> : null}</td>
                  <td>
                    {!row.is_current ? (
                      <button className="btn btn-ghost" type="button" disabled={busy}
                        onClick={() => run(() => adminApi.makeCurrent(row.id), `أصبح ${row.label} العام الحالي.`)}>
                        اجعله الحالي
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <form className="row" style={{ flexWrap: "wrap", gap: "0.5rem" }}
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => adminApi.createYear(year.label, year.starts_on, year.ends_on), "تمت إضافة العام.").then(
              (ok) => ok && setYear({ label: "", starts_on: "", ends_on: "" }),
            );
          }}>
          <input aria-label="اسم العام" placeholder="2027/2028" value={year.label} required
            onChange={(e) => setYear({ ...year, label: e.target.value })} />
          <label className="meta">من <input type="date" required value={year.starts_on}
            onChange={(e) => setYear({ ...year, starts_on: e.target.value })} /></label>
          <label className="meta">إلى <input type="date" required value={year.ends_on}
            onChange={(e) => setYear({ ...year, ends_on: e.target.value })} /></label>
          <button className="btn btn-primary" type="submit" disabled={busy}>إضافة عام</button>
        </form>
      </section>

      <section className="card stack">
        <h2>الصفوف</h2>
        <p className="meta">{grades.map((g) => g.label).join(" · ") || "لا توجد صفوف."}</p>
        <form className="row" style={{ flexWrap: "wrap", gap: "0.5rem" }}
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => adminApi.createGrade(grade.label, grade.sort_order), "تمت إضافة الصف.").then(
              (ok) => ok && setGrade({ label: "", sort_order: 7 }),
            );
          }}>
          <input aria-label="اسم الصف" placeholder="الصف الأول الإعدادي" value={grade.label} required
            onChange={(e) => setGrade({ ...grade, label: e.target.value })} />
          <input aria-label="الترتيب" type="number" style={{ width: 90 }} value={grade.sort_order}
            onChange={(e) => setGrade({ ...grade, sort_order: Number(e.target.value) })} />
          <button className="btn btn-primary" type="submit" disabled={busy}>إضافة صف</button>
        </form>
      </section>

      <section className="card stack">
        <h2>المواد (عامة لكل المناهج)</h2>
        <p className="meta">{subjects.map((s) => s.label).join(" · ") || "لا توجد مواد."}</p>
        <form className="row" style={{ flexWrap: "wrap", gap: "0.5rem" }}
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => adminApi.createSubject(subject.code, subject.label), "تمت إضافة المادة.").then(
              (ok) => ok && setSubject({ code: "", label: "" }),
            );
          }}>
          <input aria-label="اسم المادة" placeholder="الرياضيات" value={subject.label} required
            onChange={(e) => setSubject({ ...subject, label: e.target.value })} />
          <input aria-label="رمز المادة" dir="ltr" placeholder="math" value={subject.code} required
            onChange={(e) => setSubject({ ...subject, code: e.target.value })} />
          <button className="btn btn-primary" type="submit" disabled={busy}>إضافة مادة</button>
        </form>
      </section>
    </div>
  );
}
