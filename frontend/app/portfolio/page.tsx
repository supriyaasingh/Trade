"use client";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Plus, Trash2 } from "lucide-react";
import { api, useApi } from "@/lib/api";
import { cr, inr, istTime, pct, tone } from "@/lib/format";
import { StackBar } from "@/components/charts";
import { DataTable } from "@/components/DataTable";
import {
  Bullets, Button, DataBadge, Delta, EmptyState, ErrorState, Field, LoadingPanel, PageHeader, Panel, Stat, SymbolCell, Tabs, inputCls,
} from "@/components/ui";

type Tab = "paper" | "holdings" | "orders" | "funds";

function Portfolio() {
  const sp = useSearchParams();
  const { data: auth } = useApi<any>("/api/auth/status");
  const kite = auth?.kite;
  const brokerReady = !!kite?.connected && !!auth?.signed_in;
  const [tab, setTab] = useState<Tab>("paper");
  return (
    <div className="space-y-6">
      <PageHeader title="Portfolio"
        description="Paper portfolios for research, plus a read-only view of your Zerodha account when connected. StockMind never places orders." />
      <Tabs value={tab} onChange={setTab} options={[
        { value: "paper", label: "Paper portfolio" },
        { value: "holdings", label: "Zerodha holdings" },
        { value: "orders", label: "Orders" },
        { value: "funds", label: "Coin mutual funds" },
      ]} />
      {tab === "paper" ? <Paper addSymbol={sp.get("add") || ""} /> : !brokerReady ? <ConnectPrompt kite={kite} /> :
        tab === "holdings" ? <Holdings /> : tab === "orders" ? <Orders /> : <CoinFunds />}
    </div>
  );
}

function ConnectPrompt({ kite }: { kite: any }) {
  return (
    <div className="panel">
      <EmptyState title={kite ? "Connect your Zerodha account" : "Zerodha is not configured"}
        body={kite ? "Sign in with Kite to see your holdings, orders and Coin mutual funds. Access is read-only and your access token stays encrypted on the server."
          : "Set STOCKMIND_PROVIDER=kite with your Kite Connect API key and secret on the server to enable broker views. See Settings for details."}
        action={<Button href="/settings" variant="primary">Open settings</Button>} />
    </div>
  );
}

/* ---------------------------------------------------------------- paper */
function Paper({ addSymbol }: { addSymbol: string }) {
  const list = useApi<any[]>("/api/portfolios");
  const [pid, setPid] = useState<number | null>(null);
  const [name, setName] = useState("");
  useEffect(() => { if (pid === null && list.data?.length) setPid(list.data[0].id); }, [list.data, pid]);
  const create = async () => {
    const p = await api<any>("/api/portfolios", { method: "POST", body: JSON.stringify({ name: name || "My paper portfolio" }) });
    setName(""); await list.reload(); setPid(p.id);
  };
  if (list.error) return <ErrorState error={list.error} retry={list.reload} />;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        {list.data?.map((p) => (
          <button key={p.id} onClick={() => setPid(p.id)}
            className={`h-8 rounded-lg border px-3 text-[13px] transition-colors ${pid === p.id ? "border-accent/50 bg-accent/10 text-ink" : "border-line text-ink-2 hover:text-ink"}`}>{p.name}</button>
        ))}
        <div className="flex items-center gap-2">
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="New portfolio name" className={`${inputCls} !h-8 w-48`} aria-label="New portfolio name" />
          <Button size="sm" onClick={create} icon={<Plus size={14} />}>Create</Button>
        </div>
      </div>
      {!list.data ? <LoadingPanel /> : pid ? <PaperView pid={pid} addSymbol={addSymbol} /> : (
        <div className="panel"><EmptyState title="No paper portfolio yet" body="Create one to track virtual positions, allocation, concentration and risk." /></div>
      )}
    </div>
  );
}

function PaperView({ pid, addSymbol }: { pid: number; addSymbol: string }) {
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
  if (error) return <ErrorState error={error} retry={reload} />;
  if (loading && !data) return <LoadingPanel rows={6} />;
  if (!data) return null;
  const s = data.summary;
  const r = data.risk;
  return (
    <div className="space-y-5">
      <Panel title="Add a position" subtitle={data.note}>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Symbol"><input value={form.symbol} onChange={(e) => setForm({ ...form, symbol: e.target.value.toUpperCase() })} className={`${inputCls} w-36`} /></Field>
          <Field label="Quantity"><input inputMode="numeric" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} className={`${inputCls} w-32`} /></Field>
          <Field label="Purchase price (₹)"><input inputMode="decimal" value={form.avg_price} onChange={(e) => setForm({ ...form, avg_price: e.target.value })} className={`${inputCls} w-36`} /></Field>
          <Button variant="primary" onClick={add} icon={<Plus size={14} />}>Add position</Button>
          {msg ? <span className="text-xs text-down">{msg}</span> : null}
        </div>
      </Panel>

      <div className="panel grid grid-cols-2 gap-x-6 gap-y-5 p-5 md:grid-cols-5">
        <Stat label="Invested" value={`₹${inr(s.total_cost)}`} />
        <Stat label="Current value" value={`₹${inr(s.total_value)}`} />
        <Stat label="Profit / loss" value={<span className={tone(s.pnl)}>₹{inr(s.pnl)}</span>} sub={<Delta value={s.pnl_pct} />} />
        <Stat label="Effective positions" value={data.diversification.effective_positions} sub={<span className="text-xs text-ink-3">of {s.positions} held</span>} />
        <Stat label="Beta vs NIFTY 50" value={r.available ? r.beta_vs_nifty : "—"} />
      </div>

      <Panel title="Holdings" bodyClass="p-0" actions={<div className="flex gap-1">{data.data_status.map((st: string) => <DataBadge key={st} status={st} compact />)}</div>}>
        <DataTable rows={data.holdings} rowKey={(h: any) => h.id} caption="Paper holdings"
          empty={<EmptyState title="No positions yet" body="Add a position above, or use “Add to paper portfolio” on any stock page." />}
          columns={[
            { key: "s", header: "Stock", sort: (h: any) => h.symbol, cell: (h: any) => <SymbolCell symbol={h.symbol} name={h.name} /> },
            { key: "q", header: "Qty", align: "right", sort: (h: any) => h.quantity, cell: (h: any) => <span className="num">{inr(h.quantity)}</span>, hide: "md" },
            { key: "a", header: "Avg price", align: "right", cell: (h: any) => <span className="num text-ink-2">{inr(h.avg_price, 2)}</span>, hide: "lg" },
            { key: "p", header: "Price", align: "right", cell: (h: any) => <span className="num">{inr(h.price, 2)}</span> },
            { key: "d", header: "Day", align: "right", sort: (h: any) => h.day_change_pct, cell: (h: any) => <Delta value={h.day_change_pct} />, hide: "md" },
            { key: "v", header: "Value", align: "right", sort: (h: any) => h.value, cell: (h: any) => <span className="num">₹{inr(h.value)}</span> },
            { key: "pl", header: "P&L", align: "right", sort: (h: any) => h.pnl, cell: (h: any) => <span className="num"><span className={tone(h.pnl)}>₹{inr(h.pnl)}</span> <span className="text-xs text-ink-3">{pct(h.pnl_pct, 1)}</span></span> },
            { key: "w", header: "Weight", align: "right", sort: (h: any) => h.weight_pct, cell: (h: any) => <span className="num text-ink-2">{h.weight_pct.toFixed(1)}%</span>, hide: "sm" },
            { key: "x", header: "", cell: (h: any) => <button onClick={() => remove(h.id)} className="rounded p-1 text-ink-3 hover:bg-raised hover:text-down" aria-label={`Remove ${h.symbol}`}><Trash2 size={14} /></button> },
          ]} />
      </Panel>

      {data.holdings.length ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="Allocation" subtitle={`Sector concentration (HHI) ${data.diversification.sector_hhi} · effective sectors ${data.diversification.effective_sectors}`}>
            <StackBar parts={Object.entries(data.allocation.by_sector).map(([label, value]: any) => ({ label, value }))} />
            <div className="mt-5 text-xs text-ink-3">By size: {Object.entries(data.allocation.by_cap_tier).map(([k, v]: any) => `${k} ${v.toFixed(0)}%`).join(" · ")}</div>
            <p className="mt-2 text-xs text-ink-3">{data.diversification.explanation}</p>
          </Panel>
          <Panel title="Risk exposure" subtitle={r.method}>
            {r.available ? (
              <>
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <Stat label="Volatility (ann.)" value={pct(r.volatility_ann_pct, 1, false)} learn="volatility" />
                  <Stat label="1-day VaR 95%" value={<span className="text-down">{pct(r.var95_1d_pct, 2)}</span>} learn="var" />
                  <Stat label="Max drawdown" value={<span className="text-down">{pct(r.max_drawdown_pct, 1)}</span>} learn="drawdown" />
                  <Stat label="Period return" value={<Delta value={r.return_period_pct} digits={1} />} />
                </div>
                <table className="mt-5 w-full text-xs">
                  <thead><tr className="text-[11px] uppercase tracking-wide text-ink-3"><th className="pb-2 text-left font-medium">Stock</th><th className="pb-2 text-right font-medium">Weight</th><th className="pb-2 text-right font-medium">Share of risk</th></tr></thead>
                  <tbody>{r.risk_contribution.map((x: any) => (
                    <tr key={x.symbol} className="border-t border-line"><td className="py-1.5 text-ink-2">{x.symbol}</td><td className="num text-right">{x.weight_pct}%</td>
                      <td className={`num text-right ${x.risk_share_pct > x.weight_pct * 1.3 ? "text-warn" : ""}`}>{x.risk_share_pct}%</td></tr>
                  ))}</tbody>
                </table>
              </>
            ) : <p className="text-xs text-ink-3">Add positions to see risk analytics.</p>}
          </Panel>
        </div>
      ) : null}

      <Panel title="Rebalancing analysis" subtitle="Limits: 15% per position, 35% per sector. Suggestions to review, not instructions.">
        {data.rebalancing.length ? <Bullets items={data.rebalancing.map((x: any) => x.message)} tone="warn" /> : <p className="text-xs text-ink-3">Within limits: no concentration issues found.</p>}
      </Panel>
    </div>
  );
}

/* ---------------------------------------------------------------- broker (read-only) */
function Holdings() {
  const { data, error, reload } = useApi<any>("/api/broker/holdings");
  if (error) return <ErrorState error={error} retry={reload} />;
  if (!data) return <LoadingPanel rows={6} />;
  return (
    <div className="space-y-5">
      <div className="panel grid grid-cols-2 gap-6 p-5 md:grid-cols-4">
        <Stat label="Invested" value={`₹${inr(data.invested)}`} />
        <Stat label="Current value" value={`₹${inr(data.current_value)}`} />
        <Stat label="Profit / loss" value={<span className={tone(data.pnl)}>₹{inr(data.pnl)}</span>} sub={<Delta value={data.invested ? (data.current_value / data.invested - 1) * 100 : null} />} />
        <Stat label="Holdings" value={data.holdings.length} sub={<span className="text-xs text-ink-3">as of {istTime(data.as_of)}</span>} />
      </div>
      <Panel title="Zerodha holdings" subtitle={data.note} bodyClass="p-0" actions={<Button size="sm" variant="ghost" onClick={reload}>Refresh</Button>}>
        <DataTable rows={data.holdings} rowKey={(h: any) => `${h.exchange}:${h.tradingsymbol}`} caption="Zerodha holdings"
          empty={<EmptyState title="No holdings in this account" />}
          columns={[
            { key: "s", header: "Instrument", sort: (h: any) => h.tradingsymbol, cell: (h: any) => <SymbolCell symbol={h.tradingsymbol} name={h.exchange} /> },
            { key: "q", header: "Qty", align: "right", sort: (h: any) => h.quantity, cell: (h: any) => <span className="num">{inr(h.quantity)}{h.t1_quantity ? <span className="text-ink-3"> +{h.t1_quantity} T1</span> : null}</span> },
            { key: "a", header: "Avg cost", align: "right", cell: (h: any) => <span className="num text-ink-2">{inr(h.average_price, 2)}</span>, hide: "md" },
            { key: "l", header: "LTP", align: "right", cell: (h: any) => <span className="num">{inr(h.last_price, 2)}</span> },
            { key: "d", header: "Day", align: "right", sort: (h: any) => h.day_change_percentage, cell: (h: any) => <Delta value={h.day_change_percentage} />, hide: "md" },
            { key: "v", header: "Value", align: "right", sort: (h: any) => h.last_price * h.quantity, cell: (h: any) => <span className="num">₹{inr(h.last_price * h.quantity)}</span> },
            { key: "p", header: "P&L", align: "right", sort: (h: any) => h.pnl, cell: (h: any) => <span className={`num ${tone(h.pnl)}`}>₹{inr(h.pnl)}</span> },
          ]} />
      </Panel>
    </div>
  );
}

function Orders() {
  const { data, error, reload } = useApi<any>("/api/broker/orders");
  useEffect(() => { const t = setInterval(reload, 15000); return () => clearInterval(t); }, [reload]);
  const rows = useMemo(() => {
    if (!data) return [];
    const latest: Record<string, any> = {};
    for (const u of data.live_updates || []) latest[u.order_id] = u;
    return (data.orders || []).map((o: any) => ({ ...o, ...(latest[o.order_id] || {}) })).reverse();
  }, [data]);
  if (error) return <ErrorState error={error} retry={reload} />;
  if (!data) return <LoadingPanel rows={6} />;
  const st = (s: string) => s === "COMPLETE" ? "text-up" : s === "REJECTED" || s === "CANCELLED" ? "text-down" : "text-warn";
  return (
    <Panel title="Today's orders" subtitle="Read-only. Status updates arrive from the Kite order feed and refresh every 15 seconds. StockMind cannot place, modify or cancel orders." bodyClass="p-0">
      <DataTable rows={rows} rowKey={(o: any) => o.order_id} caption="Orders"
        empty={<EmptyState title="No orders today" />}
        columns={[
          { key: "t", header: "Time", sort: (o: any) => o.order_timestamp, cell: (o: any) => <span className="num text-xs text-ink-2">{String(o.order_timestamp || "").slice(11, 19)}</span> },
          { key: "s", header: "Instrument", cell: (o: any) => <SymbolCell symbol={o.tradingsymbol} name={`${o.exchange} · ${o.product}`} /> },
          { key: "x", header: "Side", cell: (o: any) => <span className={o.transaction_type === "BUY" ? "text-info" : "text-accent-ink"}>{o.transaction_type}</span> },
          { key: "q", header: "Qty", align: "right", cell: (o: any) => <span className="num">{o.filled_quantity}/{o.quantity}</span> },
          { key: "p", header: "Price", align: "right", cell: (o: any) => <span className="num">{inr(o.average_price || o.price, 2)}</span>, hide: "sm" },
          { key: "k", header: "Type", cell: (o: any) => <span className="text-xs text-ink-3">{o.order_type}</span>, hide: "md" },
          { key: "st", header: "Status", cell: (o: any) => <span className={`text-xs font-medium ${st(o.status)}`} title={o.status_message || ""}>{o.status}</span> },
        ]} />
    </Panel>
  );
}

function CoinFunds() {
  const { data, error, reload } = useApi<any>("/api/funds/coin/holdings");
  if (error) return <ErrorState error={error} retry={reload} />;
  if (!data) return <LoadingPanel rows={6} />;
  return (
    <div className="space-y-5">
      <div className="panel grid grid-cols-2 gap-6 p-5 md:grid-cols-3">
        <Stat label="Invested" value={`₹${inr(data.invested)}`} />
        <Stat label="Current value" value={`₹${inr(data.current_value)}`} />
        <Stat label="Profit / loss" value={<span className={tone(data.pnl)}>₹{inr(data.pnl)}</span>} />
      </div>
      <Panel title="Coin mutual fund holdings" subtitle={data.note} bodyClass="p-0">
        <DataTable rows={data.holdings} rowKey={(h: any) => `${h.isin}-${h.folio}`} caption="Coin holdings" href={(h: any) => (h.code ? `/funds/${h.code}` : null)}
          empty={<EmptyState title="No mutual fund holdings" />}
          columns={[
            { key: "f", header: "Fund", cell: (h: any) => <div className="min-w-0"><div className="truncate text-[13px] text-ink">{h.fund}</div><div className="text-[11px] text-ink-3">{h.category || h.isin}</div></div> },
            { key: "u", header: "Units", align: "right", cell: (h: any) => <span className="num">{h.quantity.toFixed(3)}</span>, hide: "md" },
            { key: "n", header: "NAV", align: "right", cell: (h: any) => <span className="num">{inr(h.last_nav, 4)}</span> },
            { key: "v", header: "Value", align: "right", sort: (h: any) => h.current_value, cell: (h: any) => <span className="num">₹{inr(h.current_value)}</span> },
            { key: "p", header: "P&L", align: "right", sort: (h: any) => h.pnl, cell: (h: any) => <span className="num"><span className={tone(h.pnl)}>₹{inr(h.pnl)}</span> <span className="text-xs text-ink-3">{pct(h.pnl_pct, 1)}</span></span> },
          ]} />
      </Panel>
      {data.look_through ? (
        <Panel title="What you own through your funds" subtitle="Look-through: each fund's holdings weighted by your investment in it">
          <StackBar parts={data.look_through.asset_classes.map((a: any) => ({ label: a.label, value: a.weight_pct }))} />
          <div className="mt-5 grid gap-x-8 gap-y-1 text-xs sm:grid-cols-2">
            {data.look_through.stocks.slice(0, 12).map((s: any) => (
              <div key={s.name} className="flex justify-between border-b border-line py-1.5"><span className="truncate text-ink-2">{s.name}</span><span className="num text-ink">{s.weight_pct.toFixed(2)}% · {cr(s.amount / 1e7)}</span></div>
            ))}
          </div>
        </Panel>
      ) : null}
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<LoadingPanel />}><Portfolio /></Suspense>;
}
