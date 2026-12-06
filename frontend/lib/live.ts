"use client";
import { useEffect, useRef, useState } from "react";
import { API_URL, api } from "./api";

export type LiveQuote = {
  symbol: string;
  status: "live" | "delayed" | "end_of_day" | "sample" | "unavailable";
  source: string;
  as_of: string | null;
  staleness: { level: "fresh" | "stale" | "end_of_day" | "sample" | "unavailable"; age_s: number | null; message: string };
  ltp?: number;
  prev_close?: number;
  change_pct?: number;
  volume?: number;
  high?: number;
  low?: number;
  open?: number;
  bid?: number;
  ask?: number;
  buy_qty?: number;
  sell_qty?: number;
};

/**
 * Streams quotes over Server-Sent Events from our own backend (never from the broker directly).
 * Falls back to polling when EventSource fails. Each quote carries its real data status, so
 * sample or end-of-day values are never presented as live.
 */
export function useLiveQuotes(symbols: string[]) {
  const key = symbols.slice().sort().join(",");
  const [quotes, setQuotes] = useState<Record<string, LiveQuote>>({});
  const [mode, setMode] = useState<"connecting" | "stream" | "polling" | "idle">("idle");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!key) { setMode("idle"); return; }
    let closed = false;
    const apply = (q: LiveQuote) => setQuotes((prev) => ({ ...prev, [q.symbol]: q }));
    const poll = async () => {
      try {
        const r = await api<{ quotes: LiveQuote[] }>(`/api/quotes?symbols=${encodeURIComponent(key)}`);
        if (!closed) r.quotes.forEach(apply);
      } catch {}
    };
    const startPolling = () => {
      if (timer.current) return;
      setMode("polling");
      poll();
      timer.current = setInterval(poll, 10000);
    };
    setMode("connecting");
    let es: EventSource | null = null;
    let failures = 0;
    try {
      es = new EventSource(`${API_URL}/api/stream?symbols=${encodeURIComponent(key)}`, { withCredentials: true });
      es.addEventListener("quote", (e) => { failures = 0; setMode("stream"); apply(JSON.parse((e as MessageEvent).data)); });
      es.onerror = () => {
        failures += 1;
        if (failures >= 3) { es?.close(); startPolling(); }
      };
    } catch {
      startPolling();
    }
    return () => {
      closed = true;
      es?.close();
      if (timer.current) clearInterval(timer.current);
      timer.current = null;
    };
  }, [key]);

  return { quotes, mode };
}
