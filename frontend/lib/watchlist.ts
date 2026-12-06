"use client";
import { useCallback, useEffect, useState } from "react";
import { api, invalidate } from "./api";

let shared: Set<string> | null = null;
const listeners = new Set<(s: Set<string>) => void>();
const emit = () => listeners.forEach((l) => l(new Set(shared || [])));

async function load() {
  try {
    const r = await api<{ items: { symbol: string }[] }>("/api/watchlist");
    shared = new Set(r.items.map((i) => i.symbol));
    emit();
  } catch {}
}

/** Watchlist membership shared across the app, with optimistic updates. */
export function useWatchlist() {
  const [set, setSet] = useState<Set<string>>(new Set(shared || []));
  useEffect(() => {
    listeners.add(setSet);
    if (shared === null) { shared = new Set(); load(); }
    return () => { listeners.delete(setSet); };
  }, []);
  const toggle = useCallback(async (symbol: string) => {
    const s = shared || new Set<string>();
    const had = s.has(symbol);
    had ? s.delete(symbol) : s.add(symbol);
    shared = s;
    emit();
    try {
      if (had) await api(`/api/watchlist/${symbol}`, { method: "DELETE" });
      else await api("/api/watchlist", { method: "POST", body: JSON.stringify({ symbol }) });
      invalidate("/api/watchlist");
    } catch {
      had ? s.add(symbol) : s.delete(symbol);
      emit();
    }
  }, []);
  return { has: (sym: string) => set.has(sym), toggle, symbols: Array.from(set) };
}
