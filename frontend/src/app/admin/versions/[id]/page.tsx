"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { Messages, useAdminAction } from "@/components/AdminForm";
import { VERSION_STATUS_LABEL, adminApi } from "@/lib/admin-api";
import type {
  AcademicYear,
  Grade,
  SubjectRef,
  TreeLesson,
  TreeSubject,
  TreeUnit,
  VersionTree,
} from "@/lib/admin-types";

const KIND_LABEL: Record<string, string> = {
  required: "مطلوب",
  recommended: "مُوصى به",
  related: "مرتبط",
};

function InlineForm({
  label,
  disabled,
  onSubmit,
  children,
}: {
  label: string;
  disabled: boolean;
  onSubmit: () => Promise<boolean>;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <button className="btn btn-ghost" type="button" onClick={() => setOpen(true)} style={{ fontSize: "0.85rem" }}>
        + {label}
      </button>
    );
  }
  return (
    <form
      className="row inline-form"
      onSubmit={async (event) => {
        event.preventDefault();
        if (await onSubmit()) setOpen(false);
      }}
    >
      {children}
      <button className="btn btn-primary" type="submit" disabled={disabled}>
        حفظ
      </button>
      <button className="btn btn-ghost" type="button" onClick={() => setOpen(false)}>
        إلغاء
      </button>
    </form>
  );
}

export default function VersionPage() {
  const { id } = useParams<{ id: string }>();
  const [tree, setTree] = useState<VersionTree | null>(null);
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [grades, setGrades] = useState<Grade[]>([]);
  const [subjects, setSubjects] = useState<SubjectRef[]>([]);
  const [form, setForm] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    const [t, y, g, s] = await Promise.all([
      adminApi.tree(id),
      adminApi.years(),
      adminApi.grades(),
      adminApi.subjects(),
    ]);
    setTree(t);
    setYears(y.items);
    setGrades(g.items);
    setSubjects(s.items);
  }, [id]);
  const { busy, error, notice, run } = useAdminAction(load);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  const lessons = useMemo(() => {
    const all: (TreeLesson & { path: string })[] = [];
    tree?.offerings.forEach((o) =>
      o.terms.forEach((t) =>
        t.subjects.forEach((s) =>
          s.units.forEach((u) => u.lessons.forEach((l) => all.push({ ...l, path: `${s.label} / ${u.title_ar}` }))),
        ),
      ),
    );
    return all;
  }, [tree]);

  if (!tree) {
    return <p className="meta">جارٍ تحميل الهيكل…</p>;
  }

  const editable = tree.version.status === "draft";
  const status = VERSION_STATUS_LABEL[tree.version.status];
  const field = (key: string) => form[key] ?? "";
  const set = (key: string) => (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [key]: event.target.value });
  const lessonTitle = (lessonId: string) => lessons.find((l) => l.id === lessonId)?.title ?? lessonId;

  async function move(unit: TreeUnit, index: number, delta: number) {
    const ids = unit.lessons.map((l) => l.id);
    const target = index + delta;
    if (target < 0 || target >= ids.length) return;
    [ids[index], ids[target]] = [ids[target], ids[index]];
    await run(() => adminApi.lessonOrder(unit.id, ids), "تم تغيير الترتيب.");
  }

  async function moveUnit(subject: TreeSubject, index: number, delta: number) {
    const ids = subject.units.map((u) => u.id);
    const target = index + delta;
    if (target < 0 || target >= ids.length) return;
    [ids[index], ids[target]] = [ids[target], ids[index]];
    await run(() => adminApi.unitOrder(subject.id, ids), "تم تغيير ترتيب الوحدات.");
  }

  return (
    <div className="stack">
      <Link className="btn btn-ghost" href="/admin/structure" style={{ alignSelf: "flex-start" }}>
        → العودة إلى المناهج
      </Link>
      <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
        <h1 style={{ fontSize: "1.5rem" }}>النسخة: {tree.version.version_label}</h1>
        <span className={`badge ${status.tone}`}>{status.text}</span>
      </div>
      {!editable ? (
        <p className="alert alert-info">
          هذه النسخة {status.text} ولذلك للقراءة فقط. لتعديل الهيكل انسخها إلى مسودة جديدة من صفحة المناهج.
        </p>
      ) : null}
      <Messages error={error} notice={notice} />

      {tree.offerings.length === 0 ? <p className="meta">لا توجد عروض دراسية بعد.</p> : null}

      {tree.offerings.map((offering) => (
        <section className="card stack" key={offering.id}>
          <h2>
            {offering.grade_label} · {offering.academic_year_label}
          </h2>
          {offering.terms.map((term) => (
            <div className="tree-level" key={term.id}>
              <h3>
                {term.label_ar} <span className="meta">({term.starts_on} ← {term.ends_on})</span>
              </h3>
              {term.subjects.map((subject) => (
                <div className="tree-level" key={subject.id}>
                  <h4>📘 {subject.label}</h4>
                  {subject.units.map((unit, unitIndex) => (
                    <div className="tree-level" key={unit.id}>
                      <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                        <strong>{unit.title_ar}</strong>
                        {editable ? (
                          <span className="row" style={{ gap: "0.25rem" }}>
                            <button className="btn btn-ghost" type="button" aria-label="الوحدة لأعلى"
                              disabled={busy || unitIndex === 0} onClick={() => moveUnit(subject, unitIndex, -1)}>↑</button>
                            <button className="btn btn-ghost" type="button" aria-label="الوحدة لأسفل"
                              disabled={busy || unitIndex === subject.units.length - 1}
                              onClick={() => moveUnit(subject, unitIndex, 1)}>↓</button>
                            {unit.lessons.length === 0 ? (
                              <button className="btn btn-ghost" type="button" disabled={busy}
                                onClick={() => run(() => adminApi.deleteUnit(unit.id), "تم حذف الوحدة.")}>
                                حذف الوحدة
                              </button>
                            ) : null}
                          </span>
                        ) : null}
                      </div>
                      <ol className="lesson-list">
                        {unit.lessons.map((lesson, index) => (
                          <li key={lesson.id}>
                            <span>
                              {lesson.title} <span className="meta" dir="ltr">({lesson.slug})</span>
                            </span>
                            {editable ? (
                              <span className="row" style={{ gap: "0.25rem" }}>
                                <button className="btn btn-ghost" type="button" aria-label="لأعلى" disabled={busy || index === 0}
                                  onClick={() => move(unit, index, -1)}>↑</button>
                                <button className="btn btn-ghost" type="button" aria-label="لأسفل"
                                  disabled={busy || index === unit.lessons.length - 1} onClick={() => move(unit, index, 1)}>↓</button>
                                <button className="btn btn-ghost" type="button" disabled={busy}
                                  onClick={() => run(() => adminApi.deleteLesson(lesson.id), "تم حذف الدرس.")}>حذف</button>
                              </span>
                            ) : null}
                          </li>
                        ))}
                      </ol>
                      {editable ? (
                        <InlineForm label="درس" disabled={busy}
                          onSubmit={() => run(() => adminApi.addLesson(unit.id, field(`lt-${unit.id}`), field(`ls-${unit.id}`),
                            unit.lessons.length + 1), "تمت إضافة الدرس.")}>
                          <input aria-label="عنوان الدرس" placeholder="عنوان الدرس" required value={field(`lt-${unit.id}`)} onChange={set(`lt-${unit.id}`)} />
                          <input aria-label="المعرّف اللاتيني" dir="ltr" placeholder="lesson-slug" required pattern="[a-z0-9][a-z0-9\-]*"
                            value={field(`ls-${unit.id}`)} onChange={set(`ls-${unit.id}`)} />
                        </InlineForm>
                      ) : null}
                    </div>
                  ))}
                  {editable ? (
                    <InlineForm label="وحدة" disabled={busy}
                      onSubmit={() => run(() => adminApi.addUnit(subject.id, field(`u-${subject.id}`), subject.units.length + 1), "تمت إضافة الوحدة.")}>
                      <input aria-label="عنوان الوحدة" placeholder="عنوان الوحدة" required value={field(`u-${subject.id}`)} onChange={set(`u-${subject.id}`)} />
                    </InlineForm>
                  ) : null}
                </div>
              ))}
              {editable ? (
                <InlineForm label="مادة لهذا الفصل" disabled={busy}
                  onSubmit={() => run(() => adminApi.addSubject(term.id, field(`s-${term.id}`), term.subjects.length + 1), "تم ربط المادة بالفصل.")}>
                  <select aria-label="المادة" required value={field(`s-${term.id}`)} onChange={set(`s-${term.id}`)}>
                    <option value="">اختر المادة</option>
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>{s.label}</option>
                    ))}
                  </select>
                </InlineForm>
              ) : null}
            </div>
          ))}
          {editable ? (
            <InlineForm label="فصل دراسي" disabled={busy}
              onSubmit={() => run(() => adminApi.addTerm(offering.id, {
                label_ar: field(`tl-${offering.id}`), sequence: offering.terms.length + 1,
                starts_on: field(`ts-${offering.id}`), ends_on: field(`te-${offering.id}`),
              }), "تمت إضافة الفصل الدراسي.")}>
              <input aria-label="اسم الفصل" placeholder="الفصل الدراسي الثاني" required value={field(`tl-${offering.id}`)} onChange={set(`tl-${offering.id}`)} />
              <input aria-label="بداية الفصل" type="date" required value={field(`ts-${offering.id}`)} onChange={set(`ts-${offering.id}`)} />
              <input aria-label="نهاية الفصل" type="date" required value={field(`te-${offering.id}`)} onChange={set(`te-${offering.id}`)} />
            </InlineForm>
          ) : null}
        </section>
      ))}

      {editable ? (
        <section className="card stack">
          <h2>إضافة عرض دراسي (عام + صف)</h2>
          <InlineForm label="عرض دراسي" disabled={busy}
            onSubmit={() => run(() => adminApi.addOffering(id, field("oy"), field("og")), "تمت إضافة العرض الدراسي.")}>
            <select aria-label="العام" required value={field("oy")} onChange={set("oy")}>
              <option value="">العام</option>
              {years.map((y) => (
                <option key={y.id} value={y.id}>{y.label}</option>
              ))}
            </select>
            <select aria-label="الصف" required value={field("og")} onChange={set("og")}>
              <option value="">الصف</option>
              {grades.map((g) => (
                <option key={g.id} value={g.id}>{g.label}</option>
              ))}
            </select>
          </InlineForm>
        </section>
      ) : null}

      <section className="card stack">
        <h2>المتطلبات السابقة</h2>
        <p className="meta">لا يُسمح بحلقات (درس يعتمد على نفسه بشكل غير مباشر).</p>
        <ul className="lesson-list">
          {tree.prerequisites.map((p) => (
            <li key={p.id}>
              <span>
                «{lessonTitle(p.lesson_id)}» يتطلب «{lessonTitle(p.prerequisite_lesson_id)}»{" "}
                <span className="chip">{KIND_LABEL[p.kind] ?? p.kind}</span>
              </span>
              {editable ? (
                <button className="btn btn-ghost" type="button" disabled={busy}
                  onClick={() => run(() => adminApi.removePrerequisite(p.id), "تم حذف المتطلب.")}>حذف</button>
              ) : null}
            </li>
          ))}
          {tree.prerequisites.length === 0 ? <li className="meta">لا توجد متطلبات.</li> : null}
        </ul>
        {editable && lessons.length > 1 ? (
          <InlineForm label="متطلب سابق" disabled={busy}
            onSubmit={() => run(() => adminApi.addPrerequisite(field("pl"), field("pp"), field("pk") || "required"), "تمت إضافة المتطلب.")}>
            <select aria-label="الدرس" required value={field("pl")} onChange={set("pl")}>
              <option value="">الدرس</option>
              {lessons.map((l) => (
                <option key={l.id} value={l.id}>{l.title}</option>
              ))}
            </select>
            <span className="meta">يتطلب</span>
            <select aria-label="الدرس السابق" required value={field("pp")} onChange={set("pp")}>
              <option value="">الدرس السابق</option>
              {lessons.map((l) => (
                <option key={l.id} value={l.id}>{l.title}</option>
              ))}
            </select>
            <select aria-label="النوع" value={field("pk")} onChange={set("pk")}>
              {Object.entries(KIND_LABEL).map(([value, text]) => (
                <option key={value} value={value}>{text}</option>
              ))}
            </select>
          </InlineForm>
        ) : null}
      </section>
    </div>
  );
}
