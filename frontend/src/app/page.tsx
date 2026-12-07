"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { getToken } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    router.replace(getToken() ? "/lessons" : "/login");
  }, [router]);

  return (
    <main className="center-page">
      <p className="meta">جارٍ التحويل…</p>
    </main>
  );
}
