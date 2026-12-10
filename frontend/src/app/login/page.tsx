"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Header } from "@/components/Header";
import { api } from "@/lib/api";
import { adminApi } from "@/lib/admin-api";
import { AUTH_MODE, signIn } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("student@example.com");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(email, password);
      // Admins go to the admin panel (002); the server decides who is an admin.
      const isAdmin = await adminApi
        .me()
        .then(() => true)
        .catch(() => false);
      if (isAdmin) {
        router.replace("/admin");
        return;
      }
      // A dev account needs an enrollment; the API reports it clearly if missing.
      try {
        await api.get("/api/v1/me/context");
      } catch (contextError) {
        const code = (contextError as { code?: string }).code;
        if (code !== "no_eligible_enrollment") throw contextError;
      }
      router.replace("/lessons");
    } catch (loginError) {
      setError(loginError instanceof Error ? loginError.message : "تعذّر تسجيل الدخول.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Header />
      <main className="container">
        <div className="hero" style={{ textAlign: "center" }}>
          <span className="hero-badge">المرحلة الإعدادية · الدراسات الاجتماعية</span>
          <h1>تعلّم بالحوار، لا بالحفظ</h1>
          <p style={{ margin: "0 auto", textAlign: "center" }}>
            اقرأ الدرس المعتمد، ثم اسأل مُعلّمك الذكي عن أي تفصيل فيه. الإجابات مقيّدة
            بمحتوى الدرس، وإذا سألت عن شيء خارجه سيقول لك بصراحة إنه خارج الدرس.
          </p>
        </div>

        <div className="center-page" style={{ minHeight: "auto", paddingBottom: "3rem" }}>
          <form className="card auth-card" onSubmit={handleSubmit}>
            <h2>تسجيل الدخول</h2>
            <p className="meta">
              {AUTH_MODE === "dev"
                ? "وضع تجريبي: سجّل بالبريد فقط، ويكفيك الحساب التجريبي."
                : "سجّل بحسابك في المنصة."}
            </p>

            <div className="field">
              <label htmlFor="email">البريد الإلكتروني</label>
              <input
                id="email"
                type="email"
                dir="ltr"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </div>

            {AUTH_MODE === "supabase" ? (
              <div className="field">
                <label htmlFor="password">كلمة المرور</label>
                <input
                  id="password"
                  type="password"
                  dir="ltr"
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </div>
            ) : null}

            {error ? (
              <p className="alert alert-error" role="alert">
                {error}
              </p>
            ) : null}

            <button className="btn btn-primary" type="submit" disabled={busy} style={{ width: "100%" }}>
              {busy ? <span className="spinner" /> : null}
              {busy ? "جارٍ الدخول…" : "دخول"}
            </button>

            <p className="meta" style={{ marginTop: "1rem", marginBottom: 0 }}>
              الحساب التجريبي الجاهز: <code dir="ltr">student@example.com</code>
            </p>
          </form>
        </div>
      </main>
      <footer className="footer">نسخة تجريبية — المحتوى مخصص للعرض والمراجعة.</footer>
    </>
  );
}
