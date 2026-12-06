"use client";
import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ScannerView } from "@/components/ScannerView";
import { PageHeader, Tabs } from "@/components/ui";

function Future() {
  const sp = useSearchParams();
  const router = useRouter();
  const tab = (sp.get("tab") as "nifty" | "emerging") || "nifty";
  return (
    <div className="space-y-5">
      <PageHeader title="Future Leaders" description="Companies that could graduate to larger indices, and small companies with emerging growth." />
      <Tabs value={tab} onChange={(v) => router.replace(`/future-leaders?tab=${v}`)} options={[{ value: "nifty", label: "Potential NIFTY candidates" }, { value: "emerging", label: "Emerging growth" }]} />
      {tab === "nifty" ? (
        <ScannerView name="future-nifty" key="nifty"
          intro="Potential candidates only, not predicted inclusions. The entry threshold is approximated as 1.5× the smallest constituent's free-float market cap; NSE's semi-annual review also applies liquidity, impact-cost, F&O and listing-history rules."
          extra={(r) => r.years_to_threshold !== undefined && r.years_to_threshold !== null ? (
            <div className="rounded-lg border border-line bg-bg-2 px-3 py-2 text-xs text-ink-2">At its current profit growth, free-float market cap would reach today's threshold in about <span className="num text-ink">{r.years_to_threshold.toFixed(1)} years</span>. The threshold itself moves.</div>
          ) : null} />
      ) : (
        <ScannerView name="emerging-growth" key="emerging"
          intro="Small companies with accelerating revenue and profit. Small caps carry higher risk: thinner liquidity, wider spreads, governance gaps, sharper drawdowns and less analyst coverage. Size positions accordingly." />
      )}
    </div>
  );
}
export default function Page() { return <Suspense><Future /></Suspense>; }
