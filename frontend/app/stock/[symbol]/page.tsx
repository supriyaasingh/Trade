"use client";
import Link from "next/link";
import { Suspense, useMemo, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Bell, BriefcaseBusiness, ChevronRight, GitCompareArrows } from "lucide-react";
import { qs, useApi } from "@/lib/api";
import { useLiveQuotes } from "@/lib/live";
import { cr, inr, pct, signed } from "@/lib/format";
import { C, PriceChart, type Indicators } from "@/components/charts";
import { DataTable } from "@/components/DataTable";
import { LearnMore } from "@/components/LearnMore";
import { HORIZONS, Horizon, PlanView, ScenarioView, ScoreExplain } from "@/components/research";
import {
  Bullets, Button, Chip, DataBadge, DataNotice, Delta, Disclosure, EmptyState, ErrorState, KV, Meter, Panel, ResearchStatus, ScoreRow,
  Segmented, Skeleton, Stat, Tabs, WatchButton, scoreTone,
} from "@/components/ui";

type Section = "explain" | "technical" | "fundamental" | "valuation" | "institutional" | "quality" | "risk" | "model";
const SECTIONS: { value: Section; label: string }[] = [
  { value: "explain", label: "AI explanation" }, { value: "technical", label: "Technical" }, { value: "fundamental", label: "Fundamentals" },
  { value: "valuation", label: "Valuation" }, { value: "institutional", label: "Institutional" }, { value: "quality", label: "Business quality" },
  { value: "risk", label: "Risk" }, { value: "model", label: "Statistical model" },
];

function StockPage() {
  const { symbol } = useParams<{ symbol: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const h = (sp.get("horizon") as Horizon) || "long";
  const sym = String(symbol).toUpperCase();
  const [section, setSection] = useState<Section>("explain");
  const { data: c, error, loading, reload } = useApi<any>(`/api/stocks/${sym}/card${qs({ horizon: h })}`);
  const { data: scores } = useApi<any>(`/api/stocks/${sym}/scores`);
  const { quotes } = useLiveQuotes([sym]);
  const live = quotes[sym];

  if (error) return <ErrorState error={error} retry={reload} />;
  if (loading && !c) return <StockSkeleton />;
  if (!c) return null;
  const km: Record<string, any> = Object.fromEntries(c.key_metrics.map((m: any) => [m.key, m]));
  const price = live?.ltp ?? c.price;
  const chg = live?.change_pct ?? c.change_pct;
  const prevClose = price && chg !== null && chg !== undefined ? price / (1 + chg / 100) : null;
  const setH = (v: Horizon) => router.replace(`/stock/${sym}?horizon=${v}`);

  return (
    <div className="space-y-6">
      {/* ---------------- header ---------------- */}
      <div>
        <nav className="mb-3 flex items-center gap-1 text-xs text-ink-3" aria-label="Breadcrumb">
          <Link href="/research" className="hover:text-ink">Stock Research</Link><ChevronRight size={12} /><span className="text-ink-2">{sym}</span>
        </nav>
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h1 className="text-[24px] font-semibold tracking-tight">{c.name}</h1>
              <span className="rounded-md border border-line-2 px-1.5 py-0.5 text-[11px] font-medium text-ink-2">{c.exchange}: {c.symbol}</span>
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-2 text-xs text-ink-3">
              <span>{c.sector}</span><span>·</span><span>{c.industry}</span><span>·</span><span className="capitalize">{c.cap_tier} cap</span>
              {c.indices.length ? <><span>·</span><span>{c.indices.slice(0, 3).join(", ")}</span></> : null}
            </div>
          </div>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
            <div className="sm:text-right">
              <div className="num text-[30px] font-semibold leading-none tracking-tight">₹{inr(price, 2)}</div>
              <div className="mt-1.5 flex items-center gap-2 text-sm sm:justify-end">
                <span className={`num ${chg >= 0 ? "text-up" : "text-down"}`}>{prevClose ? signed(price - prevClose) : ""}</span>
                <Delta value={chg} />
              </div>
              <div className="mt-1.5 flex sm:justify-end"><DataBadge meta={c.data.quote} staleness={live?.staleness} /></div>
            </div>
          </div>
        </div>
        <div className="mt-5 flex flex-wrap items-center gap-2">
          <WatchButton symbol={sym} withLabel />
          <Button href={`/compare?symbols=${sym}`} icon={<GitCompareArrows size={14} />}>Compare</Button>
          <Button href={`/alerts?symbol=${sym}`} icon={<Bell size={14} />}>Create alert</Button>
          <Button href={`/portfolio?add=${sym}`} icon={<BriefcaseBusiness size={14} />}>Add to paper portfolio</Button>
          <span className="ml-auto text-xs text-ink-3">M-cap <span className="num text-ink-2">{cr(c.market_cap_cr)}</span> · Free float <span className="num text-ink-2">{cr(c.free_float_mcap_cr)}</span></span>
        </div>
      </div>
      <DataNotice meta={c.data.quote} staleness={live?.staleness} />

      {/* ---------------- chart + AI panel ---------------- */}
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0 space-y-5">
          <ChartPanel sym={sym} plan={c.plan} />
          <KeyStats c={c} km={km} />
        </div>
        <AIPanel c={c} h={h} setH={setH} />
      </div>

      {/* ---------------- research sections ---------------- */}
      <div className="space-y-5">
        <Tabs value={section} onChange={setSection} options={SECTIONS} />
        {section === "explain" ? <Explain c={c} setH={setH} /> : null}
        {section === "technical" ? <Technical c={c} km={km} scores={scores} sym={sym} /> : null}
        {section === "fundamental" ? <Fundamentals km={km} scores={scores} sym={sym} c={c} /> : null}
        {section === "valuation" ? <Valuation km={km} scores={scores} c={c} sym={sym} /> : null}
        {section === "institutional" ? <Institutional km={km} sym={sym} /> : null}
        {section === "quality" ? <Quality scores={scores} km={km} c={c} /> : null}
        {section === "risk" ? <Risk c={c} scores={scores} /> : null}
        {section === "model" ? <Model sym={sym} /> : null}
      </div>

      <p className="rounded-lg border border-line bg-bg-2 px-4 py-3 text-[11px] leading-relaxed text-ink-3">{c.disclaimer}</p>
    </div>
  );
}

/* ================================================================ chart */
const TF = [
  { value: "1D", label: "1D", interval: "5m", bars: 0 },
  { value: "1M", label: "1M", interval: "1d", bars: 22 },
  { value: "3M", label: "3M", interval: "1d", bars: 64 },
  { value: "6M", label: "6M", interval: "1d", bars: 126 },
  { value: "1Y", label: "1Y", interval: "1d", bars: 252 },
  { value: "ALL", label: "All", interval: "1d", bars: 0 },
] as const;

function ChartPanel({ sym, plan }: { sym: string; plan: any }) {
  const [tf, setTf] = useState<(typeof TF)[number]["value"]>("6M");
  const t = TF.find((x) => x.value === tf)!;
  const [ind, setInd] = useState<Indicators>({ ema20: true, ema50: true, ema200: false, ema9: true, ema21: true, vwap: true, volume: true });
  const { data, error } = useApi<any>(`/api/stocks/${sym}/candles?interval=${t.interval}`);
  const intraday = t.interval === "5m";
  const levels = useMemo(() => (plan?.entry_zone ? [
    { price: plan.stop_loss, label: "Stop", color: C.down },
    { price: plan.target_1, label: "T1", color: C.up },
    { price: plan.target_2, label: "T2", color: C.up },
  ] : []), [plan]);
  const toggles: [keyof Indicators, string, string][] = intraday
    ? [["ema9", "EMA 9", C.ema[9]], ["ema21", "EMA 21", C.ema[21]], ["vwap", "VWAP", C.vwap], ["volume", "Volume", "#6b7385"]]
    : [["ema20", "EMA 20", C.ema[20]], ["ema50", "EMA 50", C.ema[50]], ["ema200", "EMA 200", C.ema[200]], ["volume", "Volume", "#6b7385"]];
  return (
    <Panel bodyClass="p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <Segmented value={tf} onChange={setTf} options={TF.map((x) => ({ value: x.value, label: x.label }))} size="sm" />
        <div className="flex flex-wrap items-center gap-1.5">
          {toggles.map(([k, label, color]) => (
            <button key={k} onClick={() => setInd({ ...ind, [k]: !ind[k] })} aria-pressed={!!ind[k]}
              className={`inline-flex h-6 items-center gap-1.5 rounded-md border px-2 text-[11px] transition-colors ${ind[k] ? "border-line-2 text-ink" : "border-line text-ink-3 hover:text-ink-2"}`}>
              <span className="h-0.5 w-2.5 rounded" style={{ background: ind[k] ? color : "#3a4356" }} />{label}
            </button>
          ))}
          {data ? <DataBadge meta={data.meta} compact className="ml-1" /> : null}
        </div>
      </div>
      {error ? <p className="py-20 text-center text-xs text-down">{error.message}</p> : !data ? <Skeleton className="h-[420px]" /> : data.candles.length === 0 ? (
        <div className="flex h-[420px] items-center justify-center"><EmptyState title="No candles for this timeframe" body={data.meta.note || "Not available from the current data source."} /></div>
      ) : <PriceChart candles={data.candles} intraday={intraday} indicators={ind} levels={levels} visibleBars={t.bars || undefined} height={420} />}
    </Panel>
  );
}

/* ================================================================ key stats */
function KeyStats({ c, km }: { c: any; km: Record<string, any> }) {
  const p = c.historical_performance;
  const pick = (k: string) => km[k] ? { label: km[k].label, value: km[k].display, learn: km[k].learn_key, missing: !!km[k].missing_reason } : null;
  const items = ["market_cap_cr", "pe", "pb", "roe", "roce", "de", "revenue_cagr_3y", "profit_cagr_3y", "promoter_pct", "institutional_pct", "rsi_d", "rvol"]
    .map(pick).filter(Boolean) as { label: string; value: string; learn?: string; missing: boolean }[];
  return (
    <Panel title="Key statistics" actions={<DataBadge meta={c.data.financials} compact />}>
      <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6">
        {items.map((m) => <Stat key={m.label} label={m.label} learn={m.learn} value={<span className={m.missing ? "text-ink-3" : ""}>{m.value}</span>} />)}
        <Stat label="52-week range" value={`${inr(p.week52_low, 0)} – ${inr(p.week52_high, 0)}`} />
        <Stat label="1-year return" value={<Delta value={p.return_1y} digits={1} />} />
      </div>
    </Panel>
  );
}

/* ================================================================ AI panel */
function AIPanel({ c, h, setH }: { c: any; h: Horizon; setH: (h: Horizon) => void }) {
  const sc = c.scores;
  const e = c.explanation;
  const why = [...(e.what_makes_it_interesting || []), ...(e.why_appearing || [])].slice(0, 3);
  return (
    <aside className="panel fade-in h-fit overflow-hidden xl:sticky xl:top-20" aria-label="AI research summary">
      <div className="border-b border-line bg-gradient-to-b from-accent/[0.07] to-transparent px-5 pb-4 pt-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="eyebrow !text-accent-ink">AI research</span>
          <ResearchStatus code={c.status.code} label={c.status.label} />
        </div>
        <Segmented value={h} onChange={setH} options={HORIZONS.map((o) => ({ value: o.value, label: o.label.replace("-term", ""), hint: o.hint }))} size="sm" className="w-full [&>button]:flex-1" />
        <div className="mt-4 flex items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-1 text-xs text-ink-3">{c.horizon_label} research score <LearnMore k="ranking_score" /></div>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className={`num text-[34px] font-semibold leading-none ${scoreTone(sc.overall.score).text}`}>{sc.overall.score?.toFixed(0) ?? "n/a"}</span>
              <span className="text-xs text-ink-3">/ 100 ± {sc.overall.uncertainty}</span>
            </div>
          </div>
          <div className="w-32 text-right">
            <div className="text-xs text-ink-3">Data completeness</div>
            <div className="num mt-1 text-[15px] text-ink">{Math.round(c.confidence.coverage * 100)}%</div>
            <Meter value={c.confidence.coverage * 100} className="mt-1.5" />
          </div>
        </div>
        <p className="mt-3 text-[11px] text-ink-3">A ranking of how well the metrics fit this horizon, not a probability of profit. Confidence: <span className="capitalize text-ink-2">{c.confidence.level}</span>.</p>
      </div>
      <div className="space-y-3.5 px-5 py-4">
        <ScoreRow label="Technical" value={sc.technical.score} />
        <ScoreRow label="Fundamental" value={sc.fundamental.score} />
        <ScoreRow label="Valuation" value={sc.valuation.score} />
        <ScoreRow label="Risk (higher is riskier)" value={sc.risk.score} invert />
      </div>
      <div className="border-t border-line px-5 py-4">
        <div className="eyebrow mb-2.5">Why it is interesting</div>
        {why.length ? <Bullets items={why} tone="up" /> : <p className="text-xs text-ink-3">No metric stands out strongly for this horizon.</p>}
        {e.could_fall?.length ? <><div className="eyebrow mb-2.5 mt-4">Main risks</div><Bullets items={e.could_fall.slice(0, 2)} tone="down" /></> : null}
      </div>
      <div className="border-t border-line px-5 py-4">
        <div className="eyebrow mb-3">{c.plan ? "Entry and exit analysis" : "Scenarios"}</div>
        {c.plan ? <PlanView plan={c.plan} compact /> : c.scenarios ? <ScenarioView s={c.scenarios} /> : <p className="text-xs text-ink-3">Not available for this horizon.</p>}
      </div>
      <div className="border-t border-line px-5 py-3 text-[11px] text-ink-3">Status reasons: {c.status.reasons.join(" ")}</div>
    </aside>
  );
}

/* ================================================================ sections */
const Q = ({ n, title, children }: { n: number; title: string; children: React.ReactNode }) => (
  <div className="py-5 first:pt-0">
    <h3 className="mb-2.5 flex items-center gap-2.5 text-[13px] font-semibold text-ink"><span className="num flex h-5 w-5 items-center justify-center rounded-md bg-accent/15 text-[10px] text-accent-ink">{n}</span>{title}</h3>
    <div className="pl-[30px]">{children}</div>
  </div>
);

function Explain({ c, setH }: { c: any; setH: (h: Horizon) => void }) {
  const e = c.explanation;
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <Panel title="What is happening, and why this stock appears" subtitle="Plain-English answers built from the numbers in the other tabs">
        <div className="divide-y divide-line">
          <Q n={1} title="What is happening?"><p className="text-[13px] leading-relaxed text-ink-2">{e.what_is_happening}</p></Q>
          <Q n={2} title="Why is it appearing?"><Bullets items={e.why_appearing} /></Q>
          <Q n={3} title="What data supports it?"><Bullets items={e.supporting_data.length ? e.supporting_data : ["No metric scores strongly in its favour."]} /></Q>
          <Q n={4} title="What makes it interesting?"><Bullets items={e.what_makes_it_interesting} /></Q>
          <Q n={5} title="What could make it rise?"><Bullets items={e.could_rise} tone="up" /></Q>
          <Q n={6} title="What could make it fall?"><Bullets items={e.could_fall} tone="down" /></Q>
        </div>
      </Panel>
      <div className="space-y-5">
        <Panel>
          <div className="divide-y divide-line">
            <Q n={7} title="Which horizon suits it?">
              <div className="space-y-3">
                {Object.entries(e.suitability).map(([k, v]: any) => (
                  <button key={k} onClick={() => setH(k)} className="block w-full text-left hover:opacity-90">
                    <ScoreRow label={<span className="capitalize">{k} · {v.verdict}</span>} value={v.score} />
                  </button>
                ))}
              </div>
            </Q>
            <Q n={8} title="What is the valuation?"><p className="text-[13px] leading-relaxed text-ink-2">{e.valuation}</p></Q>
            <Q n={9} title="What is the downside risk?"><p className="text-[13px] leading-relaxed text-ink-2">{e.downside_risk}</p></Q>
            <Q n={10} title="What would invalidate the thesis?"><Bullets items={e.invalidation.length ? e.invalidation : ["See the risks listed alongside."]} tone="warn" /></Q>
            <Q n={11} title="What should I monitor next?"><Bullets items={e.monitor_next} /></Q>
          </div>
        </Panel>
        <div className="grid gap-5 sm:grid-cols-2">
          <Panel title="Bull case"><Bullets items={c.bull_case} tone="up" /></Panel>
          <Panel title="Bear case"><Bullets items={c.bear_case} tone="down" /></Panel>
        </div>
        {c.plan ? <Panel title="Entry and exit analysis" subtitle="Levels for analysis, not orders"><PlanView plan={c.plan} /></Panel> : null}
      </div>
    </div>
  );
}

function metricRows(km: Record<string, any>, keys: string[]) {
  return keys.filter((k) => km[k]).map((k) => ({ k: km[k].label, v: km[k].display, learn: km[k].learn_key, muted: !!km[k].missing_reason, title: km[k].missing_reason || undefined }));
}

function ScorePanel({ title, result, invert }: { title: string; result: any; invert?: boolean }) {
  if (!result) return <Panel title={title}><Skeleton className="h-40" /></Panel>;
  return (
    <Panel title={title} actions={<span className={`num text-sm font-semibold ${scoreTone(result.score, invert).text}`}>{result.score?.toFixed(0) ?? "n/a"} <span className="text-xs font-normal text-ink-3">/ 100</span></span>}>
      <ScoreExplain result={result} invert={invert} />
    </Panel>
  );
}

function Technical({ c, km, scores, sym }: { c: any; km: Record<string, any>; scores: any; sym: string }) {
  const p = c.historical_performance;
  const { data: ob } = useApi<any>(`/api/stocks/${sym}/orderbook`);
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <ScorePanel title="Technical score" result={scores?.technical} />
      <div className="space-y-5">
        <Panel title="Momentum and flow"><KV rows={metricRows(km, ["rsi_d", "rvol", "delivery_pct", "obi", "vol_ann"])} /></Panel>
        <Panel title="Performance vs NIFTY 50">
          <table className="w-full text-[13px]">
            <thead><tr className="text-left text-[11px] uppercase tracking-wide text-ink-3"><th className="pb-2 font-medium">Period</th><th className="pb-2 text-right font-medium">Stock</th><th className="pb-2 text-right font-medium">NIFTY 50</th><th className="pb-2 text-right font-medium">Relative</th></tr></thead>
            <tbody>
              {([["1 month", p.return_1m, p.nifty_1m], ["3 months", p.return_3m, p.nifty_3m], ["1 year", p.return_1y, p.nifty_1y]] as any[]).map(([l, s, n]) => (
                <tr key={l} className="border-t border-line"><td className="py-2 text-ink-2">{l}</td><td className="text-right"><Delta value={s} /></td><td className="text-right"><Delta value={n} /></td><td className="text-right"><Delta value={s !== null && n !== null ? s - n : null} /></td></tr>
              ))}
            </tbody>
          </table>
          <div className="mt-4 grid grid-cols-2 gap-4">
            <Stat label="Max drawdown (1y)" value={<span className="text-down">{pct(p.max_drawdown_1y, 1)}</span>} learn="drawdown" />
            <Stat label="52-week range" value={`${inr(p.week52_low, 0)} – ${inr(p.week52_high, 0)}`} />
          </div>
        </Panel>
        <Panel title={<span className="flex items-center gap-1.5">Order book <LearnMore k="obi" /></span>} actions={ob ? <DataBadge meta={ob.meta} compact /> : null}>
          {!ob ? <Skeleton className="h-16" /> : ob.snapshots.length === 0 ? <p className="text-xs text-ink-3">{ob.meta.note || "No order-book history from this source."}</p> : (
            <>
              <p className="text-xs text-ink-3">{ob.snapshots.length} snapshots analysed for spoofing patterns (large orders that vanish before trading).</p>
              {ob.anomalies.length ? <div className="mt-3"><Bullets items={ob.anomalies.map((a: any) => a.message || a.detail || String(a))} tone="warn" /></div> : <p className="mt-2 text-xs text-up">No spoofing-like patterns detected.</p>}
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}

function Fundamentals({ km, scores, sym, c }: { km: Record<string, any>; scores: any; sym: string; c: any }) {
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <ScorePanel title="Fundamental score" result={scores?.fundamental} />
        <div className="space-y-5">
          <Panel title="Growth and profitability" actions={<DataBadge meta={c.data.financials} compact />}>
            <KV rows={metricRows(km, ["revenue_cagr_3y", "profit_cagr_3y", "q_revenue_yoy", "q_profit_yoy", "roe", "roce", "de", "fcf_cr"])} />
          </Panel>
          {c.guidance ? <Panel title="Management guidance"><p className="text-[13px] text-ink-2">{c.guidance}</p></Panel> : null}
        </div>
      </div>
      <Financials sym={sym} />
      <Formulas sym={sym} />
    </div>
  );
}

function Valuation({ km, scores, c, sym }: { km: Record<string, any>; scores: any; c: any; sym: string }) {
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <ScorePanel title="Valuation score" result={scores?.valuation} />
        <div className="space-y-5">
          <Panel title="Valuation metrics"><KV rows={metricRows(km, ["pe", "pe_hist_avg", "sector_median_pe", "peg", "pb", "dividend_yield"])} /></Panel>
          <Panel title="Size" subtitle="A low share price says nothing about value; size and valuation do.">
            <KV rows={metricRows(km, ["market_cap_cr", "ev_cr", "shares_outstanding"])} />
          </Panel>
          {c.scenarios ? <Panel title="Scenarios"><ScenarioView s={c.scenarios} /></Panel> : null}
        </div>
      </div>
      <Formulas sym={sym} only={["pe", "peg", "pb", "ev_ebit", "fcf_yield", "dividend_yield"]} />
    </div>
  );
}

function Institutional({ km, sym }: { km: Record<string, any>; sym: string }) {
  const { data } = useApi<any>(`/api/stocks/${sym}/financials`);
  const sh = data?.shareholding || [];
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
      <Panel title="Ownership"><KV rows={metricRows(km, ["promoter_pct", "pledge_pct", "institutional_pct"])} /></Panel>
      <Panel title="Shareholding pattern by quarter" actions={data ? <DataBadge meta={data.meta} compact /> : null} bodyClass="p-0">
        {!data ? <div className="p-5"><Skeleton className="h-40" /></div> : sh.length === 0 ? <EmptyState title="No shareholding data" body={data.meta?.note} /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-[13px]">
              <thead><tr className="text-[11px] uppercase tracking-wide text-ink-3"><th className="bg-bg-2 px-5 py-2.5 text-left font-medium">Holder</th>{sh.map((s: any) => <th key={s.quarter} className="bg-bg-2 px-3 py-2.5 text-right font-medium">{s.quarter}</th>)}</tr></thead>
              <tbody>
                {([["promoter_pct", "Promoter"], ["promoter_pledged_pct", "Pledged (of promoter)"], ["fii_pct", "FII"], ["dii_pct", "DII"], ["public_pct", "Public"]] as const).map(([k, l]) => (
                  <tr key={k} className="border-t border-line"><td className="px-5 py-2.5 text-ink-2">{l}</td>{sh.map((s: any) => <td key={s.quarter} className="num px-3 text-right text-ink">{s[k].toFixed(2)}%</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

function Quality({ scores, km, c }: { scores: any; km: Record<string, any>; c: any }) {
  const comps = (scores?.long?.components || []).filter((x: any) => ["health", "efficiency", "moat", "governance"].includes(x.key));
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <Panel title="Business quality" subtitle="From the long-term engine: financial health, capital efficiency, competitive position and governance">
        {!scores ? <Skeleton className="h-40" /> : comps.map((x: any) => (
          <Disclosure key={x.key} title={x.name} right={<span className="flex w-32 items-center gap-2"><Meter value={x.score} /><span className={`num w-7 text-right text-xs font-semibold ${scoreTone(x.score).text}`}>{x.score === null ? "n/a" : Math.round(x.score)}</span></span>}>
            <KV rows={x.metrics.map((m: any) => ({ k: m.label, v: m.display, learn: m.learn_key, muted: m.score === null, title: m.explanation }))} />
            {x.missing?.length ? <p className="mt-2 text-[11px] text-warn">Missing: {x.missing.join(", ")}</p> : null}
          </Disclosure>
        ))}
      </Panel>
      <Panel title="Capital efficiency"><KV rows={metricRows(km, ["roe", "roce", "de", "fcf_cr", "promoter_pct", "pledge_pct"])} />
        <p className="mt-3 text-[11px] text-ink-3">Moat, management and governance ratings are used only when supplied by your research inputs; they are never inferred. {c.confidence.missing?.length ? `Missing here: ${c.confidence.missing.join(", ")}.` : ""}</p>
      </Panel>
    </div>
  );
}

function Risk({ c, scores }: { c: any; scores: any }) {
  const d = c.downside_risk;
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <ScorePanel title="Risk assessment (higher is riskier)" result={scores?.risk} invert />
      <div className="space-y-5">
        <Panel title={<span className="flex items-center gap-1.5">Downside risk <LearnMore k="var" /></span>}>
          {d.available ? (
            <>
              <div className="grid grid-cols-3 gap-4">
                <Stat label={`95% VaR · ${d.horizon_days}d`} value={<span className="text-down">{pct(d.historical_var95_pct, 1)}</span>} />
                <Stat label="Expected shortfall" value={<span className="text-down">{pct(d.expected_shortfall_pct, 1)}</span>} />
                <Stat label="Worst window" value={<span className="text-down">{pct(d.worst_period_pct, 1)}</span>} />
              </div>
              <p className="mt-4 text-xs leading-relaxed text-ink-2">{d.explanation}</p>
              <p className="mt-2 text-[11px] text-ink-3">{d.method}</p>
            </>
          ) : <p className="text-xs text-ink-3">{d.reason}</p>}
        </Panel>
        <Panel title="Bear case"><Bullets items={c.bear_case} tone="down" /></Panel>
        <Panel title="Limitations"><Bullets items={c.confidence.limitations} tone="warn" /></Panel>
      </div>
    </div>
  );
}

function Model({ sym }: { sym: string }) {
  const [model, setModel] = useState<"logistic" | "gradient_boosting">("logistic");
  const { data: p, error } = useApi<any>(`/api/stocks/${sym}/prediction?model=${model}`);
  return (
    <Panel title="Statistical model estimate" subtitle="A probability from a model validated out of sample. Always read it with the model's track record."
      actions={<Segmented value={model} onChange={setModel} size="sm" options={[{ value: "logistic", label: "Logistic" }, { value: "gradient_boosting", label: "Gradient boosting" }]} />}>
      {error ? <p className="text-xs text-down">{error.message}</p> : !p ? <Skeleton className="h-32" /> : !p.available ? <p className="text-xs text-ink-3">{p.reason}</p> : (
        <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <div className="grid grid-cols-2 gap-x-4 gap-y-5">
            <Stat label={`P(up in ${p.horizon_days} sessions)`} value={`${Math.round(p.probability_up * 100)}%`} />
            <Stat label="Model confidence" value={<span className="capitalize">{p.confidence}</span>} />
            <Stat label="Expected volatility" value={pct(p.expected_volatility_pct, 1, false)} learn="volatility" />
            <Stat label="Downside (5th percentile)" value={<span className="text-down">{pct(p.downside_var95_pct, 1)}</span>} />
          </div>
          <div className="space-y-3 text-[13px]">
            <div className="rounded-lg border border-line bg-bg-2 px-4 py-3">
              <div className="text-xs text-ink-3">Return range: 10th · median · 90th percentile</div>
              <div className="num mt-1 text-[15px]"><span className="text-down">{pct(p.expected_return_range_pct.p10, 1)}</span> <span className="text-ink-3">·</span> {pct(p.expected_return_range_pct.median, 1)} <span className="text-ink-3">·</span> <span className="text-up">{pct(p.expected_return_range_pct.p90, 1)}</span></div>
              <div className="mt-1 text-[11px] text-ink-3">{p.expected_return_range_pct.basis}</div>
            </div>
            <p className="leading-relaxed text-ink-2">{p.explanation}</p>
            <p className={`rounded-lg border px-3 py-2 text-xs ${p.confidence === "low" ? "border-warn/25 bg-warn/[0.05] text-warn" : "border-line text-ink-2"}`}>
              Out-of-sample AUC {p.model_oos_auc} <LearnMore k="auc" /> · {p.model_verdict} · <Link href="/backtesting" className="underline">See validation</Link>
            </p>
          </div>
        </div>
      )}
    </Panel>
  );
}

function Formulas({ sym, only }: { sym: string; only?: string[] }) {
  const { data } = useApi<any>(`/api/stocks/${sym}/formulas`);
  const list = (data?.formulas || []).filter((f: any) => !only || only.includes(f.key));
  return (
    <Panel title="Formulas worked through with this company's numbers" subtitle="Formula, input values and calculated result. Amounts in ₹ crore.">
      {!data ? <Skeleton className="h-24" /> : list.length === 0 ? <p className="text-xs text-ink-3">No formulas available.</p> : (
        <div>
          {list.map((f: any, i: number) => (
            <Disclosure key={i} title={f.name} right={<span className="num text-[13px] text-ink">{f.value === null || f.value === undefined ? "n/a" : `${Number(f.value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}${f.unit === "%" ? "%" : f.unit === "x" ? "×" : ""}`}</span>}>
              <div className="space-y-2 text-xs">
                <div><span className="eyebrow mr-2">Formula</span><code className="font-mono text-ink-2">{f.formula}</code></div>
                <div><span className="eyebrow mr-2">Inputs</span><code className="font-mono text-ink">{f.substituted}</code></div>
                <p className="leading-relaxed text-ink-2">{f.interpretation}</p>
                {f.caveat ? <p className="text-warn">{f.caveat}</p> : null}
                <LearnMore k={f.key === "obi" ? "obi" : f.key === "rr" ? "risk_reward" : f.key} label="Learn more" />
              </div>
            </Disclosure>
          ))}
        </div>
      )}
    </Panel>
  );
}

function Financials({ sym }: { sym: string }) {
  const { data } = useApi<any>(`/api/stocks/${sym}/financials`);
  if (!data) return <Skeleton className="h-48 rounded-[14px]" />;
  const labels: [string, string][] = [["revenue", "Revenue"], ["ebit", "EBIT"], ["net_profit", "Net profit"], ["eps", "EPS (₹)"], ["operating_cash_flow", "Operating cash flow"], ["capex", "Capex"], ["total_debt", "Debt"], ["equity", "Equity"]];
  const rows = labels.map(([k, l]) => ({ k, l, vals: data.annual.map((a: any) => a[k]) }));
  return (
    <Panel title="Financial statements" subtitle={data.unit} actions={<DataBadge meta={data.meta} compact />} bodyClass="p-0">
      {data.annual.length === 0 ? <EmptyState title="No financial statements" body={data.meta?.note} /> : (
        <DataTable rows={rows} rowKey={(r) => r.k} caption="Annual financials"
          columns={[{ key: "m", header: "Metric", cell: (r) => <span className="text-ink-2">{r.l}</span> },
            ...data.annual.map((a: any, i: number) => ({ key: String(a.fiscal_year), header: `FY${String(a.fiscal_year).slice(2)}`, align: "right" as const, cell: (r: any) => <span className="num">{inr(r.vals[i], r.k === "eps" ? 2 : 0)}</span> }))]} />
      )}
    </Panel>
  );
}

function StockSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      <div className="flex justify-between"><div className="space-y-2"><Skeleton className="h-7 w-72" /><Skeleton className="h-4 w-56" /></div><Skeleton className="h-12 w-40" /></div>
      <div className="grid gap-5 xl:grid-cols-[1fr_380px]"><Skeleton className="h-[480px] rounded-[14px]" /><Skeleton className="h-[480px] rounded-[14px]" /></div>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<StockSkeleton />}><StockPage /></Suspense>;
}
