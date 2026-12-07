"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { getToken } from "@/lib/api";

/** Client-side guard: FastAPI still authorizes every request server-side. */
export function Guard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setReady(true);
  }, [router]);

  if (!ready) {
    return (
      <div className="center-page">
        <p className="meta">جارٍ التحقق من الجلسة…</p>
      </div>
    );
  }

  return <>{children}</>;
}
