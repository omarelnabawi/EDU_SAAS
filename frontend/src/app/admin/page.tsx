"use client";

import Link from "next/link";

import { useAdmin } from "@/components/AdminGuard";

export default function AdminHome() {
  const admin = useAdmin();
  return (
    <div className="stack">
      <div>
        <h1 style={{ fontSize: "1.5rem", marginBottom: "0.35rem" }}>أهلًا بك في لوحة الإدارة</h1>
        <p className="meta">مسجّل الدخول كمسؤول: {admin?.email}</p>
      </div>
      <div className="grid">
        <article className="card stack">
          <h2>المسؤولون</h2>
          <p className="meta">امنح صلاحية الإدارة لمستخدم آخر أو اسحبها. لا يمكن سحب صلاحية آخر مسؤول.</p>
          <Link className="btn btn-primary" href="/admin/admins">
            إدارة المسؤولين
          </Link>
        </article>
        <article className="card stack">
          <h2>سجل العمليات</h2>
          <p className="meta">كل تغيير يقوم به مسؤول يُسجَّل هنا، ولا يمكن تعديله أو حذفه.</p>
          <Link className="btn btn-primary" href="/admin/audit">
            عرض السجل
          </Link>
        </article>
      </div>
      <p className="alert alert-info">
        لوحة الإدارة لا تعرض محادثات الطلاب أو ملخصاتها أو ملفاتهم التعليمية، حفاظًا على خصوصيتهم.
      </p>
    </div>
  );
}
