"use client";

import { createClient, type SupabaseClient } from "@supabase/supabase-js";

import { API_BASE_URL, clearToken, setToken } from "./api";

export const AUTH_MODE = process.env.NEXT_PUBLIC_AUTH_MODE ?? "dev";

let supabase: SupabaseClient | null = null;

function supabaseClient(): SupabaseClient {
  if (supabase) return supabase;
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) {
    throw new Error(
      "NEXT_PUBLIC_SUPABASE_URL و NEXT_PUBLIC_SUPABASE_ANON_KEY مطلوبان عند AUTH_MODE=supabase",
    );
  }
  supabase = createClient(url, key);
  return supabase;
}

export async function signIn(email: string, password?: string): Promise<void> {
  if (AUTH_MODE === "supabase") {
    const client = supabaseClient();
    const { data, error } = await client.auth.signInWithPassword({
      email,
      password: password ?? "",
    });
    if (error || !data.session) {
      throw new Error("بيانات الدخول غير صحيحة.");
    }
    // Supabase JS is used for authentication ONLY; all data goes to FastAPI.
    setToken(data.session.access_token);
    return;
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/dev/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  }).catch(() => {
    throw new Error(
      `تعذّر الاتصال بالخادم (${API_BASE_URL}). تأكد من تشغيل الـ backend ثم أعد المحاولة.`,
    );
  });
  if (!response.ok) {
    throw new Error("تعذّر تسجيل الدخول التطويري.");
  }
  const body = (await response.json()) as { access_token: string };
  setToken(body.access_token);
}

export async function signOut(): Promise<void> {
  if (AUTH_MODE === "supabase") {
    await supabaseClient().auth.signOut().catch(() => undefined);
  }
  clearToken();
}
