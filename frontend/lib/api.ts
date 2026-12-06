"use client";
import { useCallback, useEffect, useRef, useState } from "react";

// Empty means same origin: on Vercel (and under `vercel dev`) /api/* is routed to the backend service.
// Set NEXT_PUBLIC_API_URL only when the API runs elsewhere, e.g. uvicorn on :8000 with `npm run dev`.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) {
    super(message);
  }
}

/** Fired when the API says a Zerodha session is required; the shell shows the sign-in screen. */
export const AUTH_EVENT = "stockmind:auth-required";

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include", // session cookie is HttpOnly; the browser never sees broker tokens
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch {
    throw new ApiError(0, "Could not reach the API. Check your connection, or whether the backend is deployed.");
  }
  if (!res.ok) {
    // HTTP/2 has no status text, and platform error pages are not JSON: always keep the status code.
    let msg = res.statusText || "";
    let code: string | undefined;
    try {
      const j = await res.json();
      code = j.code;
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {}
    if (!msg) msg = res.status >= 500 ? `The API failed (HTTP ${res.status}). The backend may not have started; check its deployment logs.` : `HTTP ${res.status}`;
    if (res.status === 401 && code === "auth_required" && typeof window !== "undefined") window.dispatchEvent(new Event(AUTH_EVENT));
    throw new ApiError(res.status, msg, code);
  }
  return res.json();
}

export function invalidate(prefix: string) {
  for (const k of Array.from(cache.keys())) if (k.startsWith(prefix)) cache.delete(k);
}

const cache = new Map<string, unknown>();

/** Tiny SWR-style hook: cached, refetchable, cancels stale responses. */
export function useApi<T = any>(path: string | null) {
  const [data, setData] = useState<T | undefined>(path ? (cache.get(path) as T | undefined) : undefined);
  const [error, setError] = useState<Error | null>(null);
  const [loading, setLoading] = useState<boolean>(!!path && !cache.has(path));
  const seq = useRef(0);

  const load = useCallback(async () => {
    if (!path) return;
    const id = ++seq.current;
    setLoading(true);
    try {
      const d = await api<T>(path);
      cache.set(path, d);
      if (id === seq.current) {
        setData(d);
        setError(null);
      }
    } catch (e) {
      if (id === seq.current) setError(e as Error);
    } finally {
      if (id === seq.current) setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    if (path && cache.has(path)) setData(cache.get(path) as T);
    load();
  }, [path, load]);

  return { data, error, loading, reload: load };
}

export function qs(params: Record<string, string | number | undefined | null | (string | number)[]>) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => u.append(k, String(x)));
    else u.set(k, String(v));
  }
  const s = u.toString();
  return s ? `?${s}` : "";
}
