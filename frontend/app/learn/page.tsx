"use client";
import { useState } from "react";
import { useApi } from "@/lib/api";
import { ErrorBox, Loading, PageHeader } from "@/components/ui";

export default function Learn() {
  const { data, error } = useApi<any[]>("/api/learn");
  const [q, setQ] = useState("");
  const rows = (data || []).filter((e) => !q || (e.title + e.short + e.detail).toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="space-y-5">
      <PageHeader title="Learn" subtitle="Every metric StockMind uses, in plain English: what it is, how to calculate it, how to read it, and where it misleads." />
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search terms (e.g. ROCE, VWAP, pledge)…" className="w-full max-w-md rounded-md border border-line bg-surface px-3 py-2 text-sm" aria-label="Search glossary" />
      {error ? <ErrorBox error={error} /> : !data ? <Loading /> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {rows.map((e) => (
            <article key={e.key} id={e.key} className="card p-4 text-sm">
              <h3 className="font-semibold text-ink">{e.title}</h3>
              <p className="mt-1 text-ink">{e.short}</p>
              <p className="mt-2 text-ink-2">{e.detail}</p>
              {e.formula ? <code className="mt-2 block rounded border border-line bg-bg p-2 font-mono text-xs">{e.formula}</code> : null}
              {e.example ? <p className="mt-2 text-xs text-ink-3">Example: {e.example}</p> : null}
              {e.how_to_read ? <p className="mt-2 text-xs text-ink-2">How to read it: {e.how_to_read}</p> : null}
              {e.pitfalls ? <p className="mt-2 text-xs text-warn">⚠ {e.pitfalls}</p> : null}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
