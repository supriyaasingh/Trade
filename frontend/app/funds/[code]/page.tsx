"use client";
import Link from "next/link";
import { useState } from "react";
import { useParams } from "next/navigation";
import { ChevronRight } from "lucide-react";
import { useApi } from "@/lib/api";
import { cr, inr, pct } from "@/lib/format";
import { AreaChart, C, HBars, StackBar } from "@/components/charts";
import { LearnMore } from "@/components/LearnMore";
import { DataBadge, DataNotice, Delta, Disclosure, EmptyState, ErrorState, KV, LoadingPanel, Panel, Segmented, Skeleton, Stat } from "@/components/ui";

const RANGES = ["1M", "3M", "6M", "1Y", "3Y", "5Y", "MAX"] as const;

export default function FundPage() {
  const { code } = useParams<{ code: string }>();
  const { data: d, error, reload } = useApi<any>(`/api/funds/${code}`);
  if (error) return <ErrorState error={error} retry={reload} />;
  if (!d) return <LoadingPanel rows={8} />;
  const f = d.fund;
  const r1y = d.returns.find((x: any) => x.period === "1Y")?.value;
  return (
    <div className="space-y-6">
      <div>
        <nav className="mb-3 flex items-center gap-1 text-xs text-ink-3" aria-label="Breadcrumb">
          <Link href="/funds" className="hover:text-ink">Mutual Funds</Link><ChevronRight size={12} /><span className="truncate text-ink-2">{f.category}</span>
        </nav>
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
          <div className="min-w-0">
            <h1 className="text-[22px] font-semibold tracking-tight">{f.name}</h1>
            <div className="mt-1.5 flex flex-wrap gap-x-2 text-xs text-ink-3">
              <span>{f.amc}</span><span>·</span><span>{f.asset_class}</span><span>·</span><span>{f.category}</span><span>·</span><span>{f.plan} {f.option}</span>
              {f.inception ? <><span>·</span><span>Since {f.inception}</span></> : null}
            </div>
          </div>
          <div className="text-right">
            <div className="text-xs text-ink-3">NAV · {f.nav_date}</div>
            <div className="num text-[28px] font-semibold leading-tight">₹{inr(f.latest_nav, 4)}</div>
            <div className="mt-1 flex items-center justify-end gap-2 text-xs text-ink-3">1Y <Delta value={r1y} digits={1} /></div>
          </div>
        </div>
      </div>
      <DataNotice meta={d.nav_meta} />

      <div className="panel grid grid-cols-2 gap-x-6 gap-y-5 p-5 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Expense ratio" value={f.expense_ratio_pct == null ? "—" : `${f.expense_ratio_pct.toFixed(2)}%`} learn="expense_ratio" />
        <Stat label="AUM" value={cr(f.aum_cr)} />
        <Stat label="Volatility (1Y)" value={d.risk.volatility_1y_pct == null ? "—" : `${d.risk.volatility_1y_pct}%`} learn="volatility" />
        <Stat label="Max drawdown" value={<span className="text-down">{d.risk.max_drawdown_pct == null ? "—" : `${d.risk.max_drawdown_pct}%`}</span>} learn="drawdown" />
        <Stat label="Sharpe (1Y)" value={d.risk.sharpe_1y ?? "—"} learn="sharpe" />
        <Stat label="Sortino (1Y)" value={d.risk.sortino_1y ?? "—"} learn="sortino" />
      </div>

      <NavChart code={code} />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel title="Returns" subtitle="Absolute below one year, CAGR from one year. Open a row for the calculation." actions={<LearnMore k="cagr" />}>
          {d.returns.map((x: any) => (
            <Disclosure key={x.period} title={<span className="flex items-center gap-2">{x.period}<span className="text-[11px] uppercase text-ink-3">{x.kind}</span></span>}
              right={x.value == null ? <span className="text-xs text-ink-3">n/a</span> : <Delta value={x.value} digits={2} />}>
              <p className="font-mono text-[11px] text-ink-2">{x.formula || x.reason}</p>
              {x.from ? <p className="mt-1 text-[11px] text-ink-3">{x.from} → {x.to}</p> : null}
            </Disclosure>
          ))}
        </Panel>
        <Panel title="Risk" subtitle={`Risk-free rate assumed: ${d.risk.risk_free_rate_pct}%`}>
          <KV rows={[
            { k: "Volatility", v: <span className="font-mono text-[11px]">{d.risk.volatility_formula}</span>, learn: "volatility" },
            { k: "Sharpe", v: <span className="font-mono text-[11px]">{d.risk.sharpe_formula || "—"}</span>, learn: "sharpe" },
            { k: "Drawdown window", v: d.risk.max_drawdown_window ? `${d.risk.max_drawdown_window.peak} → ${d.risk.max_drawdown_window.trough}` : "—", learn: "drawdown" },
          ]} />
          {d.risk.sharpe_note ? <p className="mt-2 text-[11px] text-warn">{d.risk.sharpe_note}</p> : null}
          {d.risk.rolling_1y ? (
            <div className="mt-5">
              <div className="mb-3 flex items-center gap-1 text-xs text-ink-3">Rolling 1-year returns <LearnMore k="rolling_returns" /> <span className="ml-auto">{d.risk.rolling_1y.count} windows</span></div>
              <div className="grid grid-cols-4 gap-4">
                <Stat label="Worst" value={<Delta value={d.risk.rolling_1y.min} digits={1} />} />
                <Stat label="Median" value={<Delta value={d.risk.rolling_1y.median} digits={1} />} />
                <Stat label="Best" value={<Delta value={d.risk.rolling_1y.max} digits={1} />} />
                <Stat label="Positive" value={`${d.risk.rolling_1y.pct_positive}%`} />
              </div>
            </div>
          ) : null}
          {d.calendar.length ? (
            <div className="mt-5">
              <div className="mb-2 text-xs text-ink-3">Calendar-year returns</div>
              <div className="flex flex-wrap gap-2">
                {d.calendar.map((c: any) => (
                  <div key={c.year} className="rounded-lg border border-line px-3 py-2 text-center">
                    <div className="text-[11px] text-ink-3">{c.year}{c.partial ? "*" : ""}</div>
                    <Delta value={c.return_pct} digits={1} className="text-[13px]" />
                  </div>
                ))}
              </div>
              {d.calendar.some((c: any) => c.partial) ? <p className="mt-2 text-[11px] text-ink-3">* Partial year</p> : null}
            </div>
          ) : null}
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel title="Allocation" subtitle={`${d.allocation.holdings_count} holdings · top 10 = ${d.allocation.top10_pct?.toFixed(1)}%`} actions={<DataBadge meta={d.portfolio_meta} compact />}>
          {d.allocation.asset_classes.length === 0 ? <EmptyState title="No portfolio disclosure" body={d.portfolio_meta?.note} /> : (
            <>
              <div className="flex items-center gap-1 text-xs text-ink-3">Equity vs debt vs cash <LearnMore k="asset_allocation" /></div>
              <div className="mt-2"><StackBar parts={d.allocation.asset_classes.map((a: any) => ({ label: a.label, value: a.weight_pct }))}
                colors={{ equity: C.cat[0], debt: C.cat[1], cash: "#6b7385", other: "#4b5366" }} /></div>
              {d.allocation.market_cap.length ? <div className="mt-5"><div className="mb-2 text-xs text-ink-3">Market capitalisation</div><StackBar parts={d.allocation.market_cap.map((a: any) => ({ label: `${a.label} cap`, value: a.weight_pct }))} /></div> : null}
              {d.allocation.credit_ratings.length ? <div className="mt-5"><div className="mb-2 text-xs text-ink-3">Credit quality (debt)</div><StackBar parts={d.allocation.credit_ratings.map((a: any) => ({ label: a.label, value: a.weight_pct }))} /></div> : null}
              {d.allocation.sectors.length ? <div className="mt-6"><div className="mb-3 text-xs text-ink-3">Sectors</div><HBars rows={d.allocation.sectors.slice(0, 10).map((s: any) => ({ label: s.label, value: s.weight_pct }))} /></div> : null}
            </>
          )}
        </Panel>
        <Panel title="Top holdings" bodyClass="p-0">
          {d.top_holdings.length === 0 ? <EmptyState title="No holdings disclosed" /> : (
            <ul className="divide-y divide-line">
              {d.top_holdings.map((h: any) => (
                <li key={h.name} className="flex items-center gap-3 px-5 py-2.5 text-[13px]">
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-ink">{h.symbol && h.in_universe ? <Link href={`/stock/${h.symbol}`} className="hover:underline">{h.name}</Link> : h.name}</div>
                    <div className="text-[11px] capitalize text-ink-3">{h.asset_class}{h.sector ? ` · ${h.sector}` : ""}{h.rating ? ` · ${h.rating}` : ""}</div>
                  </div>
                  <div className="h-1.5 w-20 rounded-full bg-raised"><div className="h-1.5 rounded-full bg-accent" style={{ width: `${Math.min(100, h.weight_pct * 3)}%` }} /></div>
                  <span className="num w-14 text-right text-ink">{pct(h.weight_pct, 2, false)}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      {d.peers.length ? (
        <Panel title={`Peers in ${f.category}`} subtitle={d.category_rank ? `Rank ${d.category_rank.rank} of ${d.category_rank.of} by 1Y return` : undefined} bodyClass="p-0">
          <ul className="divide-y divide-line">
            {d.peers.map((p: any) => (
              <li key={p.code}><Link href={`/funds/${p.code}`} className="flex items-center justify-between px-5 py-2.5 text-[13px] hover:bg-raised/40"><span className="truncate text-ink-2">{p.name}</span><Delta value={p.returns?.["1Y"]} digits={1} /></Link></li>
            ))}
          </ul>
        </Panel>
      ) : null}
      <p className="text-[11px] text-ink-3">Past returns do not predict future returns. Mutual fund investments are subject to market risks; read all scheme documents. This page is research, not advice.</p>
    </div>
  );
}

function NavChart({ code }: { code: string }) {
  const [range, setRange] = useState<(typeof RANGES)[number]>("1Y");
  const { data } = useApi<any>(`/api/funds/${code}/nav?range=${range}`);
  const pts = data?.points || [];
  const chg = pts.length > 1 ? (pts[pts.length - 1].value / pts[0].value - 1) * 100 : null;
  return (
    <Panel bodyClass="p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 text-xs text-ink-3">NAV history {chg !== null ? <span>· {range} <Delta value={chg} digits={1} /></span> : null}</div>
        <Segmented value={range} onChange={setRange} size="sm" options={RANGES.map((r) => ({ value: r, label: r === "MAX" ? "Max" : r }))} />
      </div>
      {!data ? <Skeleton className="h-[320px]" /> : pts.length < 2 ? <div className="flex h-[320px] items-center justify-center"><EmptyState title="No NAV history for this range" /></div> : (
        <AreaChart points={pts} height={320} color={chg !== null && chg < 0 ? C.down : C.accent} format={(v) => `₹${v.toFixed(2)}`} />
      )}
    </Panel>
  );
}
