"use client";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useApi } from "@/lib/api";
import { crore, inr } from "@/lib/format";
import { LearnMore } from "@/components/LearnMore";
import { BulletList, DataBadge, ErrorBox, Loading, PageHeader, ScoreChip, Section, SymbolLink } from "@/components/ui";

function Compare() {
  const sp = useSearchParams();
  const [syms, setSyms] = useState<string[]>([]);
  const [pick, setPick] = useState("");
  const { data: uni } = useApi<any>("/api/universe?limit=500");
  useEffect(() => {
    const init = (sp.get("symbols") || "").split(",").filter(Boolean).map((s) => s.toUpperCase());
    setSyms(init.length ? init.slice(0, 5) : ["NIVEL", "TAPEN", "ARVEX"]);
  }, [sp]);
  const path = syms.length >= 2 ? `/api/compare?symbols=${syms.join(",")}` : null;
  const { data, error, loading } = useApi<any>(path);
  const add = () => { if (pick && !syms.includes(pick) && syms.length < 5) setSyms([...syms, pick]); setPick(""); };

  return (
    <div className="space-y-5">
      <PageHeader title="Compare stocks" subtitle="Up to five companies side by side. Which one looks stronger depends on your horizon, so every horizon is scored separately." />
      <div className="card flex flex-wrap items-center gap-2 p-4">
        {syms.map((s) => (
          <span key={s} className="flex items-center gap-1 rounded-full border border-line bg-surface-2 px-3 py-1 text-sm">
            {s}<button onClick={() => setSyms(syms.filter((x) => x !== s))} className="text-ink-3 hover:text-down-ink" aria-label={`Remove ${s}`}>✕</button>
          </span>
        ))}
        {syms.length < 5 ? (
          <div className="flex gap-2">
            <select value={pick} onChange={(e) => setPick(e.target.value)} className="rounded-md border border-line bg-bg px-2 py-1 text-sm" aria-label="Add a stock">
              <option value="">Add a stock…</option>
              {(uni?.rows || []).filter((r: any) => !syms.includes(r.symbol)).map((r: any) => <option key={r.symbol} value={r.symbol}>{r.symbol}: {r.name}</option>)}
            </select>
            <button onClick={add} className="rounded-md bg-accent/20 px-3 py-1 text-sm hover:bg-accent/30">Add</button>
          </div>
        ) : <span className="text-xs text-ink-3">Maximum of five stocks</span>}
      </div>
      {syms.length < 2 ? <p className="text-sm text-ink-3">Pick at least two stocks.</p> : error ? <ErrorBox error={error} /> : loading && !data ? <Loading /> : data ? (
        <>
          <Section title="Verdict" right={<DataBadge status={data.data_status[0]} compact />}>
            <p className="text-sm text-ink">{data.summary}</p>
            <div className="mt-3"><BulletList items={data.narrative} /></div>
          </Section>
          <Section title="Side by side" subtitle="▲ marks the best value for each metric">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-xs text-ink-3">
                    <th className="py-2 font-normal">Metric</th>
                    {data.companies.map((c: any) => <th key={c.symbol} className="py-2 text-right font-normal"><div className="flex justify-end"><SymbolLink symbol={c.symbol} name={c.name} /></div></th>)}
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-b border-line/60"><td className="py-1.5 text-ink-2">Price</td>{data.companies.map((c: any) => <td key={c.symbol} className="num text-right">₹{inr(c.price, 2)}</td>)}</tr>
                  <tr className="border-b border-line/60"><td className="py-1.5 text-ink-2">Market cap</td>{data.companies.map((c: any) => <td key={c.symbol} className="num text-right">{crore(c.market_cap_cr)}</td>)}</tr>
                  <tr className="border-b border-line/60"><td className="py-1.5 text-ink-2">Sector</td>{data.companies.map((c: any) => <td key={c.symbol} className="text-right text-xs text-ink-2">{c.sector}</td>)}</tr>
                  {data.metrics.map((m: any) => (
                    <tr key={m.key} className="border-b border-line/60">
                      <td className="py-1.5 text-ink-2"><span className="flex items-center gap-1">{m.label} <LearnMore k={m.learn_key} /><span className="text-[10px] text-ink-3">({m.better} is better)</span></span></td>
                      {data.symbols.map((s: string) => (
                        <td key={s} className={`num text-right ${m.best === s ? "font-semibold text-up-ink" : m.values[s] === null ? "text-ink-3" : ""}`}>
                          {m.values[s] === null ? "n/a" : inr(m.values[s], 2)}{m.best === s ? " ▲" : ""}
                        </td>
                      ))}
                    </tr>
                  ))}
                  {["intraday", "swing", "medium", "long", "risk"].map((h) => (
                    <tr key={h} className="border-b border-line/60">
                      <td className="py-1.5 capitalize text-ink-2">{h === "risk" ? "Risk score (higher = riskier)" : `${h} score`}</td>
                      {data.symbols.map((s: string) => <td key={s} className="text-right"><ScoreChip value={data.scores[s][h]} invert={h === "risk"} /></td>)}
                    </tr>
                  ))}
                  <tr><td className="py-1.5 text-ink-2">Metrics won</td>{data.symbols.map((s: string) => <td key={s} className="num text-right">{data.wins[s]}</td>)}</tr>
                </tbody>
              </table>
            </div>
          </Section>
        </>
      ) : null}
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<Loading />}><Compare /></Suspense>;
}
