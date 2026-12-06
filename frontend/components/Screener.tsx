"use client";
import { useEffect, useMemo, useState } from "react";
import { SlidersHorizontal, X } from "lucide-react";
import { qs, useApi } from "@/lib/api";
import { cr, inr } from "@/lib/format";
import { Column, DataTable } from "./DataTable";
import { Horizon } from "./research";
import {
  Button, Chip, DataBadge, Delta, EmptyState, ErrorState, Field, LoadingPanel, ResearchStatus, Score, SymbolCell, WatchButton, inputCls,
} from "./ui";

export type ScreenFilters = {
  sector: string[]; cap: string[];
  min_price?: string; max_price?: string; min_mcap_cr?: string; max_mcap_cr?: string;
  min_volume?: string; min_rvol?: string; max_pe?: string; min_revenue_cagr?: string; min_profit_cagr?: string;
  min_roce?: string; max_de?: string; min_institutional?: string; min_score?: string;
};
export const emptyScreen: ScreenFilters = { sector: [], cap: [] };

const NUMERIC: { key: keyof ScreenFilters; label: string; ph: string; hint?: string }[] = [
  { key: "min_mcap_cr", label: "Market cap min (₹ cr)", ph: "e.g. 5000" },
  { key: "max_mcap_cr", label: "Market cap max (₹ cr)", ph: "any" },
  { key: "min_price", label: "Share price min (₹)", ph: "any" },
  { key: "max_price", label: "Share price max (₹)", ph: "any" },
  { key: "min_volume", label: "Volume min (shares)", ph: "any" },
  { key: "min_rvol", label: "Relative volume min (×)", ph: "e.g. 1.5" },
  { key: "max_pe", label: "P/E max", ph: "e.g. 40" },
  { key: "min_revenue_cagr", label: "Revenue CAGR 3y min (%)", ph: "e.g. 12" },
  { key: "min_profit_cagr", label: "Profit CAGR 3y min (%)", ph: "e.g. 15" },
  { key: "min_roce", label: "ROCE min (%)", ph: "e.g. 15" },
  { key: "max_de", label: "Debt / equity max", ph: "e.g. 1" },
  { key: "min_institutional", label: "FII + DII min (%)", ph: "e.g. 20" },
  { key: "min_score", label: "Research score min", ph: "0–100" },
];

export function activeCount(f: ScreenFilters) {
  return f.sector.length + f.cap.length + NUMERIC.filter((n) => f[n.key]).length;
}

export function useDebounced<T>(v: T, ms = 350) {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

export function ScreenerFilterPanel({ value, onChange, sectors, caps, onClose }: {
  value: ScreenFilters; onChange: (f: ScreenFilters) => void; sectors: string[]; caps: string[]; onClose: () => void;
}) {
  const toggle = (k: "sector" | "cap", v: string) => onChange({ ...value, [k]: value[k].includes(v) ? value[k].filter((x) => x !== v) : [...value[k], v] });
  return (
    <div className="panel fade-in p-5">
      <div className="mb-4 flex items-center justify-between">
        <div className="text-[13px] font-semibold">Filters</div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="ghost" onClick={() => onChange(emptyScreen)}>Reset</Button>
          <button onClick={onClose} className="rounded-md p-1 text-ink-3 hover:bg-raised hover:text-ink" aria-label="Close filters"><X size={15} /></button>
        </div>
      </div>
      <div className="space-y-4">
        <div>
          <div className="mb-2 text-xs text-ink-3">Market capitalisation tier</div>
          <div className="flex flex-wrap gap-1.5">{caps.map((c) => <Chip key={c} active={value.cap.includes(c)} onClick={() => toggle("cap", c)}>{c}</Chip>)}</div>
        </div>
        <div>
          <div className="mb-2 text-xs text-ink-3">Sector</div>
          <div className="flex flex-wrap gap-1.5">{sectors.map((s) => <Chip key={s} active={value.sector.includes(s)} onClick={() => toggle("sector", s)}>{s}</Chip>)}</div>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 2xl:grid-cols-7">
          {NUMERIC.map((n) => (
            <Field key={n.key} label={n.label}>
              <input inputMode="decimal" className={inputCls} placeholder={n.ph} value={(value[n.key] as string) || ""}
                onChange={(e) => onChange({ ...value, [n.key]: e.target.value.replace(/[^0-9.\-]/g, "") })} />
            </Field>
          ))}
        </div>
      </div>
      <p className="mt-4 text-[11px] text-ink-3">A stock missing a filtered metric is excluded, never assumed to pass. The count of such exclusions is shown above the table.</p>
    </div>
  );
}

export function useScreener(horizon: Horizon, f: ScreenFilters, limit = 300) {
  const debounced = useDebounced(f);
  return useApi<any>(`/api/screener${qs({ horizon, limit, ...debounced })}`);
}

const fmt1 = (v: number | null | undefined, suffix = "") => (v === null || v === undefined ? "—" : `${v.toFixed(1)}${suffix}`);

export function screenerColumns(horizon: Horizon): Column<any>[] {
  const base: Column<any>[] = [
    { key: "symbol", header: "Stock", sort: (r) => r.symbol, cell: (r) => <div className="flex items-center gap-2"><WatchButton symbol={r.symbol} /><SymbolCell symbol={r.symbol} name={r.name} href={`/stock/${r.symbol}?horizon=${horizon}`} /></div> },
    { key: "price", header: "Price", align: "right", sort: (r) => r.price, cell: (r) => <span className="num">{inr(r.price, 2)}</span> },
    { key: "chg", header: "Chg", align: "right", sort: (r) => r.change_pct, cell: (r) => <Delta value={r.change_pct} /> },
    { key: "mcap", header: "M-cap", align: "right", sort: (r) => r.market_cap_cr, cell: (r) => <span className="num text-ink-2">{cr(r.market_cap_cr)}</span>, hide: "md" },
  ];
  const fundamentals: Column<any>[] = [
    { key: "pe", header: "P/E", align: "right", sort: (r) => r.pe, cell: (r) => <span className="num text-ink-2">{fmt1(r.pe, "×")}</span>, hide: "lg", learn: "pe" },
    { key: "rev", header: "Rev CAGR", align: "right", sort: (r) => r.revenue_cagr_3y, cell: (r) => <span className="num text-ink-2">{fmt1(r.revenue_cagr_3y, "%")}</span>, hide: "xl", title: "3-year revenue CAGR" },
    { key: "prof", header: "Profit CAGR", align: "right", sort: (r) => r.profit_cagr_3y, cell: (r) => <span className="num text-ink-2">{fmt1(r.profit_cagr_3y, "%")}</span>, hide: "xl", title: "3-year profit CAGR" },
    { key: "roce", header: "ROCE", align: "right", sort: (r) => r.roce, cell: (r) => <span className="num text-ink-2">{fmt1(r.roce, "%")}</span>, hide: "lg", learn: "roce" },
    { key: "de", header: "D/E", align: "right", sort: (r) => r.de, cell: (r) => <span className="num text-ink-2">{r.de === null || r.de === undefined ? "—" : r.de.toFixed(2)}</span>, hide: "xl", learn: "de" },
    { key: "inst", header: "Inst.", align: "right", sort: (r) => r.institutional_pct, cell: (r) => <span className="num text-ink-2">{fmt1(r.institutional_pct, "%")}</span>, hide: "xl", title: "FII + DII holding" },
  ];
  const flow: Column<any>[] = [
    { key: "rvol", header: "RVOL", align: "right", sort: (r) => r.rvol, cell: (r) => <span className={`num ${r.rvol >= 1.5 ? "text-ink" : "text-ink-2"}`}>{fmt1(r.rvol, "×")}</span>, hide: "md", learn: "relative_volume" },
  ];
  const plan: Column<any>[] = [
    { key: "entry", header: "Entry zone", align: "right", cell: (r) => r.plan?.entry_zone ? <span className="num text-ink-2">{inr(r.plan.entry_zone[0], 1)}–{inr(r.plan.entry_zone[1], 1)}</span> : <span className="text-xs text-ink-3">No setup</span>, hide: "lg" },
    { key: "stop", header: "Stop", align: "right", cell: (r) => <span className="num text-down/90">{r.plan?.stop_loss ? inr(r.plan.stop_loss, 1) : "—"}</span>, hide: "xl" },
    { key: "rr", header: "R/R", align: "right", sort: (r) => r.plan?.risk_reward_t1, cell: (r) => <span className="num text-ink-2">{r.plan?.risk_reward_t1 ? `${r.plan.risk_reward_t1.toFixed(1)}:1` : "—"}</span>, hide: "lg", learn: "risk_reward" },
  ];
  const tail: Column<any>[] = [
    { key: "score", header: "Score", sort: (r) => r.score, cell: (r) => <Score value={r.score} />, learn: "ranking_score" },
    { key: "cov", header: "Data", align: "right", sort: (r) => r.coverage, cell: (r) => <span className={`num text-xs ${r.coverage < 0.8 ? "text-warn" : "text-ink-3"}`} title="Share of the score's weight backed by available data">{Math.round(r.coverage * 100)}%</span>, hide: "md" },
    { key: "status", header: "Research status", sort: (r) => ({ strong: 0, watchlist: 1, avoid: 2 } as any)[r.status.code], cell: (r) => <ResearchStatus code={r.status.code} label={r.status.label} short />, hide: "sm" },
  ];
  const mid = horizon === "intraday" ? [...flow, ...plan] : horizon === "swing" ? [...flow, ...plan, fundamentals[0]] : [...fundamentals, ...flow];
  return [...base, ...mid, ...tail];
}

export function ScreenerResults({ data, error, loading, reload, horizon, text }: { data: any; error: any; loading: boolean; reload: () => void; horizon: Horizon; text?: string }) {
  const rows = useMemo(() => {
    const t = (text || "").trim().toLowerCase();
    const r = data?.rows || [];
    return t ? r.filter((x: any) => x.symbol.toLowerCase().includes(t) || x.name.toLowerCase().includes(t) || x.sector.toLowerCase().includes(t)) : r;
  }, [data, text]);
  const cols = useMemo(() => screenerColumns(horizon), [horizon]);
  if (error) return <ErrorState error={error} retry={reload} />;
  if (!data) return <LoadingPanel rows={8} />;
  const excl = Object.entries(data.excluded_missing || {}) as [string, number][];
  return (
    <section className={`panel overflow-hidden transition-opacity ${loading ? "opacity-60" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-3 text-xs text-ink-3">
        <span><span className="num text-ink">{rows.length}</span> of {data.count} stocks · ranked by {data.label.toLowerCase()} research score</span>
        <span className="flex items-center gap-3">
          {excl.length ? <span className="text-warn" title="Excluded because the filtered metric is unavailable">{excl.map(([k, n]) => `${n} excluded: no ${k.replace(/_/g, " ")}`).join(" · ")}</span> : null}
          {rows[0] ? <DataBadge status={rows[0].data_status} asOf={rows[0].as_of} compact /> : null}
        </span>
      </div>
      <DataTable rows={rows} columns={cols} rowKey={(r) => r.symbol} href={(r) => `/stock/${r.symbol}?horizon=${horizon}`}
        initialSort={{ key: "score", dir: "desc" }} maxHeight={720} caption="Screener results"
        empty={<EmptyState title="No stocks match these filters" body="Loosen a filter or reset them all." />} />
    </section>
  );
}

export function FilterButton({ count, open, onClick }: { count: number; open: boolean; onClick: () => void }) {
  return (
    <Button onClick={onClick} icon={<SlidersHorizontal size={14} />} className={open ? "!border-accent/50" : ""}>
      Filters{count ? <span className="num ml-0.5 rounded bg-accent/20 px-1.5 text-[11px] text-accent-ink">{count}</span> : null}
    </Button>
  );
}
