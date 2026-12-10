import type { ApiErrorBody } from "./types";
import { messageForCode } from "./format";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export const TOKEN_KEY = "edu.token";

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  window.localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(
  path: string,
  options: RequestInit & { retryOnExpiry?: boolean } = {},
): Promise<T> {
  const { retryOnExpiry = true, ...init } = options;
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers }).catch(() => {
    throw new ApiError(
      0,
      "network_error",
      `تعذّر الاتصال بالخادم (${API_BASE_URL}). تأكد من تشغيل الـ backend ثم أعد المحاولة.`,
    );
  });

  if (response.status === 409) {
    const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
    if (body?.error?.code === "session_expired" && retryOnExpiry) {
      // The server already closed the expired session and opened a new one.
      return request<T>(path, { ...options, retryOnExpiry: false });
    }
    throw new ApiError(409, body?.error?.code ?? "conflict", messageForCode(body?.error?.code ?? ""));
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
    const code = body?.error?.code ?? `http_${response.status}`;
    if (response.status === 401 && typeof window !== "undefined" && token) {
      // Expired or invalid token: drop it and send the student back to sign in
      // instead of leaving them on a page full of 401 errors.
      clearToken();
      if (window.location.pathname !== "/login") window.location.assign("/login");
    }
    throw new ApiError(
      response.status,
      code,
      messageForCode(code, body?.error?.message),
    );
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function withBody(method: string, body?: unknown): RequestInit {
  return { method, body: body === undefined ? undefined : JSON.stringify(body) };
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, withBody("POST", body)),
  put: <T>(path: string, body?: unknown) => request<T>(path, withBody("PUT", body)),
  patch: <T>(path: string, body?: unknown) => request<T>(path, withBody("PATCH", body)),
  del: <T>(path: string) => request<T>(path, { method: "DELETE" }),
};
