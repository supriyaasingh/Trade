"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowRight, CalendarDays } from "lucide-react";
import { useApi } from "@/lib/api";
import { compact, inr, num } from "@/lib/format";
import { AreaChart, DivergingBars, Sparkline } from "@/components/charts";
import { LearnMore } from "@/components/LearnMore";
import {
  DataBadge, DataNotice, Delta, EmptyState, ErrorState, LoadingPanel, Meter, PageHeader, Panel, ResearchStatus, Score, Segmented, Skeleton,
} from "@/components/ui";

const MAIN = ["NIFTY 50", "BANK NIFTY", "SENSEX", "NIFTY NEXT 50"];
const RANGES = ["1D", "1W", "1M", "3M", "1Y", "5Y"] as const;
type Range = (typeof RANGES)[number];

export default function Overview() {
  const { data, error, loading, reload } = useApi<any>("/api/market/overview");
  const [index, setIndex] = useState("NIFTY 50");
  if (error) return <ErrorState error={error} retry={reload} />;
  if (loading && !data) return <OverviewSkeleton />;
  if (!data) return null;
  const idx = MAIN.map((n) => data.indices.find((i: any) => i.name === n)).filter(Boolean);
  const today = new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Kolkata" });

  return (
    <div className="space-y-5">
      <PageHeader title="Overview" description={today} meta={<DataBadge meta={data.indices_meta} />} />
      <DataNotice meta={data.indices_meta} />

      {/* Index strip */}
      <section className="panel fade-in grid grid-cols-2 divide-line overflow-hidden md:grid-cols-4 md:divide-x" aria-label="Indices">
        {idx.map((i: any, k: number) => (
          <button key={i.name} onClick={() => setIndex(i.name)} aria-pressed={index === i.name}
            className={`flex items-end justify-between gap-3 px-5 py-4 text-left transition-colors hover:bg-raised/40 ${k < 2 ? "border-b border-line md:border-b-0" : ""} ${k % 2 === 0 ? "border-r border-line md:border-r-0" : ""} ${index === i.name ? "bg-raised/50" : ""}`}>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-xs text-ink-3">{index === i.name ? <span className="h-1.5 w-1.5 rounded-full bg-accent" /> : null}{i.name}</div>
              <div className="num mt-1.5 text-lg font-semibold text-ink">{num(i.value, 2)}</div>
              <Delta value={i.change_pct} className="text-xs" />
            </div>
            <div className="hidden sm:block"><Sparkline values={i.history.slice(-60)} width={80} height={30} label={i.name} /></div>
          </button>
        ))}
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
        <IndexChart name={index} />
        <div className="space-y-5">
          <BreadthPanel b={data.breadth} meta={data.breadth_meta} />
          <SentimentPanel s={data.sentiment} />
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Sector performance" subtitle="Average change today across covered stocks"
          actions={<span className="text-[11px] text-ink-3">Hover for 21-day return</span>}>
          <DivergingBars rows={data.sectors.map((s: any) => ({ label: s.sector, value: s.avg_change_pct, sub: `${s.count} stocks · 21-day ${s.avg_return_21d?.toFixed(1)}%` }))} />
        </Panel>
        <Opportunities />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <IdeaList title="Unusual buying activity" learn="obi" href="/intraday?tab=unusual" rows={data.unusual_buying}
          note="Pending-order and volume signals. Imbalance shows intent, not proof." />
        <IdeaList title="Undervalued companies" learn="pe" href="/undervalued" rows={data.undervalued}
          note="Valuation blended with fundamentals ≥ 55 and moderate risk." />
        <Panel title="Upcoming corporate events" subtitle="Results, dividends and meetings" actions={<DataBadge meta={data.events_meta} compact />} bodyClass="px-5 py-2">
          {data.events.length === 0 ? <EmptyState title="No upcoming events" body={data.events_meta?.note} icon={<CalendarDays size={18} />} /> : (
            <ul className="divide-y divide-line">
              {data.events.slice(0, 7).map((e: any, i: number) => {
                const d = new Date(e.date);
                return (
                  <li key={i} className="flex items-center gap-3 py-2.5">
                    <div className="w-10 shrink-0 text-center">
                      <div className="text-[10px] uppercase text-ink-3">{d.toLocaleDateString("en-IN", { month: "short" })}</div>
                      <div className="num text-[15px] font-semibold leading-tight text-ink">{d.getDate()}</div>
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-[13px] text-ink">{e.title}</div>
                      <div className="text-[11px] capitalize text-ink-3">{String(e.kind).replace(/_/g, " ")}</div>
                    </div>
                    {e.symbol ? <Link href={`/stock/${e.symbol}`} className="text-xs font-medium text-accent-ink hover:underline">{e.symbol}</Link> : null}
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  );
}

function IndexChart({ name }: { name: string }) {
  const [range, setRange] = useState<Range>("1M");
  const { data, error, loading } = useApi<any>(`/api/market/index?name=${encodeURIComponent(name)}&range=${range}`);
  const points = useMemo(() => (data?.points || []).map((p: any) => ({ t: p.t, value: p.c })), [data]);
  const last = points[points.length - 1]?.value;
  return (
    <Panel bodyClass="px-5 pb-4 pt-4" className="min-h-[440px]">
      <AreaChart points={points} height={340} intraday={range === "1D"}
        header={(h) => (
          <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2 text-xs text-ink-3">{name}{data ? <DataBadge meta={data.meta} staleness={data.staleness} compact /> : null}</div>
              <div className="mt-1 flex items-baseline gap-3">
                <span className="num text-[26px] font-semibold tracking-tight text-ink">{h ? num(h.value, 2) : last !== undefined ? num(last, 2) : "—"}</span>
                <Delta value={h ? h.change : data?.change_pct} className="text-sm" />
                <span className="text-xs text-ink-3">{h ? h.label : `${range} change`}</span>
              </div>
            </div>
            <Segmented value={range} onChange={setRange} options={RANGES.map((r) => ({ value: r, label: r }))} size="sm" />
          </div>
        )} />
      {error ? <p className="text-xs text-down">{error.message}</p> : null}
      {!loading && data && points.length < 2 ? (
        <div className="-mt-[340px] flex h-[340px] items-center justify-center">
          <EmptyState title={`No ${range} data`} body={data.meta?.note || "This range is not available from the current data source."} />
        </div>
      ) : null}
      {data && range === "5Y" && !data.covers_full_range && points.length > 1 ? (
        <p className="mt-1 text-[11px] text-ink-3">The source has less than five years of history; the chart shows everything available.</p>
      ) : null}
    </Panel>
  );
}

function BreadthPanel({ b, meta }: { b: any; meta: any }) {
  return (
    <Panel title={<span className="flex items-center gap-1.5">Market breadth <LearnMore k="breadth" /></span>} actions={<DataBadge meta={meta} compact />}>
      {!b ? <p className="text-xs text-ink-3">{meta?.note || "Breadth unavailable."}</p> : (
        <>
          <div className="flex items-baseline justify-between text-xs">
            <span><span className="num text-[15px] font-semibold text-up">{b.advancers}</span> <span className="text-ink-3">advancing</span></span>
            <span><span className="text-ink-3">declining</span> <span className="num text-[15px] font-semibold text-down">{b.decliners}</span></span>
          </div>
          <div className="mt-2.5 flex h-1.5 gap-[2px] overflow-hidden rounded-full" title={`${b.advancers} advancing · ${b.unchanged} unchanged · ${b.decliners} declining`}>
            <div className="bg-up" style={{ flex: b.advancers || 0.0001 }} />
            {b.unchanged ? <div className="bg-ink-3" style={{ flex: b.unchanged }} /> : null}
            <div className="bg-down" style={{ flex: b.decliners || 0.0001 }} />
          </div>
          <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-3.5 text-xs">
            <BStat k="Above 50-day EMA" v={`${b.pct_above_ema50.toFixed(0)}%`} />
            <BStat k="Above 200-day EMA" v={`${b.pct_above_ema200.toFixed(0)}%`} />
            <BStat k="52-week highs / lows" v={`${b.new_highs_52w} / ${b.new_lows_52w}`} />
            <BStat k="Traded value" v={`₹${compact(b.total_traded_value)}`} />
          </dl>
        </>
      )}
    </Panel>
  );
}
const BStat = ({ k, v }: { k: string; v: string }) => <div><dt className="text-ink-3">{k}</dt><dd className="num mt-0.5 text-[13px] text-ink">{v}</dd></div>;

function SentimentPanel({ s }: { s: any }) {
  return (
    <Panel title="Market sentiment" subtitle="Composite of breadth, trend and momentum">
      <div className="flex items-baseline gap-2">
        <span className="num text-[28px] font-semibold leading-none text-ink">{s.score?.toFixed(0) ?? "—"}</span>
        <span className="text-xs text-ink-3">/ 100</span>
        <span className="ml-auto rounded-md border border-line-2 px-2 py-0.5 text-xs text-ink">{s.label}</span>
      </div>
      <div className="mt-4 space-y-2.5">
        {s.components.map((c: any) => (
          <div key={c.name} title={c.detail} className="grid grid-cols-[1fr_80px_28px] items-center gap-3 text-xs">
            <span className="truncate text-ink-2">{c.name}<span className="text-ink-3"> · {Math.round(c.weight * 100)}%</span></span>
            <Meter value={c.score} />
            <span className="num text-right text-ink">{c.score?.toFixed(0)}</span>
          </div>
        ))}
      </div>
      <p className="mt-3 text-[11px] text-ink-3">{s.method}</p>
    </Panel>
  );
}

function Opportunities() {
  const { data, error } = useApi<any>("/api/screener?horizon=medium&limit=40");
  const rows = (data?.rows || []).filter((r: any) => r.status.code !== "avoid").slice(0, 6);
  return (
    <Panel title="AI-discovered opportunities" subtitle="Highest medium-term research scores. Rankings, not probabilities of profit."
      actions={<Link href="/discover?h=medium" className="inline-flex items-center gap-1 text-xs text-accent-ink hover:underline">Open screener <ArrowRight size={12} /></Link>} bodyClass="px-5 py-1">
      {error ? <p className="py-4 text-xs text-down">{error.message}</p> : !data ? <div className="space-y-3 py-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-10" />)}</div> : rows.length === 0 ? <EmptyState title="Nothing qualifies right now" /> : (
        <ul className="divide-y divide-line">
          {rows.map((r: any) => (
            <li key={r.symbol}>
              <Link href={`/stock/${r.symbol}?horizon=medium`} className="flex items-center gap-4 py-3 hover:opacity-90">
                <div className="w-28 min-w-0 shrink-0">
                  <div className="text-[13px] font-semibold text-ink">{r.symbol}</div>
                  <div className="truncate text-[11px] text-ink-3">{r.sector}</div>
                </div>
                <p className="hidden min-w-0 flex-1 truncate text-xs text-ink-2 sm:block">{r.strength || r.name}</p>
                <div className="ml-auto flex shrink-0 items-center gap-4">
                  <ResearchStatus code={r.status.code} label={r.status.label} short />
                  <Score value={r.score} />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function IdeaList({ title, rows, note, href, learn }: { title: string; rows: any[]; note: string; href: string; learn: string }) {
  return (
    <Panel title={<span className="flex items-center gap-1.5">{title} <LearnMore k={learn} /></span>} subtitle={note}
      actions={<Link href={href} className="inline-flex items-center gap-1 text-xs text-accent-ink hover:underline">View all <ArrowRight size={12} /></Link>} bodyClass="px-5 py-1">
      {rows.length === 0 ? <EmptyState title="Nothing qualifies right now" /> : (
        <ul className="divide-y divide-line">
          {rows.slice(0, 5).map((r) => (
            <li key={r.symbol}>
              <Link href={`/stock/${r.symbol}`} className="block py-3">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-[13px] font-semibold text-ink">{r.symbol}</span>
                  <span className="text-xs"><span className="num text-ink-2">₹{inr(r.price, 2)}</span> <Delta value={r.change_pct} /></span>
                </div>
                <div className="mt-1 flex items-center gap-3">
                  <p className="min-w-0 flex-1 truncate text-xs text-ink-3">{(r.reasons || [])[0]}</p>
                  <Score value={r.score} />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function OverviewSkeleton() {
  return (
    <div className="space-y-5" aria-busy="true">
      <Skeleton className="h-8 w-48" />
      <Skeleton className="h-[92px] w-full rounded-[14px]" />
      <div className="grid gap-5 xl:grid-cols-[1fr_360px]"><Skeleton className="h-[440px] rounded-[14px]" /><LoadingPanel rows={6} /></div>
    </div>
  );
}

