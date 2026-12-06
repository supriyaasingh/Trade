"use client";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, useApi } from "@/lib/api";
import { inr, pct } from "@/lib/format";
import { AllocationBar } from "@/components/charts";
import { BulletList, Change, DataBadge, ErrorBox, Loading, PageHeader, Section, SymbolLink } from "@/components/ui";

function Portfolio() {
  const sp = useSearchParams();
  const list = useApi<any[]>("/api/portfolios");
  const [pid, setPid] = useState<number | null>(null);
  const [name, setName] = useState("");
  useEffect(() => { if (pid === null && list.data?.length) setPid(list.data[0].id); }, [list.data, pid]);
  const create = async () => {
    const p = await api<any>("/api/portfolios", { method: "POST", body: JSON.stringify({ name: name || "My paper portfolio" }) });
    setName(""); await list.reload(); setPid(p.id);
  };
  return (
    <div className="space-y-5">
      <PageHeader title="Paper portfolio" subtitle="Track virtual positions, allocation, concentration and risk. StockMind never places real orders." />
      <div className="card flex flex-wrap items-center gap-2 p-4">
        {list.data?.map((p) => (
          <button key={p.id} onClick={() => setPid(p.id)} className={`rounded-md border px-3 py-1 text-sm ${pid === p.id ? "border-accent bg-accent/20" : "border-line text-ink-2"}`}>{p.name}</button>
        ))}
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="New portfolio name" className="rounded-md border border-line bg-bg px-2 py-1 text-sm" />
        <button onClick={create} className="rounded-md bg-accent/20 px-3 py-1 text-sm hover:bg-accent/30">Create</button>
      </div>
      {list.error ? <ErrorBox error={list.error} /> : pid ? <PortfolioView pid={pid} addSymbol={sp.get("add") || ""} /> : <p className="text-sm text-ink-3">Create a portfolio to start.</p>}
    </div>
  );
}

function PortfolioView({ pid, addSymbol }: { pid: number; addSymbol: string }) {
  const { data, error, loading, reload } = useApi<any>(`/api/portfolios/${pid}`);
  const [form, setForm] = useState({ symbol: addSymbol, quantity: "", avg_price: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const add = async () => {
    try {
      await api(`/api/portfolios/${pid}/positions`, { method: "POST", body: JSON.stringify({ symbol: form.symbol.toUpperCase(), quantity: Number(form.quantity), avg_price: Number(form.avg_price) }) });
      setForm({ symbol: "", quantity: "", avg_price: "" }); setMsg(null); reload();
    } catch (e: any) { setMsg(e.message); }
  };
  const remove = async (id: number) => { await api(`/api/portfolios/${pid}/positions/${id}`, { method: "DELETE" }); reload(); };
  if (error) return <ErrorBox error={error} retry={reload} />;
  if (loading && !data) return <Loading />;
  if (!data) return null;
  const s = data.summary;
  return (
    <div className="space-y-5">
      <div className="card flex flex-wrap items-end gap-3 p-4">
        {(["symbol", "quantity", "avg_price"] as const).map((k) => (
          <label key={k} className="flex flex-col gap-1 text-[11px] text-ink-3">{{ symbol: "Symbol", quantity: "Quantity", avg_price: "Purchase price ₹" }[k]}
            <input value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} className="w-36 rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink" />
          </label>
        ))}
        <button onClick={add} className="rounded-md bg-accent/20 px-3 py-1.5 text-sm hover:bg-accent/30">Add position</button>
        {msg ? <span className="text-xs text-down-ink">{msg}</span> : null}
        <span className="ml-auto text-xs text-ink-3">{data.note}</span>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Tile label="Invested" value={`₹${inr(s.total_cost)}`} />
        <Tile label="Current value" value={`₹${inr(s.total_value)}`} />
        <Tile label="Profit / loss" value={`₹${inr(s.pnl)}`} sub={<Change value={s.pnl_pct} />} />
        <Tile label="Effective positions" value={String(data.diversification.effective_positions)} sub={<span className="text-xs text-ink-3">of {s.positions} held</span>} />
        <Tile label="Portfolio beta vs NIFTY" value={data.risk.available ? String(data.risk.beta_vs_nifty) : "—"} />
      </div>

      <Section title="Holdings" right={<div className="flex gap-1">{data.data_status.map((st: string) => <DataBadge key={st} status={st} compact />)}</div>}>
        {data.holdings.length === 0 ? <p className="text-sm text-ink-3">No positions yet.</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-sm">
              <thead><tr className="border-b border-line text-left text-xs text-ink-3">
                {["Stock", "Qty", "Avg price", "Price", "Day", "Value", "P&L", "Weight", ""].map((h) => <th key={h} className="py-2 font-normal">{h}</th>)}
              </tr></thead>
              <tbody>
                {data.holdings.map((h: any) => (
                  <tr key={h.id} className="border-b border-line/60">
                    <td className="py-2"><SymbolLink symbol={h.symbol} name={h.name} /></td>
                    <td className="num">{inr(h.quantity)}</td>
                    <td className="num">{inr(h.avg_price, 2)}</td>
                    <td className="num">{inr(h.price, 2)}</td>
                    <td><Change value={h.day_change_pct} /></td>
                    <td className="num">₹{inr(h.value)}</td>
                    <td className="num"><span className={h.pnl >= 0 ? "text-up-ink" : "text-down-ink"}>₹{inr(h.pnl)}</span> <span className="text-xs text-ink-3">({pct(h.pnl_pct, 1)})</span></td>
                    <td className="num">{h.weight_pct.toFixed(1)}%</td>
                    <td><button onClick={() => remove(h.id)} className="text-xs text-ink-3 hover:text-down-ink">Remove</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Sector allocation" subtitle={`Sector concentration (HHI) ${data.diversification.sector_hhi} · effective sectors ${data.diversification.effective_sectors}`}>
          <AllocationBar parts={Object.entries(data.allocation.by_sector).map(([label, value]: any) => ({ label, value }))} />
          <div className="mt-5 text-xs text-ink-3">By size: {Object.entries(data.allocation.by_cap_tier).map(([k, v]: any) => `${k} ${v.toFixed(0)}%`).join(" · ")}</div>
          <p className="mt-2 text-xs text-ink-3">{data.diversification.explanation}</p>
        </Section>
        <Section title="Risk exposure" subtitle={data.risk.method}>
          {data.risk.available ? (
            <>
              <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
                <Tile label="Volatility (ann.)" value={pct(data.risk.volatility_ann_pct, 1, false)} />
                <Tile label="1-day VaR 95%" value={pct(data.risk.var95_1d_pct, 2)} />
                <Tile label="Max drawdown" value={pct(data.risk.max_drawdown_pct, 1)} />
                <Tile label="Period return" value={pct(data.risk.return_period_pct, 1)} />
              </div>
              <table className="mt-4 w-full text-xs">
                <thead><tr className="text-ink-3"><th className="text-left font-normal">Stock</th><th className="text-right font-normal">Weight</th><th className="text-right font-normal">Share of risk</th></tr></thead>
                <tbody>{data.risk.risk_contribution.map((r: any) => (
                  <tr key={r.symbol} className="border-t border-line/60"><td className="py-1">{r.symbol}</td><td className="num text-right">{r.weight_pct}%</td>
                    <td className={`num text-right ${r.risk_share_pct > r.weight_pct * 1.3 ? "text-warn" : ""}`}>{r.risk_share_pct}%</td></tr>
                ))}</tbody>
              </table>
            </>
          ) : <p className="text-sm text-ink-3">Add positions to see risk analytics.</p>}
        </Section>
      </div>

      <Section title="Rebalancing analysis" subtitle="Limits: 15% per position, 35% per sector. Suggestions for review, not instructions.">
        {data.rebalancing.length ? <BulletList items={data.rebalancing.map((r: any) => r.message)} tone="warn" /> : <p className="text-sm text-ink-3">Within limits: no concentration issues found.</p>}
      </Section>
    </div>
  );
}

function Tile({ label, value, sub }: { label: string; value: string; sub?: React.ReactNode }) {
  return (
    <div className="card p-4">
      <div className="text-xs text-ink-3">{label}</div>
      <div className="num mt-1 text-lg">{value}</div>
      {sub}
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<Loading />}><Portfolio /></Suspense>;
}
