"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { pct } from "@/lib/format";
import { FilterButton, ScreenFilters, ScreenerFilterPanel, ScreenerResults, activeCount, emptyScreen, useScreener } from "@/components/Screener";
import { ScannerView, SetupsNote } from "@/components/ScannerView";
import { PageHeader, Tabs } from "@/components/ui";

function Swing() {
  const sp = useSearchParams();
  const router = useRouter();
  const tab = (sp.get("tab") as "setups" | "breakouts") || "setups";
  const [f, setF] = useState<ScreenFilters>(emptyScreen);
  const [open, setOpen] = useState(false);
  const { data, error, loading, reload } = useScreener("swing", f);
  return (
    <div className="space-y-5">
      <PageHeader title="Swing Trading" description="One-week to three-month setups: trend, momentum, relative strength, breakout structure and accumulation." />
      <Tabs value={tab} onChange={(v) => router.replace(`/swing?tab=${v}`)} options={[{ value: "setups", label: "Setups" }, { value: "breakouts", label: "Approaching breakout" }]} />
      {tab === "setups" ? (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <FilterButton count={activeCount(f)} open={open} onClick={() => setOpen(!open)} />
            <div className="min-w-0 flex-1"><SetupsNote status={data?.rows?.[0]?.data_status} /></div>
          </div>
          {open ? <ScreenerFilterPanel value={f} onChange={setF} sectors={data?.sectors || []} caps={data?.cap_tiers || []} onClose={() => setOpen(false)} /> : null}
          <ScreenerResults data={data} error={error} loading={loading} reload={reload} horizon="swing" />
        </>
      ) : (
        <ScannerView name="breakouts" intro="Stocks at or within a few percent of their prior 40-session high, with volume confirmation checked. A breakout that fails back below the level is a common trap."
          extra={(r) => r.distance_pct !== undefined ? (
            <div className="flex items-center justify-between rounded-lg border border-line bg-bg-2 px-3 py-2 text-xs">
              <span className="text-ink-3">{r.state === "broken_out" ? "Above the 40-session high by" : "Below the 40-session high by"}</span>
              <span className="num text-ink">{pct(Math.abs(r.distance_pct), 2, false)}</span>
            </div>
          ) : null} />
      )}
    </div>
  );
}
export default function Page() { return <Suspense><Swing /></Suspense>; }
