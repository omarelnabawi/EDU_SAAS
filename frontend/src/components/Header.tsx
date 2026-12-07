"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getToken } from "@/lib/api";
import { signOut } from "@/lib/auth";

export function Header() {
  const router = useRouter();
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setSignedIn(Boolean(getToken()));
  }, []);

  async function handleSignOut() {
    await signOut();
    setSignedIn(false);
    router.replace("/login");
  }

  return (
    <header className="app-header">
      <div className="container inner">
        <Link href="/lessons" className="brand">
          <span className="brand-mark" aria-hidden>
            ع
          </span>
          <span>
            مُعلّم
            <span className="meta" style={{ display: "block", fontWeight: 400, fontSize: "0.75rem" }}>
              تعلّم بالحوار، لا بالحفظ
            </span>
          </span>
        </Link>
        <nav className="nav">
          {signedIn ? (
            <>
              <Link className="btn btn-ghost" href="/lessons">
                الدروس
              </Link>
              <button className="btn btn-ghost" onClick={handleSignOut} type="button">
                خروج
              </button>
            </>
          ) : (
            <Link className="btn btn-primary" href="/login">
              تسجيل الدخول
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
