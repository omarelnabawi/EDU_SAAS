"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";

import { ApiError, getToken } from "@/lib/api";
import { adminApi } from "@/lib/admin-api";
import type { AdminMe } from "@/lib/admin-types";

const AdminContext = createContext<AdminMe | null>(null);

export function useAdmin(): AdminMe | null {
  return useContext(AdminContext);
}

/** UI guard only: every /admin API call is still authorized by FastAPI. */
export function AdminGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [admin, setAdmin] = useState<AdminMe | null>(null);
  const [denied, setDenied] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    adminApi
      .me()
      .then(setAdmin)
      .catch((error: unknown) => {
        setDenied(
          error instanceof ApiError && error.code === "admin_required"
            ? "هذه الصفحة للمسؤولين فقط."
            : error instanceof Error
              ? error.message
              : "تعذّر التحقق من الصلاحية.",
        );
      });
  }, [router]);

  if (denied) {
    return (
      <div className="center-page">
        <div className="card stack" style={{ maxWidth: 420, textAlign: "center" }}>
          <h1 style={{ fontSize: "1.3rem" }}>غير مسموح</h1>
          <p className="meta">{denied}</p>
          <Link className="btn btn-primary" href="/lessons">
            العودة إلى الدروس
          </Link>
        </div>
      </div>
    );
  }
  if (!admin) {
    return (
      <div className="center-page">
        <p className="meta">جارٍ التحقق من صلاحية المسؤول…</p>
      </div>
    );
  }
  return <AdminContext.Provider value={admin}>{children}</AdminContext.Provider>;
}
