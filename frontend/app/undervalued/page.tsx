"use client";
import { ScannerView } from "@/components/ScannerView";
import { PageHeader } from "@/components/ui";

export default function Undervalued() {
  return (
    <div className="space-y-5">
      <PageHeader title="Undervalued Gems" description="Companies whose valuation looks low relative to their growth, quality and history." />
      <ScannerView name="low-price-potential"
        intro={<>A low share price is not the same as a low valuation. A ₹40 share can be expensive and a ₹4,000 share cheap: what matters is the price relative to earnings, book value and cash flow, alongside market cap, enterprise value and shares outstanding, all shown in the evidence panel. Value traps exist: cheap stocks are often cheap for a reason, so read the cautions.</>} />
    </div>
  );
}
