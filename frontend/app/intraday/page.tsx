"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { FilterButton, ScreenFilters, ScreenerFilterPanel, ScreenerResults, activeCount, emptyScreen, useScreener } from "@/components/Screener";
import { ScannerView, SetupsNote } from "@/components/ScannerView";
import { PageHeader, Tabs } from "@/components/ui";

function Intraday() {
  const sp = useSearchParams();
  const router = useRouter();
  const tab = (sp.get("tab") as "setups" | "unusual") || "setups";
  const [f, setF] = useState<ScreenFilters>(emptyScreen);
  const [open, setOpen] = useState(false);
  const { data, error, loading, reload } = useScreener("intraday", f);
  return (
    <div className="space-y-5">
      <PageHeader title="Intraday Scanner" description="Session setups from price vs VWAP, momentum, volume and order flow, plus unusual buying interest with spoofing checks." />
      <Tabs value={tab} onChange={(v) => router.replace(`/intraday?tab=${v}`)} options={[{ value: "setups", label: "Setups" }, { value: "unusual", label: "Unusual buying" }]} />
      {tab === "setups" ? (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <FilterButton count={activeCount(f)} open={open} onClick={() => setOpen(!open)} />
            <div className="min-w-0 flex-1"><SetupsNote status={data?.rows?.[0]?.data_status} /></div>
          </div>
          {open ? <ScreenerFilterPanel value={f} onChange={setF} sectors={data?.sectors || []} caps={data?.cap_tiers || []} onClose={() => setOpen(false)} /> : null}
          <ScreenerResults data={data} error={error} loading={loading} reload={reload} horizon="intraday" />
        </>
      ) : (
        <ScannerView name="unusual-buying"
          intro="Order book imbalance (OBI) compares pending buy and sell quantity: OBI = (buy qty − sell qty) / (buy qty + sell qty). Order count, order quantity, traded quantity and traded value are shown separately, because each tells a different story. Pending orders can be cancelled, so imbalance is intent, not proof." />
      )}
    </div>
  );
}
export default function Page() { return <Suspense><Intraday /></Suspense>; }
