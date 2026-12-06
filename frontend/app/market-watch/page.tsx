"use client";
import { useMemo, useState } from "react";
import { Plus, Radio, X } from "lucide-react";
import { useApi } from "@/lib/api";
import { useLiveQuotes, type LiveQuote } from "@/lib/live";
import { useWatchlist } from "@/lib/watchlist";
import { cr, inr } from "@/lib/format";
import { DataTable } from "@/components/DataTable";
import { DataBadge, Delta, EmptyState, LoadingPanel, PageHeader, Panel, Segmented, SymbolCell, inputCls } from "@/components/ui";

type View = "watchlist" | "gainers" | "losers" | "active";

export default function MarketWatch() {
  const wl = useWatchlist();
  const { data: uni } = useApi<any>("/api/universe?limit=500");
  const [view, setView] = useState<View>("watchlist");
  const [pick, setPick] = useState("");
  const rows: any[] = uni?.rows || [];
  const byS = useMemo(() => Object.fromEntries(rows.map((r) => [r.symbol, r])), [rows]);

  const symbols = useMemo(() => {
    if (view === "watchlist") return wl.symbols;
    const sorted = [...rows].filter((r) => r.change_pct !== null);
    if (view === "gainers") sorted.sort((a, b) => b.change_pct - a.change_pct);
    if (view === "losers") sorted.sort((a, b) => a.change_pct - b.change_pct);
    if (view === "active") sorted.sort((a, b) => (b.median_traded_value_cr || 0) - (a.median_traded_value_cr || 0));
    return sorted.slice(0, 15).map((r) => r.symbol);
  }, [view, wl.symbols, rows]);

  const { quotes, mode } = useLiveQuotes(symbols);
  const table = symbols.map((s) => ({ symbol: s, ref: byS[s], q: quotes[s] as LiveQuote | undefined }));
  const first = table.find((t) => t.q)?.q;

  return (
    <div className="space-y-6">
      <PageHeader title="Market Watch"
        description="Your watchlist and today's movers, streamed from the backend. Every row shows whether its price is live, delayed, end-of-day or sample."
        meta={<span className="inline-flex items-center gap-1.5 text-xs text-ink-3"><Radio size={13} className={mode === "stream" ? "text-up" : ""} />{{ stream: "Streaming", polling: "Polling every 10 s", connecting: "Connecting…", idle: "Idle" }[mode]}</span>} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented value={view} onChange={setView} options={[
          { value: "watchlist", label: `Watchlist${wl.symbols.length ? ` · ${wl.symbols.length}` : ""}` },
          { value: "gainers", label: "Top gainers" }, { value: "losers", label: "Top losers" }, { value: "active", label: "Most active" },
        ]} />
        {view === "watchlist" ? (
          <div className="flex items-center gap-2">
            <select value={pick} onChange={(e) => setPick(e.target.value)} className={`${inputCls} w-64`} aria-label="Add to watchlist">
              <option value="">Add a stock…</option>
              {rows.filter((r) => !wl.has(r.symbol)).map((r) => <option key={r.symbol} value={r.symbol}>{r.symbol} · {r.name}</option>)}
            </select>
            <button disabled={!pick} onClick={() => { wl.toggle(pick); setPick(""); }}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-accent px-3 text-[13px] font-medium text-white disabled:opacity-40"><Plus size={14} />Add</button>
          </div>
        ) : null}
      </div>

      <Panel bodyClass="p-0" title={{ watchlist: "Watchlist", gainers: "Top gainers", losers: "Top losers", active: "Most active by traded value" }[view]}
        actions={first ? <DataBadge status={first.status} asOf={first.as_of} staleness={first.staleness} compact /> : null}>
        {!uni ? <div className="p-5"><LoadingPanel rows={6} /></div> : (
          <DataTable rows={table} rowKey={(r) => r.symbol} href={(r) => `/stock/${r.symbol}`} caption="Market watch" initialSort={view === "watchlist" ? undefined : undefined}
            empty={<EmptyState title={view === "watchlist" ? "Your watchlist is empty" : "No data"} body={view === "watchlist" ? "Add stocks above, or star any stock across StockMind." : undefined} />}
            columns={[
              { key: "s", header: "Stock", sort: (r) => r.symbol, cell: (r) => <SymbolCell symbol={r.symbol} name={r.ref?.name} href={`/stock/${r.symbol}`} /> },
              { key: "ltp", header: "LTP", align: "right", sort: (r) => r.q?.ltp ?? r.ref?.price, cell: (r) => <Flash value={r.q?.ltp ?? r.ref?.price} /> },
              { key: "chg", header: "Chg %", align: "right", sort: (r) => r.q?.change_pct ?? r.ref?.change_pct, cell: (r) => <Delta value={r.q?.change_pct ?? r.ref?.change_pct} /> },
              { key: "rng", header: "Day range", align: "right", cell: (r) => r.q?.low ? <span className="num text-xs text-ink-2">{inr(r.q.low, 2)} – {inr(r.q.high, 2)}</span> : <span className="text-ink-3">—</span>, hide: "md" },
              { key: "ba", header: "Bid / Ask", align: "right", cell: (r) => r.q?.bid ? <span className="num text-xs text-ink-2">{inr(r.q.bid, 2)} / {inr(r.q.ask, 2)}</span> : <span className="text-ink-3">—</span>, hide: "lg" },
              { key: "vol", header: "Volume", align: "right", sort: (r) => r.q?.volume ?? r.ref?.volume, cell: (r) => <span className="num text-ink-2">{inr(r.q?.volume ?? r.ref?.volume)}</span>, hide: "sm" },
              { key: "mc", header: "M-cap", align: "right", sort: (r) => r.ref?.market_cap_cr, cell: (r) => <span className="num text-ink-2">{cr(r.ref?.market_cap_cr)}</span>, hide: "lg" },
              { key: "st", header: "Data", align: "right", cell: (r) => r.q ? <DataBadge status={r.q.status} asOf={r.q.as_of} staleness={r.q.staleness} iconOnly /> : <span className="text-[11px] text-ink-3">…</span> },
              ...(view === "watchlist" ? [{ key: "x", header: "", cell: (r: any) => <button onClick={(e) => { e.stopPropagation(); wl.toggle(r.symbol); }} className="rounded p-1 text-ink-3 hover:bg-raised hover:text-down" aria-label={`Remove ${r.symbol}`}><X size={14} /></button> }] : []),
            ]} />
        )}
      </Panel>
    </div>
  );
}

function Flash({ value }: { value?: number | null }) {
  const [prev, setPrev] = useState(value);
  const [cls, setCls] = useState("");
  if (value !== prev) {
    setCls(value !== undefined && value !== null && prev !== undefined && prev !== null ? (value > prev ? "flash-up" : "flash-down") : "");
    setPrev(value);
  }
  return <span key={String(value)} className={`num rounded px-1 ${cls}`}>{inr(value, 2)}</span>;
}
