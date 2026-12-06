"use client";
import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { useApi } from "@/lib/api";
import { EmptyState, ErrorState, LoadingPanel, PageHeader, inputCls } from "@/components/ui";

export default function Learn() {
  const { data, error, reload } = useApi<any[]>("/api/learn");
  const [q, setQ] = useState("");
  const rows = useMemo(() => (data || []).filter((e) => !q || (e.title + e.short + e.detail).toLowerCase().includes(q.toLowerCase())), [data, q]);
  return (
    <div className="space-y-6">
      <PageHeader title="Learn" description="Every metric StockMind uses, in plain English: what it is, how it is calculated, how to read it and where it misleads." />
      <div className="relative max-w-md">
        <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-3" />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search terms, e.g. ROCE, VWAP, pledge" className={`${inputCls} pl-9`} aria-label="Search glossary" />
      </div>
      {error ? <ErrorState error={error} retry={reload} /> : !data ? <LoadingPanel rows={6} /> : rows.length === 0 ? <div className="panel"><EmptyState title="No matching terms" /></div> : (
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {rows.map((e) => (
            <article key={e.key} id={e.key} className="panel scroll-mt-24 p-5">
              <h2 className="text-[14px] font-semibold text-ink">{e.title}</h2>
              <p className="mt-1.5 text-[13px] text-ink">{e.short}</p>
              <p className="mt-2 text-[13px] leading-relaxed text-ink-2">{e.detail}</p>
              {e.formula ? <code className="mt-3 block rounded-lg border border-line bg-bg-2 px-3 py-2 font-mono text-xs text-ink-2">{e.formula}</code> : null}
              {e.example ? <p className="mt-3 text-xs text-ink-3"><span className="eyebrow mr-1.5">Example</span>{e.example}</p> : null}
              {e.how_to_read ? <p className="mt-2 text-xs text-ink-2"><span className="eyebrow mr-1.5">How to read it</span>{e.how_to_read}</p> : null}
              {e.pitfalls ? <p className="mt-2 text-xs text-warn"><span className="eyebrow mr-1.5 !text-warn">Pitfall</span>{e.pitfalls}</p> : null}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
