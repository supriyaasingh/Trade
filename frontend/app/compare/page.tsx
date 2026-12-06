"use client";
import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { X } from "lucide-react";
import { useApi } from "@/lib/api";
import { cr, inr } from "@/lib/format";
import { LearnMore } from "@/components/LearnMore";
import { Bullets, DataBadge, EmptyState, ErrorState, LoadingPanel, PageHeader, Panel, Score, SymbolCell, inputCls } from "@/components/ui";

function Compare() {
  const sp = useSearchParams();
  const router = useRouter();
  const [syms, setSyms] = useState<string[]>([]);
  const { data: uni } = useApi<any>("/api/universe?limit=500");
  useEffect(() => {
    const init = (sp.get("symbols") || "").split(",").filter(Boolean).map((s) => s.toUpperCase());
    setSyms(init.slice(0, 5));
  }, [sp]);
  const update = (next: string[]) => { setSyms(next); router.replace(`/compare?symbols=${next.join(",")}`); };
  const path = syms.length >= 2 ? `/api/compare?symbols=${syms.join(",")}` : null;
  const { data, error, loading } = useApi<any>(path);

  return (
    <div className="space-y-6">
      <PageHeader title="Compare stocks" description="Up to five companies side by side. Which one looks stronger depends on your horizon, so each horizon is scored separately." />
      <div className="panel flex flex-wrap items-center gap-2 p-4">
        {syms.map((s) => (
          <span key={s} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line-2 bg-raised px-3 text-[13px] font-medium">
            {s}<button onClick={() => update(syms.filter((x) => x !== s))} className="text-ink-3 hover:text-down" aria-label={`Remove ${s}`}><X size={13} /></button>
          </span>
        ))}
        {syms.length < 5 ? (
          <select value="" onChange={(e) => e.target.value && update([...syms, e.target.value])} className={`${inputCls} !h-8 w-64`} aria-label="Add a stock">
            <option value="">Add a stock…</option>
            {(uni?.rows || []).filter((r: any) => !syms.includes(r.symbol)).map((r: any) => <option key={r.symbol} value={r.symbol}>{r.symbol} · {r.name}</option>)}
          </select>
        ) : <span className="text-xs text-ink-3">Maximum of five stocks</span>}
      </div>
      {syms.length < 2 ? <div className="panel"><EmptyState title="Pick at least two stocks" body="Add stocks above, or use “Compare” on any stock page." /></div>
        : error ? <ErrorState error={error} /> : loading && !data ? <LoadingPanel rows={8} /> : data ? (
        <>
          <Panel title="Summary" actions={<DataBadge status={data.data_status[0]} compact />}>
            <p className="text-[13px] text-ink">{data.summary}</p>
            <div className="mt-3"><Bullets items={data.narrative} /></div>
          </Panel>
          <Panel title="Side by side" subtitle="The best value for each metric is highlighted" bodyClass="p-0">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-[13px]">
                <thead>
                  <tr className="text-[11px] uppercase tracking-wide text-ink-3">
                    <th className="sticky left-0 bg-bg-2 px-5 py-3 text-left font-medium">Metric</th>
                    {data.companies.map((c: any) => <th key={c.symbol} className="bg-bg-2 px-4 py-3 text-right font-medium normal-case tracking-normal"><div className="flex justify-end"><SymbolCell symbol={c.symbol} name={c.name} /></div></th>)}
                  </tr>
                </thead>
                <tbody>
                  <Row label="Price">{data.companies.map((c: any) => <td key={c.symbol} className="num px-4 text-right">₹{inr(c.price, 2)}</td>)}</Row>
                  <Row label="Market cap">{data.companies.map((c: any) => <td key={c.symbol} className="num px-4 text-right">{cr(c.market_cap_cr)}</td>)}</Row>
                  <Row label="Sector">{data.companies.map((c: any) => <td key={c.symbol} className="px-4 text-right text-xs text-ink-2">{c.sector}</td>)}</Row>
                  {data.metrics.map((m: any) => (
                    <Row key={m.key} label={<span className="flex items-center gap-1">{m.label} <LearnMore k={m.learn_key} /><span className="text-[10px] text-ink-3">{m.better} is better</span></span>}>
                      {data.symbols.map((s: string) => (
                        <td key={s} className={`num px-4 text-right ${m.best === s ? "font-semibold text-up" : m.values[s] === null ? "text-ink-3" : ""}`}>
                          {m.values[s] === null ? "n/a" : inr(m.values[s], 2)}
                        </td>
                      ))}
                    </Row>
                  ))}
                  {["intraday", "swing", "medium", "long", "risk"].map((h) => (
                    <Row key={h} label={<span className="capitalize">{h === "risk" ? "Risk score (higher is riskier)" : `${h} score`}</span>}>
                      {data.symbols.map((s: string) => <td key={s} className="px-4"><div className="flex justify-end"><Score value={data.scores[s][h]} invert={h === "risk"} /></div></td>)}
                    </Row>
                  ))}
                  <Row label="Metrics won">{data.symbols.map((s: string) => <td key={s} className="num px-4 text-right">{data.wins[s]}</td>)}</Row>
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      ) : null}
    </div>
  );
}

function Row({ label, children }: { label: React.ReactNode; children: React.ReactNode }) {
  return <tr className="border-t border-line"><td className="sticky left-0 bg-card px-5 py-2.5 text-ink-2">{label}</td>{children}</tr>;
}

export default function Page() {
  return <Suspense fallback={<LoadingPanel />}><Compare /></Suspense>;
}
