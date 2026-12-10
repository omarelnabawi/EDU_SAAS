"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { AdminGuard, useAdmin } from "@/components/AdminGuard";
import { signOut } from "@/lib/auth";

const NAV = [
  { href: "/admin", label: "نظرة عامة" },
  { href: "/admin/students", label: "الطلاب والتسجيل" },
  { href: "/admin/transfers", label: "طلبات النقل" },
  { href: "/admin/structure", label: "المناهج ونسخها" },
  { href: "/admin/reference", label: "الأعوام والصفوف والمواد" },
  { href: "/admin/admins", label: "المسؤولون" },
  { href: "/admin/audit", label: "سجل العمليات" },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/admin") return pathname === "/admin";
  return pathname === href || pathname.startsWith(`${href}/`) ||
    (href === "/admin/structure" && pathname.startsWith("/admin/versions"));
}

function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const admin = useAdmin();

  async function handleSignOut() {
    await signOut();
    router.replace("/login");
  }

  return (
    <div className="admin-shell" dir="rtl" lang="ar">
      <aside className="admin-sidebar">
        <div className="brand" style={{ marginBottom: "1rem" }}>
          <span className="brand-mark" aria-hidden>
            ع
          </span>
          <span>
            لوحة الإدارة
            <span className="meta" style={{ display: "block", fontWeight: 400, fontSize: "0.75rem" }}>
              {admin?.email}
            </span>
          </span>
        </div>
        <nav className="admin-nav" aria-label="أقسام الإدارة">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={isActive(pathname, item.href) ? "active" : undefined}
              aria-current={isActive(pathname, item.href) ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <button className="btn btn-ghost" type="button" onClick={handleSignOut} style={{ marginTop: "auto" }}>
          خروج
        </button>
      </aside>
      <main className="admin-main">{children}</main>
    </div>
  );
}

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <AdminGuard>
      <AdminShell>{children}</AdminShell>
    </AdminGuard>
  );
}
