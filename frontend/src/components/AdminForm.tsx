"use client";

import { useState } from "react";

/** Small helper for admin pages: run an action, show the Arabic error or notice. */
export function useAdminAction(reload: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>, success: string): Promise<boolean> {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(success);
      await reload();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذّر تنفيذ العملية.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, notice, run, setError };
}

export function Messages({ error, notice }: { error: string | null; notice: string | null }) {
  return (
    <>
      {notice ? <p className="alert alert-info">{notice}</p> : null}
      {error ? (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      ) : null}
    </>
  );
}
