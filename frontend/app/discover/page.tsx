"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Search } from "lucide-react";
import { HORIZONS, Horizon } from "@/components/research";
import { FilterButton, ScreenFilters, ScreenerFilterPanel, ScreenerResults, activeCount, emptyScreen, useScreener } from "@/components/Screener";
import { LearnMore } from "@/components/LearnMore";
import { DataNotice, PageHeader, Tabs, inputCls } from "@/components/ui";

const ABOUT: Record<Horizon, string> = {
  intraday: "Price vs VWAP and EMA 9/21 25% · volume 20% · momentum 15% · order flow and spread 15% · opening range 10% · breadth and sector 10% · volatility 5%. Entries require fresh live data.",
  swing: "Trend EMA 20/50/200 20% · momentum 15% · breakout 15% · volume and delivery 15% · relative strength 15% · valuation sanity 10% · event risk 5% · sector 5%.",
  medium: "Revenue and profit growth 30% · ROE/ROCE 15% · valuation 15% · margins 10% · debt 10% · cash flow 10% · institutional change 5% · outlook 5%.",
  long: "Growth 20% · financial health 20% · capital efficiency 15% · moat and industry 15% · valuation 15% · management and governance 10% · institutional participation 5%.",
};

function Discover() {
  const sp = useSearchParams();
  const router = useRouter();
  const h = (sp.get("h") as Horizon) || "long";
  const [f, setF] = useState<ScreenFilters>(emptyScreen);
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const { data, error, loading, reload } = useScreener(h, f);
  const meta = data?.rows?.[0] ? { source: "", status: data.rows[0].data_status, as_of: data.rows[0].as_of } : null;

  return (
    <div className="space-y-5">
      <PageHeader title="AI Stock Discovery" description="Screen the universe on fundamentals, valuation and flow, ranked by the research engine for your investment horizon." />
      <Tabs value={h} onChange={(v) => router.replace(`/discover?h=${v}`)} options={HORIZONS.map((o) => ({ value: o.value, label: o.label }))} />
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-xs">
          <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-3" />
          <input className={`${inputCls} pl-9`} placeholder="Filter by name, symbol or sector" value={text} onChange={(e) => setText(e.target.value)} aria-label="Filter results" />
        </div>
        <FilterButton count={activeCount(f)} open={open} onClick={() => setOpen(!open)} />
        <p className="flex min-w-0 flex-1 items-center gap-1.5 text-xs text-ink-3"><span className="truncate" title={ABOUT[h]}>{ABOUT[h]}</span><LearnMore k="ranking_score" /></p>
      </div>
      {open ? <ScreenerFilterPanel value={f} onChange={setF} sectors={data?.sectors || []} caps={data?.cap_tiers || []} onClose={() => setOpen(false)} /> : null}
      <DataNotice meta={meta as any} />
      <ScreenerResults data={data} error={error} loading={loading} reload={reload} horizon={h} text={text} />
    </div>
  );
}

export default function Page() {
  return <Suspense><Discover /></Suspense>;
}
