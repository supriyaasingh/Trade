"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { qs, useApi } from "@/lib/api";
import { crore, inr, pct } from "@/lib/format";
import { Filters, FilterState, emptyFilters, filterParams } from "@/components/Filters";
import { LearnMore } from "@/components/LearnMore";
import { HORIZON_OPTS, Plan, Scenarios } from "@/components/Plans";
import { Change, DataBadge, ErrorBox, Loading, PageHeader, ScoreBar, ScoreChip, StatusPill, SymbolLink, Tabs } from "@/components/ui";

type H = (typeof HORIZON_OPTS)[number]["value"];

const ABOUT: Record<H, string> = {
  intraday: "Price vs VWAP and EMA 9/21 (25%), volume (20%), momentum (15%), order flow and spread (15%), opening range and levels (10%), breadth and sector (10%), volatility (5%). Entries are generated only from fresh live data.",
  swing: "Trend EMA 20/50/200 (20%), momentum (15%), breakout pattern (15%), volume and delivery accumulation (15%), relative strength vs NIFTY (15%), valuation sanity (10%), earnings event risk (5%), sector (5%).",
  medium: "Revenue and profit growth (30%), ROE/ROCE (15%), valuation (15%), margins (10%), debt (10%), cash flow (10%), institutional change (5%), outlook and revisions (5%). Bull, base and bear scenarios.",
  long: "Growth (20%), financial health (20%), capital efficiency (15%), moat and industry (15%), valuation (15%), management and governance (10%), institutional participation (5%). Five-year business-value scenarios.",
};

function Engines() {
  const sp = useSearchParams();
  const router = useRouter();
  const h = (sp.get("h") as H) || "long";
  const [filters, setFilters] = useState<FilterState>(emptyFilters);
  const { data, error, loading, reload } = useApi<any>(`/api/engines/${h}${qs({ ...filterParams(filters), limit: 40 })}`);
  return (
    <div className="space-y-5">
      <PageHeader title="Horizon engines" subtitle="Four separate engines with different metrics and weights. The same stock can be a strong long-term compounder and a poor intraday trade." />
      <Tabs value={h} onChange={(v) => router.replace(`/engines?h=${v}`)} options={HORIZON_OPTS.map((o) => ({ ...o }))} />
      <div className="card p-4 text-sm text-ink-2"><span className="text-ink">How this engine scores:</span> {ABOUT[h]} <LearnMore k="ranking_score" label="Score vs probability" /></div>
      <Filters value={filters} onChange={setFilters} />
      {error ? <ErrorBox error={error} retry={reload} /> : loading && !data ? <Loading /> : (
        <div className="space-y-3">
          {data?.results.map((r: any) => <Row key={r.symbol} r={r} h={h} />)}
          {data?.results.length === 0 ? <p className="card p-6 text-sm text-ink-3">No stocks match.</p> : null}
        </div>
      )}
    </div>
  );
}

function Row({ r, h }: { r: any; h: H }) {
  return (
    <article className="card fade-in grid gap-4 p-4 lg:grid-cols-[220px_1fr_320px]">
      <div>
        <div className="flex items-center gap-3">
          <ScoreChip value={r.score} />
          <SymbolLink symbol={r.symbol} name={r.name} horizon={h} />
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-ink-3">
          <span className="num text-ink">₹{inr(r.price, 2)}</span><Change value={r.change_pct} />
        </div>
        <div className="mt-1 text-xs text-ink-3">{r.sector} · {crore(r.market_cap_cr)}</div>
        <div className="mt-2"><StatusPill code={r.status.code} label={r.status.label} /></div>
        <div className="mt-2 text-[11px] text-ink-3">±{r.uncertainty} · {r.confidence} confidence · risk {r.risk_score?.toFixed(0)}/100</div>
        <div className="mt-1"><DataBadge status={r.data_status} asOf={r.as_of} compact /></div>
      </div>
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-x-4 gap-y-2">
          {r.components.map((c: any) => <ScoreBar key={c.name} value={c.score} label={`${c.name} (${c.weight}%)`} />)}
        </div>
        {r.strengths.length ? <p className="text-xs text-up-ink">+ {r.strengths[0]}</p> : null}
        {r.weaknesses.length ? <p className="text-xs text-down-ink">− {r.weaknesses[0]}</p> : null}
      </div>
      <div className="rounded-lg border border-line bg-bg p-3 text-xs">
        {r.plan ? <Plan plan={r.plan} /> : r.scenarios ? <Scenarios s={r.scenarios} /> : null}
      </div>
    </article>
  );
}

export default function Page() {
  return <Suspense fallback={<Loading />}><Engines /></Suspense>;
}
