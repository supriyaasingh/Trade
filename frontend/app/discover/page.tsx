"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { qs, useApi } from "@/lib/api";
import { crore, inr } from "@/lib/format";
import { Breakdown } from "@/components/Breakdown";
import { Filters, FilterState, emptyFilters, filterParams } from "@/components/Filters";
import { LearnMore } from "@/components/LearnMore";
import { BulletList, Change, Collapsible, DataBadge, ErrorBox, Loading, PageHeader, ScoreChip, SymbolLink, Tabs } from "@/components/ui";

const SCANNERS = [
  { value: "unusual-buying", label: "Unusual buying interest" },
  { value: "low-price-potential", label: "Low price, high potential" },
  { value: "future-nifty", label: "Future NIFTY candidates" },
  { value: "emerging-growth", label: "Emerging growth" },
  { value: "breakouts", label: "Breakout watch" },
] as const;
type ScannerName = (typeof SCANNERS)[number]["value"];

function Discover() {
  const sp = useSearchParams();
  const router = useRouter();
  const scanner = (sp.get("scanner") as ScannerName) || "unusual-buying";
  const [filters, setFilters] = useState<FilterState>(emptyFilters);
  const { data, error, loading, reload } = useApi<any>(`/api/scanners/${scanner}${qs({ ...filterParams(filters), limit: 50 })}`);

  return (
    <div className="space-y-5">
      <PageHeader title="Stock discovery" subtitle="Each scanner explains why a stock appears and what argues against it. A low price, a high order count or social-media popularity never qualifies a stock on its own." />
      <Tabs value={scanner} onChange={(v) => router.replace(`/discover?scanner=${v}`)} options={SCANNERS.map((s) => ({ value: s.value, label: s.label }))} />
      {data ? <p className="text-sm text-ink-2">{data.description}</p> : null}
      <Filters value={filters} onChange={setFilters} />
      {error ? <ErrorBox error={error} retry={reload} /> : loading && !data ? <Loading /> : (
        <div className="space-y-3">
          {data?.results.length === 0 ? <p className="card p-6 text-sm text-ink-3">No stocks match these filters.</p> : null}
          {data?.results.map((r: any) => <ResultCard key={r.symbol} r={r} scanner={scanner} />)}
        </div>
      )}
    </div>
  );
}

function ResultCard({ r, scanner }: { r: any; scanner: ScannerName }) {
  const horizon = scanner === "unusual-buying" || scanner === "breakouts" ? "swing" : scanner === "emerging-growth" || scanner === "future-nifty" ? "long" : "medium";
  return (
    <article className="card fade-in p-4">
      <div className="flex flex-wrap items-start gap-4">
        <div className="flex items-center gap-3">
          <ScoreChip value={r.score} />
          <SymbolLink symbol={r.symbol} name={r.name} horizon={horizon} />
        </div>
        <div className="text-xs text-ink-3">{r.sector} · <span className="capitalize">{r.cap_tier}</span> cap · {crore(r.market_cap_cr)}</div>
        <div className="ml-auto flex items-center gap-3 text-sm">
          <span className="num">₹{inr(r.price, 2)}</span>
          <Change value={r.change_pct} />
          <DataBadge status={r.data_status} asOf={r.as_of} compact />
        </div>
      </div>
      {r.signals?.length ? (
        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
          {r.signals.map((s: any) => (
            <div key={s.label} className="rounded-md border border-line bg-bg px-2 py-1.5">
              <div className="flex items-center gap-1 text-[10px] text-ink-3">{s.label}<LearnMore k={s.learn_key} /></div>
              <div className="num mt-0.5 text-xs text-ink">{s.display}</div>
            </div>
          ))}
        </div>
      ) : null}
      <div className="mt-3 grid gap-4 md:grid-cols-2">
        <div>
          <div className="mb-1 text-[11px] uppercase tracking-wider text-ink-3">Why it appears</div>
          <BulletList items={r.reasons.slice(0, 4)} tone="up" />
        </div>
        <div>
          <div className="mb-1 text-[11px] uppercase tracking-wider text-ink-3">Cautions</div>
          <BulletList items={r.cautions.slice(0, 4)} tone="warn" />
        </div>
      </div>
      {r.anomalies?.length ? (
        <div className="mt-3 rounded-md border border-down/30 bg-down/10 p-3 text-xs text-down-ink">
          ⚠ Order-book anomaly detected ({r.anomalies.length}). Heuristic only: it cannot prove intent.
        </div>
      ) : null}
      <div className="mt-3 space-y-2">
        {r.obi_formula ? (
          <Collapsible title={<span className="text-xs">How OBI was calculated</span>}>
            <div className="space-y-1 text-xs">
              <code className="block font-mono text-ink-2">{r.obi_formula.formula}</code>
              <code className="block font-mono text-ink">{r.obi_formula.substituted}</code>
              <p className="text-ink-2">{r.obi_formula.interpretation}</p>
              <p className="text-warn">{r.obi_formula.caveat}</p>
            </div>
          </Collapsible>
        ) : null}
        {r.breakdown ? (
          <Collapsible title={<span className="text-xs">Score breakdown: every metric, weight and reason</span>}>
            <Breakdown result={r.breakdown} />
          </Collapsible>
        ) : null}
      </div>
    </article>
  );
}

export default function Page() {
  return <Suspense fallback={<Loading />}><Discover /></Suspense>;
}
