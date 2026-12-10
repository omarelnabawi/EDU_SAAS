"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Messages, useAdminAction } from "@/components/AdminForm";
import { VERSION_STATUS_LABEL, adminApi } from "@/lib/admin-api";
import type { AcademicYear, Country, Curriculum, CurriculumVersion } from "@/lib/admin-types";

type Pending = { id: string; action: "activate" | "archive" } | null;

export default function StructurePage() {
  const [countries, setCountries] = useState<Country[]>([]);
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [versions, setVersions] = useState<Record<string, CurriculumVersion[]>>({});
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [country, setCountry] = useState({ code: "", name_ar: "" });
  const [curriculum, setCurriculum] = useState({ country_id: "", name_ar: "" });
  const [newVersion, setNewVersion] = useState<Record<string, string>>({});
  const [copyForm, setCopyForm] = useState<{ id: string; label: string; year: string } | null>(null);
  const [pending, setPending] = useState<Pending>(null);

  const load = useCallback(async () => {
    const [c, cu, y] = await Promise.all([adminApi.countries(), adminApi.curricula(), adminApi.years()]);
    setCountries(c.items);
    setCurricula(cu.items);
    setYears(y.items);
    const entries = await Promise.all(
      cu.items.map(async (item) => [item.id, (await adminApi.versions(item.id)).items] as const),
    );
    setVersions(Object.fromEntries(entries));
  }, []);
  const { busy, error, notice, run } = useAdminAction(load);

  useEffect(() => {
    void load();
  }, [load]);

  const countryName = (id: string) => countries.find((c) => c.id === id)?.name_ar ?? "";

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.5rem" }}>المناهج ونسخها</h1>
      <p className="meta">
        الهيكل يُعدَّل فقط في نسخة «مسودة». بعد التفعيل تُصبح النسخة للقراءة فقط، ولعمل تغيير انسخها إلى
        مسودة جديدة.
      </p>
      <Messages error={error} notice={notice} />

      {curricula.map((item) => (
        <section className="card stack" key={item.id}>
          <div className="row" style={{ justifyContent: "space-between" }}>
            <h2>{item.name_ar}</h2>
            <span className="chip">{countryName(item.country_id)}</span>
          </div>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>النسخة</th>
                  <th>الحالة</th>
                  <th aria-label="إجراءات" />
                </tr>
              </thead>
              <tbody>
                {(versions[item.id] ?? []).map((version) => {
                  const status = VERSION_STATUS_LABEL[version.status];
                  return (
                    <tr key={version.id}>
                      <td>{version.version_label}</td>
                      <td>
                        <span className={`badge ${status.tone}`}>{status.text}</span>
                      </td>
                      <td>
                        <div className="row" style={{ gap: "0.4rem", flexWrap: "wrap" }}>
                          <Link className="btn btn-ghost" href={`/admin/versions/${version.id}`}>
                            {version.status === "draft" ? "تعديل الهيكل" : "عرض الهيكل"}
                          </Link>
                          <button className="btn btn-ghost" type="button"
                            onClick={() => setCopyForm({ id: version.id, label: `${version.version_label}-نسخة`, year: "" })}>
                            نسخ
                          </button>
                          {version.status !== "archived" ? (
                            pending?.id === version.id ? (
                              <>
                                <button className="btn btn-gold" type="button" disabled={busy}
                                  onClick={() =>
                                    run(
                                      () => (pending.action === "activate" ? adminApi.activate(version.id) : adminApi.archive(version.id)),
                                      pending.action === "activate" ? "تم تفعيل النسخة." : "تمت أرشفة النسخة.",
                                    ).then(() => setPending(null))
                                  }>
                                  تأكيد {pending.action === "activate" ? "التفعيل" : "الأرشفة"}
                                </button>
                                <button className="btn btn-ghost" type="button" onClick={() => setPending(null)}>
                                  إلغاء
                                </button>
                              </>
                            ) : (
                              <button className="btn btn-ghost" type="button"
                                onClick={() => setPending({ id: version.id, action: version.status === "draft" ? "activate" : "archive" })}>
                                {version.status === "draft" ? "تفعيل" : "أرشفة"}
                              </button>
                            )
                          ) : null}
                        </div>
                        {copyForm?.id === version.id ? (
                          <form className="row" style={{ gap: "0.4rem", marginTop: "0.5rem", flexWrap: "wrap" }}
                            onSubmit={(e) => {
                              e.preventDefault();
                              void run(() => adminApi.copyVersion(version.id, copyForm.label, copyForm.year), "تم إنشاء مسودة جديدة من النسخة.").then(
                                (ok) => ok && setCopyForm(null),
                              );
                            }}>
                            <input aria-label="اسم النسخة الجديدة" value={copyForm.label} required
                              onChange={(e) => setCopyForm({ ...copyForm, label: e.target.value })} />
                            <select aria-label="العام الدراسي للنسخة" value={copyForm.year}
                              onChange={(e) => setCopyForm({ ...copyForm, year: e.target.value })}>
                              <option value="">نفس الأعوام</option>
                              {years.map((y) => (
                                <option key={y.id} value={y.id}>{y.label}</option>
                              ))}
                            </select>
                            <button className="btn btn-primary" type="submit" disabled={busy}>إنشاء النسخة</button>
                            <button className="btn btn-ghost" type="button" onClick={() => setCopyForm(null)}>إلغاء</button>
                          </form>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <form className="row" style={{ gap: "0.5rem" }}
            onSubmit={(e) => {
              e.preventDefault();
              void run(() => adminApi.createVersion(item.id, newVersion[item.id] ?? ""), "تم إنشاء نسخة مسودة.").then(
                (ok) => ok && setNewVersion({ ...newVersion, [item.id]: "" }),
              );
            }}>
            <input aria-label="اسم نسخة جديدة" placeholder="مثال: 2027/2028" required
              value={newVersion[item.id] ?? ""}
              onChange={(e) => setNewVersion({ ...newVersion, [item.id]: e.target.value })} />
            <button className="btn btn-primary" type="submit" disabled={busy}>نسخة مسودة جديدة</button>
          </form>
        </section>
      ))}

      <section className="card stack">
        <h2>إضافة منهج</h2>
        <form className="row" style={{ gap: "0.5rem", flexWrap: "wrap" }}
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => adminApi.createCurriculum(curriculum.country_id, curriculum.name_ar), "تمت إضافة المنهج.").then(
              (ok) => ok && setCurriculum({ country_id: "", name_ar: "" }),
            );
          }}>
          <select aria-label="الدولة" required value={curriculum.country_id}
            onChange={(e) => setCurriculum({ ...curriculum, country_id: e.target.value })}>
            <option value="">اختر الدولة</option>
            {countries.map((c) => (
              <option key={c.id} value={c.id}>{c.name_ar}</option>
            ))}
          </select>
          <input aria-label="اسم المنهج" placeholder="اسم المنهج" required value={curriculum.name_ar}
            onChange={(e) => setCurriculum({ ...curriculum, name_ar: e.target.value })} />
          <button className="btn btn-primary" type="submit" disabled={busy}>إضافة</button>
        </form>
        <h2 style={{ marginTop: "0.75rem" }}>إضافة دولة</h2>
        <form className="row" style={{ gap: "0.5rem", flexWrap: "wrap" }}
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => adminApi.createCountry(country.code, country.name_ar), "تمت إضافة الدولة.").then(
              (ok) => ok && setCountry({ code: "", name_ar: "" }),
            );
          }}>
          <input aria-label="اسم الدولة" placeholder="السعودية" required value={country.name_ar}
            onChange={(e) => setCountry({ ...country, name_ar: e.target.value })} />
          <input aria-label="رمز الدولة" dir="ltr" placeholder="SA" required style={{ width: 90 }}
            value={country.code} onChange={(e) => setCountry({ ...country, code: e.target.value })} />
          <button className="btn btn-primary" type="submit" disabled={busy}>إضافة</button>
        </form>
      </section>
    </div>
  );
}
