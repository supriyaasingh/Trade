"use client";
import Link from "next/link";
import { Suspense, useMemo, useState } from "react";
import { Plus, Search, X } from "lucide-react";
import { api, qs, useApi } from "@/lib/api";
import { cr, inr, pct } from "@/lib/format";
import { C, HBars, LineCompare, StackBar } from "@/components/charts";
import { DataTable } from "@/components/DataTable";
import { useDebounced } from "@/components/Screener";
import {
  Button, Chip, DataBadge, DataNotice, Delta, EmptyState, ErrorState, Field, LoadingPanel, PageHeader, Panel, Tabs, inputCls,
} from "@/components/ui";

type Tab = "explore" | "compare" | "overlap" | "lookthrough";

function Funds() {
  const [tab, setTab] = useState<Tab>("explore");
  const [picked, setPicked] = useState<string[]>([]);
  const toggle = (code: string) => setPicked((p) => (p.includes(code) ? p.filter((x) => x !== code) : p.length >= 4 ? p : [...p, code]));
  return (
    <div className="space-y-6">
      <PageHeader title="Mutual Funds"
        description="Research schemes by category, returns, risk and what they actually hold. NAVs come from AMFI; your own Coin holdings appear under Portfolio when Zerodha is connected."
        actions={<Button href="/portfolio" variant="secondary">My Coin holdings</Button>} />
      <Tabs value={tab} onChange={setTab} options={[
        { value: "explore", label: "Explore" }, { value: "compare", label: "Compare", count: picked.length || undefined },
        { value: "overlap", label: "Portfolio overlap" }, { value: "lookthrough", label: "Look-through" },
      ]} />
      {tab === "explore" ? <Explore picked={picked} toggle={toggle} onCompare={() => setTab("compare")} /> : null}
      {tab === "compare" ? <Compare picked={picked} setPicked={setPicked} /> : null}
      {tab === "overlap" ? <Overlap /> : null}
      {tab === "lookthrough" ? <LookThrough /> : null}
    </div>
  );
}

function useAllFunds() {
  return useApi<any>("/api/funds?limit=200");
}

/* ---------------------------------------------------------------- explore */
function Explore({ picked, toggle, onCompare }: { picked: string[]; toggle: (c: string) => void; onCompare: () => void }) {
  const [q, setQ] = useState("");
  const [asset, setAsset] = useState<string | null>(null);
  const [cat, setCat] = useState<string | null>(null);
  const [plan, setPlan] = useState<string | null>(null);
  const dq = useDebounced(q);
  const { data: cats } = useApi<any>("/api/funds/categories");
  const { data, error, loading, reload } = useApi<any>(`/api/funds${qs({ q: dq, asset_class: asset, category: cat, plan, limit: 200 })}`);
  const assets = Array.from(new Set((cats?.categories || []).map((c: any) => c.asset_class))) as string[];
  const catList = (cats?.categories || []).filter((c: any) => !asset || c.asset_class === asset);
  if (error) return <ErrorState error={error} retry={reload} />;
  return (
    <div className="space-y-4">
      <DataNotice meta={data?.meta} />
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative w-full max-w-sm">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search scheme or AMC" className={`${inputCls} pl-9`} aria-label="Search funds" />
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Chip active={!asset} onClick={() => { setAsset(null); setCat(null); }}>All</Chip>
          {assets.map((a) => <Chip key={a} active={asset === a} onClick={() => { setAsset(asset === a ? null : a); setCat(null); }}>{a}</Chip>)}
          <span className="mx-1 w-px self-stretch bg-line" />
          {["Direct", "Regular"].map((p) => <Chip key={p} active={plan === p} onClick={() => setPlan(plan === p ? null : p)}>{p}</Chip>)}
        </div>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {catList.map((c: any) => <Chip key={c.category} active={cat === c.category} onClick={() => setCat(cat === c.category ? null : c.category)}>{c.category} <span className="num text-ink-3">{c.count}</span></Chip>)}
      </div>
      {picked.length ? (
        <div className="flex items-center justify-between rounded-lg border border-accent/30 bg-accent/[0.06] px-4 py-2.5 text-[13px]">
          <span className="text-ink-2"><span className="num text-ink">{picked.length}</span> selected for comparison (up to 4)</span>
          <Button size="sm" variant="primary" onClick={onCompare} disabled={picked.length < 2}>Compare</Button>
        </div>
      ) : null}
      <Panel bodyClass="p-0" title="Schemes" subtitle={data ? `${data.total} schemes · source: ${data.provider}` : undefined} actions={data ? <DataBadge meta={data.meta} compact /> : null}>
        {!data ? <div className="p-5"><LoadingPanel rows={8} /></div> : (
          <div className={loading ? "opacity-60" : ""}>
            <DataTable rows={data.rows} rowKey={(f: any) => f.code} href={(f: any) => `/funds/${f.code}`} initialSort={{ key: "r1y", dir: "desc" }} maxHeight={720} caption="Mutual funds"
              empty={<EmptyState title="No schemes match" body="Clear a filter or search for another name." />}
              columns={[
                { key: "pick", header: "", cell: (f: any) => (
                  <input type="checkbox" checked={picked.includes(f.code)} onClick={(e) => e.stopPropagation()} onChange={() => toggle(f.code)}
                    className="h-3.5 w-3.5 accent-[#8b7cff]" aria-label={`Select ${f.name} to compare`} />) },
                { key: "name", header: "Scheme", sort: (f: any) => f.name, cell: (f: any) => (
                  <div className="min-w-0 max-w-[340px]"><div className="truncate text-[13px] font-medium text-ink">{f.name}</div><div className="truncate text-[11px] text-ink-3">{f.category} · {f.amc}</div></div>) },
                { key: "nav", header: "NAV", align: "right", cell: (f: any) => <span className="num">{inr(f.latest_nav, 2)}</span>, hide: "md" },
                { key: "r1m", header: "1M", align: "right", sort: (f: any) => f.returns["1M"], cell: (f: any) => <Delta value={f.returns["1M"]} digits={1} />, hide: "lg" },
                { key: "r1y", header: "1Y", align: "right", sort: (f: any) => f.returns["1Y"], cell: (f: any) => <Delta value={f.returns["1Y"]} digits={1} /> },
                { key: "r3y", header: "3Y CAGR", align: "right", sort: (f: any) => f.returns["3Y"], cell: (f: any) => <Delta value={f.returns["3Y"]} digits={1} />, hide: "sm", learn: "cagr" },
                { key: "vol", header: "Volatility", align: "right", sort: (f: any) => f.volatility_1y_pct, cell: (f: any) => <span className="num text-ink-2">{f.volatility_1y_pct == null ? "—" : `${f.volatility_1y_pct.toFixed(1)}%`}</span>, hide: "lg", learn: "volatility" },
                { key: "dd", header: "Max DD", align: "right", sort: (f: any) => f.max_drawdown_pct, cell: (f: any) => <span className="num text-down/90">{f.max_drawdown_pct == null ? "—" : `${f.max_drawdown_pct.toFixed(1)}%`}</span>, hide: "xl", learn: "drawdown" },
                { key: "sh", header: "Sharpe", align: "right", sort: (f: any) => f.sharpe_1y, cell: (f: any) => <span className="num text-ink-2">{f.sharpe_1y ?? "—"}</span>, hide: "xl", learn: "sharpe" },
                { key: "er", header: "Expense", align: "right", sort: (f: any) => f.expense_ratio_pct, cell: (f: any) => <span className="num text-ink-2">{f.expense_ratio_pct == null ? "—" : `${f.expense_ratio_pct.toFixed(2)}%`}</span>, hide: "md", learn: "expense_ratio" },
                { key: "aum", header: "AUM", align: "right", sort: (f: any) => f.aum_cr, cell: (f: any) => <span className="num text-ink-2">{cr(f.aum_cr)}</span>, hide: "xl" },
              ]} />
          </div>
        )}
      </Panel>
    </div>
  );
}

/* ---------------------------------------------------------------- compare */
function FundPicker({ value, onPick, exclude = [], label = "Add a fund" }: { value?: string; onPick: (c: string) => void; exclude?: string[]; label?: string }) {
  const { data } = useAllFunds();
  return (
    <select value={value || ""} onChange={(e) => e.target.value && onPick(e.target.value)} className={`${inputCls} w-full sm:w-80`} aria-label={label}>
      <option value="">{label}…</option>
      {(data?.rows || []).filter((f: any) => !exclude.includes(f.code)).map((f: any) => <option key={f.code} value={f.code}>{f.name}</option>)}
    </select>
  );
}

function Compare({ picked, setPicked }: { picked: string[]; setPicked: (p: string[]) => void }) {
  const { data, error } = useApi<any>(picked.length >= 2 ? `/api/funds/compare?codes=${picked.join(",")}` : null);
  return (
    <div className="space-y-5">
      <div className="panel flex flex-wrap items-center gap-2 p-4">
        {picked.map((c, i) => (
          <span key={c} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line-2 bg-raised px-3 text-xs">
            <span className="h-2 w-2 rounded-sm" style={{ background: C.cat[i] }} />{data?.funds.find((f: any) => f.code === c)?.name || c}
            <button onClick={() => setPicked(picked.filter((x) => x !== c))} className="text-ink-3 hover:text-down" aria-label="Remove"><X size={12} /></button>
          </span>
        ))}
        {picked.length < 4 ? <FundPicker exclude={picked} onPick={(c) => setPicked([...picked, c])} /> : null}
      </div>
      {picked.length < 2 ? <div className="panel"><EmptyState title="Pick two to four funds" body="Select funds here or with the checkboxes in Explore." /></div>
        : error ? <ErrorState error={error} /> : !data ? <LoadingPanel rows={6} /> : (
        <>
          <Panel title="Growth of ₹100" subtitle={`From the common start date ${data.common_start}`}>
            <LineCompare height={320} format={(v) => `₹${v.toFixed(1)}`} series={data.growth_of_100.map((s: any, i: number) => ({ name: s.name, color: C.cat[i], points: s.points }))} />
          </Panel>
          <Panel title="Side by side" bodyClass="p-0">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] text-[13px]">
                <thead><tr className="text-[11px] uppercase tracking-wide text-ink-3"><th className="bg-bg-2 px-5 py-3 text-left font-medium">Metric</th>
                  {data.funds.map((f: any, i: number) => <th key={f.code} className="bg-bg-2 px-4 py-3 text-right font-medium normal-case tracking-normal"><Link href={`/funds/${f.code}`} className="inline-flex items-center gap-1.5 text-ink hover:underline"><span className="h-2 w-2 rounded-sm" style={{ background: C.cat[i] }} /><span className="max-w-[180px] truncate">{f.name}</span></Link></th>)}</tr></thead>
                <tbody>
                  {([
                    ["Category", (f: any) => <span className="text-xs text-ink-2">{f.category}</span>],
                    ["NAV", (f: any) => inr(f.latest_nav, 2)],
                    ...(["1M", "3M", "6M", "1Y", "3Y", "5Y"].map((p) => [`${p} return${["3Y", "5Y"].includes(p) ? " (CAGR)" : ""}`, (f: any) => <Delta value={f.returns[p]} digits={1} />])),
                    ["Volatility (1Y)", (f: any) => (f.volatility_1y_pct == null ? "—" : `${f.volatility_1y_pct}%`)],
                    ["Max drawdown", (f: any) => <span className="text-down/90">{f.max_drawdown_pct == null ? "—" : `${f.max_drawdown_pct}%`}</span>],
                    ["Sharpe (1Y)", (f: any) => f.sharpe_1y ?? "—"],
                    ["Expense ratio", (f: any) => (f.expense_ratio_pct == null ? "—" : `${f.expense_ratio_pct}%`)],
                    ["AUM", (f: any) => cr(f.aum_cr)],
                    ["Equity / debt / cash", (f: any) => f.allocation ? `${f.allocation.equity_pct.toFixed(0)} / ${f.allocation.debt_pct.toFixed(0)} / ${f.allocation.cash_pct.toFixed(0)}` : "—"],
                    ["Top 10 holdings", (f: any) => (f.allocation ? `${f.allocation.top10_pct.toFixed(1)}%` : "—")],
                  ] as [string, (f: any) => React.ReactNode][]).map(([l, fn]) => (
                    <tr key={l} className="border-t border-line"><td className="px-5 py-2.5 text-ink-2">{l}</td>{data.funds.map((f: any) => <td key={f.code} className="num px-4 text-right">{fn(f)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- overlap */
function Overlap() {
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const { data, error } = useApi<any>(a && b && a !== b ? `/api/funds/overlap${qs({ a, b })}` : null);
  return (
    <div className="space-y-5">
      <Panel title="Portfolio overlap" subtitle="How much two funds hold in common. High overlap means less diversification than owning two funds suggests.">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Fund A"><FundPicker value={a} onPick={setA} label="Choose fund A" /></Field>
          <Field label="Fund B"><FundPicker value={b} onPick={setB} label="Choose fund B" /></Field>
        </div>
      </Panel>
      {!a || !b ? null : a === b ? <p className="text-xs text-warn">Pick two different funds.</p> : error ? <ErrorState error={error} /> : !data ? <LoadingPanel rows={4} /> : (
        <Panel title={<span>Overlap: <span className="num text-accent-ink">{data.overlap_pct.toFixed(1)}%</span></span>} subtitle={`${data.common_count} holdings in common`}>
          <code className="mb-4 block rounded-lg border border-line bg-bg-2 px-3 py-2 font-mono text-[11px] text-ink-2">{data.formula}</code>
          {data.common.length ? (
            <table className="w-full text-[13px]">
              <thead><tr className="text-[11px] uppercase tracking-wide text-ink-3"><th className="pb-2 text-left font-medium">Holding</th><th className="pb-2 text-right font-medium">In A</th><th className="pb-2 text-right font-medium">In B</th><th className="pb-2 text-right font-medium">Counted</th></tr></thead>
              <tbody>{data.common.map((c: any) => (
                <tr key={c.name} className="border-t border-line"><td className="py-2 text-ink-2">{c.name}</td><td className="num text-right">{c.weight_a?.toFixed(2)}%</td><td className="num text-right">{c.weight_b?.toFixed(2)}%</td><td className="num text-right text-ink">{c.overlap?.toFixed(2)}%</td></tr>
              ))}</tbody>
            </table>
          ) : <p className="text-xs text-ink-3">These funds share no holdings.</p>}
        </Panel>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- look-through */
function LookThrough() {
  const [items, setItems] = useState<{ code: string; amount: string }[]>([{ code: "", amount: "100000" }]);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const valid = useMemo(() => items.filter((i) => i.code && Number(i.amount) > 0), [items]);
  const run = async () => {
    try { setErr(null); setRes(await api("/api/funds/look-through", { method: "POST", body: JSON.stringify({ items: valid.map((i) => ({ code: i.code, amount: Number(i.amount) })) }) })); }
    catch (e: any) { setErr(e.message); }
  };
  return (
    <div className="space-y-5">
      <Panel title="What do your funds really own?" subtitle="Enter funds and amounts. StockMind combines their portfolios, weighted by your money in each.">
        <div className="space-y-2">
          {items.map((it, i) => (
            <div key={i} className="flex flex-wrap items-center gap-2">
              <FundPicker value={it.code} onPick={(c) => setItems(items.map((x, j) => (j === i ? { ...x, code: c } : x)))} label="Choose a fund" />
              <input inputMode="decimal" value={it.amount} onChange={(e) => setItems(items.map((x, j) => (j === i ? { ...x, amount: e.target.value } : x)))} className={`${inputCls} w-36`} aria-label="Amount in rupees" />
              {items.length > 1 ? <button onClick={() => setItems(items.filter((_, j) => j !== i))} className="rounded p-1.5 text-ink-3 hover:bg-raised hover:text-down" aria-label="Remove row"><X size={14} /></button> : null}
            </div>
          ))}
        </div>
        <div className="mt-4 flex gap-2">
          <Button size="sm" onClick={() => setItems([...items, { code: "", amount: "50000" }])} icon={<Plus size={14} />}>Add fund</Button>
          <Button size="sm" variant="primary" onClick={run} disabled={!valid.length}>Analyse</Button>
          {err ? <span className="self-center text-xs text-down">{err}</span> : null}
        </div>
      </Panel>
      {res ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="Asset allocation" subtitle={`Across ₹${inr(res.total)}`}>
            <StackBar parts={res.asset_classes.map((a: any) => ({ label: a.label, value: a.weight_pct }))} />
            <div className="mt-6"><div className="eyebrow mb-3">Sectors</div><HBars rows={res.sectors.slice(0, 10).map((s: any) => ({ label: s.label, value: s.weight_pct }))} /></div>
          </Panel>
          <Panel title="Largest underlying holdings" bodyClass="p-0">
            <ul className="divide-y divide-line">
              {res.stocks.slice(0, 15).map((s: any) => (
                <li key={s.name} className="flex items-center justify-between gap-3 px-5 py-2.5 text-[13px]">
                  <span className="min-w-0 truncate text-ink-2">{s.symbol ? <Link href={`/stock/${s.symbol}`} className="hover:text-ink">{s.name}</Link> : s.name}{s.funds > 1 ? <span className="ml-2 text-[11px] text-warn">in {s.funds} funds</span> : null}</span>
                  <span className="num shrink-0 text-ink">{pct(s.weight_pct, 2, false)} <span className="text-ink-3">· ₹{inr(s.amount)}</span></span>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      ) : null}
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<LoadingPanel />}><Funds /></Suspense>;
}
