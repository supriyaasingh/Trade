"use client";
import Link from "next/link";
import { Suspense, useMemo, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { qs, useApi } from "@/lib/api";
import { crore, inr, pct } from "@/lib/format";
import { Breakdown } from "@/components/Breakdown";
import { PriceChart } from "@/components/charts";
import { LearnMore } from "@/components/LearnMore";
import { HORIZON_OPTS, Plan, Scenarios } from "@/components/Plans";
import {
  BulletList, Change, Collapsible, DataBadge, ErrorBox, Loading, MetricRow, ScoreBar, Section, StatusPill, Tabs,
} from "@/components/ui";

type H = "intraday" | "swing" | "medium" | "long";

function StockPage() {
  const { symbol } = useParams<{ symbol: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const h = (sp.get("horizon") as H) || "long";
  const sym = String(symbol).toUpperCase();
  const { data: c, error, loading, reload } = useApi<any>(`/api/stocks/${sym}/card${qs({ horizon: h })}`);

  if (error) return <ErrorBox error={error} retry={reload} />;
  if (loading && !c) return <Loading label={`Researching ${sym}`} />;
  if (!c) return null;
  const e = c.explanation;
  const sc = c.scores;

  return (
    <div className="space-y-5">
      {/* ---------- header ---------- */}
      <div className="card fade-in p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight">{c.name}</h1>
              <span className="rounded border border-line px-1.5 py-0.5 text-xs text-ink-2">{c.exchange}: {c.symbol}</span>
              <StatusPill code={c.status.code} label={c.status.label} />
            </div>
            <div className="mt-1 text-sm text-ink-3">{c.sector} · {c.industry} · <span className="capitalize">{c.cap_tier}</span> cap</div>
            <div className="mt-2 flex flex-wrap gap-1">
              {c.indices.map((i: string) => <span key={i} className="rounded-full border border-line px-2 py-0.5 text-[10px] text-ink-3">{i}</span>)}
            </div>
          </div>
          <div className="text-right">
            <div className="num text-3xl font-semibold">₹{inr(c.price, 2)}</div>
            <Change value={c.change_pct} className="text-sm" />
            <div className="mt-1 text-xs text-ink-3">M-cap {crore(c.market_cap_cr)} · free float {crore(c.free_float_mcap_cr)}</div>
            <div className="mt-2"><DataBadge meta={c.data.quote} /></div>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <Tabs value={h} onChange={(v) => router.replace(`/stock/${sym}?horizon=${v}`)} options={HORIZON_OPTS.map((o) => ({ ...o }))} />
          <div className="flex gap-2">
            <Link href={`/compare?symbols=${sym}`} className="rounded-md border border-line px-3 py-1.5 text-xs hover:bg-surface-2">Compare</Link>
            <Link href={`/alerts?symbol=${sym}`} className="rounded-md border border-line px-3 py-1.5 text-xs hover:bg-surface-2">Set alert</Link>
            <Link href={`/portfolio?add=${sym}`} className="rounded-md border border-line px-3 py-1.5 text-xs hover:bg-surface-2">Add to paper portfolio</Link>
          </div>
        </div>
        <ul className="mt-3 space-y-0.5 text-xs text-ink-3">{c.status.reasons.map((r: string) => <li key={r}>• {r}</li>)}</ul>
        <p className="mt-2 text-[11px] text-ink-3">The status is a research label, not a buy or sell instruction.</p>
      </div>

      {/* ---------- scores ---------- */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <ScoreTile title={`${c.horizon_label} score`} r={sc.overall} big />
        <ScoreTile title="Technical" r={sc.technical} />
        <ScoreTile title="Fundamental" r={sc.fundamental} />
        <ScoreTile title="Valuation" r={sc.valuation} />
        <ScoreTile title="Risk (higher = riskier)" r={sc.risk} invert />
      </div>

      {/* ---------- chart ---------- */}
      <ChartSection sym={sym} plan={c.plan} />

      {/* ---------- explanation first ---------- */}
      <Section title="What is happening, and why this stock appears" subtitle="Plain-English answers built from the numbers below">
        <p className="text-sm leading-relaxed text-ink">{e.what_is_happening}</p>
        <div className="mt-5 grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          <Q n={2} title="Why is it appearing?"><BulletList items={e.why_appearing} /></Q>
          <Q n={3} title="What data supports it?"><BulletList items={e.supporting_data.length ? e.supporting_data : ["No metric scores strongly in its favour."]} /></Q>
          <Q n={4} title="What makes it interesting?"><BulletList items={e.what_makes_it_interesting} /></Q>
          <Q n={5} title="What could make it rise?"><BulletList items={e.could_rise} tone="up" /></Q>
          <Q n={6} title="What could make it fall?"><BulletList items={e.could_fall} tone="down" /></Q>
          <Q n={7} title="Which horizon suits it?">
            <div className="space-y-2">
              {Object.entries(e.suitability).map(([k, v]: any) => (
                <button key={k} onClick={() => router.replace(`/stock/${sym}?horizon=${k}`)} className="block w-full text-left">
                  <ScoreBar value={v.score} label={`${k[0].toUpperCase()}${k.slice(1)}: ${v.verdict}`} />
                </button>
              ))}
            </div>
          </Q>
          <Q n={8} title="What is the valuation?"><p className="text-sm text-ink-2">{e.valuation}</p></Q>
          <Q n={9} title="What is the downside risk?"><p className="text-sm text-ink-2">{e.downside_risk}</p></Q>
          <Q n={10} title="What would invalidate the thesis?"><BulletList items={e.invalidation.length ? e.invalidation : ["See the risks listed above."]} tone="warn" /></Q>
          <Q n={11} title="What should I monitor next?"><BulletList items={e.monitor_next} /></Q>
        </div>
      </Section>

      <div className="grid gap-5 lg:grid-cols-3">
        <Section title="Bull case" className="border-up/30"><BulletList items={c.bull_case} tone="up" /></Section>
        <Section title="Bear case" className="border-down/30"><BulletList items={c.bear_case} tone="down" /></Section>
        <Section title={c.plan ? "Entry / exit analysis" : "Scenarios"} subtitle={c.plan ? "Levels for analysis, not orders" : "What the assumptions imply"}>
          {c.plan ? <Plan plan={c.plan} /> : c.scenarios ? <Scenarios s={c.scenarios} /> : null}
          {c.plan?.invalidation ? <div className="mt-3"><BulletList items={c.plan.invalidation} tone="warn" /></div> : null}
          {c.plan?.thesis ? <p className="mt-3 text-xs text-ink-3">{c.plan.thesis}</p> : null}
          {c.plan?.rr_formula ? <p className="mt-2 font-mono text-[11px] text-ink-3">{c.plan.rr_formula.substituted}</p> : null}
          {c.guidance ? <p className="mt-3 text-xs text-ink-2">Management guidance: {c.guidance}</p> : null}
        </Section>
      </div>

      <Section title="How the score was calculated" subtitle="Every component, weight and metric. Missing data is excluded, never invented.">
        <Breakdown result={sc.overall} />
        <div className="mt-4 grid gap-3 lg:grid-cols-2">
          {(["technical", "fundamental", "valuation", "risk"] as const).map((k) => (
            <Collapsible key={k} title={<span className="text-sm capitalize">{k} score breakdown</span>}>
              <Breakdown result={sc[k]} invert={k === "risk"} />
            </Collapsible>
          ))}
        </div>
      </Section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Key financial metrics" right={<DataBadge meta={c.data.financials} compact />}>
          <div className="grid gap-x-8 sm:grid-cols-2">
            {c.key_metrics.map((m: any) => <MetricRow key={m.key} label={m.label} display={m.display} learnKey={m.learn_key} missing={m.missing_reason} />)}
          </div>
        </Section>
        <div className="space-y-5">
          <Section title="Historical performance">
            <Perf p={c.historical_performance} />
          </Section>
          <Section title={<span className="flex items-center gap-1">Downside risk <LearnMore k="var" /></span>}>
            {c.downside_risk.available ? (
              <div className="grid grid-cols-3 gap-3 text-center">
                <Mini label={`95% VaR (${c.downside_risk.horizon_days}d)`} value={pct(c.downside_risk.historical_var95_pct, 1)} tone="down" />
                <Mini label="Expected shortfall" value={pct(c.downside_risk.expected_shortfall_pct, 1)} tone="down" />
                <Mini label="Worst window" value={pct(c.downside_risk.worst_period_pct, 1)} tone="down" />
              </div>
            ) : <p className="text-sm text-ink-3">{c.downside_risk.reason}</p>}
            <p className="mt-3 text-xs text-ink-3">{c.downside_risk.method}</p>
          </Section>
        </div>
      </div>

      <PredictionSection sym={sym} />
      <FormulaSection sym={sym} />
      <FinancialsSection sym={sym} />

      <Section title="Confidence and limitations">
        <div className="flex flex-wrap gap-4 text-sm">
          <span>Confidence: <span className="font-medium">{c.confidence.level}</span> ({Math.round(c.confidence.value * 100)}%)</span>
          <span>Uncertainty band: ±{c.confidence.uncertainty} points</span>
          <span>Data coverage: {Math.round(c.confidence.coverage * 100)}% of weight</span>
        </div>
        <div className="mt-3"><BulletList items={c.confidence.limitations} tone="warn" /></div>
        <p className="mt-4 rounded-md border border-line bg-bg p-3 text-xs text-ink-3">{c.disclaimer}</p>
      </Section>
    </div>
  );
}

function Q({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-line p-4">
      <div className="mb-2 flex items-center gap-2 text-xs font-medium text-ink"><span className="num flex h-5 w-5 items-center justify-center rounded-full bg-accent/20 text-[10px] text-accent">{n}</span>{title}</div>
      {children}
    </div>
  );
}

function ScoreTile({ title, r, big, invert }: { title: string; r: any; big?: boolean; invert?: boolean }) {
  return (
    <div className={`card fade-in p-4 ${big ? "border-accent/40" : ""}`}>
      <div className="text-xs text-ink-2">{title}</div>
      <div className="mt-1 flex items-baseline gap-1">
        <span className={`num font-semibold ${big ? "text-3xl" : "text-2xl"}`}>{r.score?.toFixed(0) ?? "n/a"}</span>
        <span className="text-xs text-ink-3">±{r.uncertainty}</span>
      </div>
      <div className="mt-2"><ScoreBar value={r.score} invert={invert} uncertainty={r.uncertainty} /></div>
      <div className="mt-2 text-[11px] text-ink-3">{r.confidence} confidence</div>
    </div>
  );
}

function Mini({ label, value, tone }: { label: string; value: string; tone?: "up" | "down" }) {
  return (
    <div className="rounded-lg border border-line p-3">
      <div className="text-[11px] text-ink-3">{label}</div>
      <div className={`num mt-1 text-lg ${tone === "down" ? "text-down-ink" : tone === "up" ? "text-up-ink" : "text-ink"}`}>{value}</div>
    </div>
  );
}

function Perf({ p }: { p: any }) {
  const rows = [["1 month", p.return_1m, p.nifty_1m], ["3 months", p.return_3m, p.nifty_3m], ["1 year", p.return_1y, p.nifty_1y]];
  return (
    <div>
      <table className="w-full text-sm">
        <thead><tr className="text-xs text-ink-3"><th className="text-left font-normal">Period</th><th className="text-right font-normal">Stock</th><th className="text-right font-normal">NIFTY 50</th><th className="text-right font-normal">Difference</th></tr></thead>
        <tbody>
          {rows.map(([l, s, n]: any) => (
            <tr key={l} className="border-t border-line/60"><td className="py-1.5 text-ink-2">{l}</td><td className="text-right"><Change value={s} /></td><td className="text-right"><Change value={n} /></td>
              <td className="text-right"><Change value={s !== null && n !== null ? s - n : null} /></td></tr>
          ))}
        </tbody>
      </table>
      <div className="mt-3 flex justify-between text-xs text-ink-3">
        <span>Max drawdown (1y): <span className="num text-down-ink">{pct(p.max_drawdown_1y, 1)}</span></span>
        <span>52w range: <span className="num text-ink">₹{inr(p.week52_low, 2)} – ₹{inr(p.week52_high, 2)}</span></span>
      </div>
    </div>
  );
}

function ChartSection({ sym, plan }: { sym: string; plan: any }) {
  const [iv, setIv] = useState<"1d" | "5m">("1d");
  const { data, error } = useApi<any>(`/api/stocks/${sym}/candles?interval=${iv}`);
  const levels = useMemo(() => (plan?.entry_zone ? [
    { price: plan.stop_loss, label: "Stop", color: "#dc3c3d" },
    { price: plan.target_1, label: "T1", color: "#0aac23" },
    { price: plan.target_2, label: "T2", color: "#0aac23" },
  ] : []), [plan]);
  return (
    <Section title="Price chart" subtitle={iv === "1d" ? "Daily candles with EMA 20 (blue), 50 (orange), 200 (violet)" : "5-minute candles with EMA 9 (blue), 21 (orange) and VWAP (aqua, dashed)"}
      right={<div className="flex items-center gap-2">{data ? <DataBadge meta={data.meta} compact /> : null}
        <Tabs value={iv} onChange={setIv} options={[{ value: "1d", label: "Daily" }, { value: "5m", label: "Intraday 5m" }]} /></div>}>
      {error ? <ErrorBox error={error} /> : !data ? <Loading /> : data.candles.length === 0 ? (
        <p className="py-10 text-center text-sm text-ink-3">{data.meta.note || "No data available for this interval."}</p>
      ) : <PriceChart candles={data.candles} intraday={iv === "5m"} levels={levels} />}
    </Section>
  );
}

function PredictionSection({ sym }: { sym: string }) {
  const [model, setModel] = useState<"logistic" | "gradient_boosting">("logistic");
  const { data: p, error } = useApi<any>(`/api/stocks/${sym}/prediction?model=${model}`);
  return (
    <Section title="Statistical model estimate" subtitle="A probability from a model validated out of sample. Read it together with the model's track record."
      right={<Tabs value={model} onChange={setModel} options={[{ value: "logistic", label: "Logistic" }, { value: "gradient_boosting", label: "Gradient boosting" }]} />}>
      {error ? <ErrorBox error={error} /> : !p ? <Loading label="Training / loading model" /> : !p.available ? <p className="text-sm text-ink-3">{p.reason}</p> : (
        <div className="grid gap-4 md:grid-cols-[1fr_2fr]">
          <div className="grid grid-cols-2 gap-3">
            <Mini label={`P(up in ${p.horizon_days} sessions)`} value={`${Math.round(p.probability_up * 100)}%`} />
            <Mini label="Confidence" value={p.confidence} />
            <Mini label="Expected volatility" value={pct(p.expected_volatility_pct, 1, false)} />
            <Mini label="Downside (5th pct)" value={pct(p.downside_var95_pct, 1)} tone="down" />
          </div>
          <div className="space-y-3 text-sm">
            <div className="rounded-lg border border-line p-3">
              <div className="text-xs text-ink-3">Expected return range (10th · median · 90th percentile)</div>
              <div className="num mt-1 text-lg"><span className="text-down-ink">{pct(p.expected_return_range_pct.p10, 1)}</span> · {pct(p.expected_return_range_pct.median, 1)} · <span className="text-up-ink">{pct(p.expected_return_range_pct.p90, 1)}</span></div>
              <div className="mt-1 text-xs text-ink-3">{p.expected_return_range_pct.basis}</div>
            </div>
            <p className="text-ink-2">{p.explanation}</p>
            <p className={`rounded-md border p-2 text-xs ${p.confidence === "low" ? "border-warn/40 bg-warn/5 text-warn" : "border-line text-ink-2"}`}>
              Out-of-sample AUC {p.model_oos_auc} <LearnMore k="auc" /> · {p.model_verdict} <Link href="/models" className="ml-1 text-accent hover:underline">See full validation →</Link>
            </p>
          </div>
        </div>
      )}
    </Section>
  );
}

function FormulaSection({ sym }: { sym: string }) {
  const { data } = useApi<any>(`/api/stocks/${sym}/formulas`);
  return (
    <Section title="Formulas, worked through with this company's numbers" subtitle="Financial amounts in ₹ crore">
      {!data ? <Loading /> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {data.formulas.map((f: any, i: number) => (
            <div key={i} className="rounded-lg border border-line p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-medium text-ink">{f.name}</span>
                <LearnMore k={f.key === "obi" ? "obi" : f.key === "rr" ? "risk_reward" : f.key} />
              </div>
              <code className="mt-2 block font-mono text-ink-3">{f.formula}</code>
              <code className="mt-1 block font-mono text-ink">{f.substituted}</code>
              <p className="mt-2 text-ink-2">{f.interpretation}</p>
              {f.caveat ? <p className="mt-1 text-warn">{f.caveat}</p> : null}
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}

function FinancialsSection({ sym }: { sym: string }) {
  const { data } = useApi<any>(`/api/stocks/${sym}/financials`);
  if (!data) return null;
  const cols = ["revenue", "ebit", "net_profit", "eps", "operating_cash_flow", "capex", "total_debt", "equity"];
  const labels: Record<string, string> = { revenue: "Revenue", ebit: "EBIT", net_profit: "Net profit", eps: "EPS (₹)", operating_cash_flow: "Operating CF", capex: "Capex", total_debt: "Debt", equity: "Equity" };
  return (
    <Section title="Financial statements" subtitle={data.unit} right={<DataBadge meta={data.meta} compact />}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-xs">
          <thead><tr className="text-ink-3"><th className="py-1 text-left font-normal">Metric</th>{data.annual.map((a: any) => <th key={a.fiscal_year} className="text-right font-normal">FY{String(a.fiscal_year).slice(2)}</th>)}</tr></thead>
          <tbody>
            {cols.map((k) => (
              <tr key={k} className="border-t border-line/60"><td className="py-1.5 text-ink-2">{labels[k]}</td>
                {data.annual.map((a: any) => <td key={a.fiscal_year} className="num text-right">{inr(a[k], k === "eps" ? 2 : 0)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[640px] text-xs">
          <thead><tr className="text-ink-3"><th className="py-1 text-left font-normal">Shareholding</th>{data.shareholding.map((s: any) => <th key={s.quarter} className="text-right font-normal">{s.quarter}</th>)}</tr></thead>
          <tbody>
            {(["promoter_pct", "promoter_pledged_pct", "fii_pct", "dii_pct", "public_pct"] as const).map((k) => (
              <tr key={k} className="border-t border-line/60"><td className="py-1.5 text-ink-2">{{ promoter_pct: "Promoter %", promoter_pledged_pct: "Pledged (of promoter) %", fii_pct: "FII %", dii_pct: "DII %", public_pct: "Public %" }[k]}</td>
                {data.shareholding.map((s: any) => <td key={s.quarter} className="num text-right">{s[k].toFixed(2)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

export default function Page() {
  return <Suspense fallback={<Loading />}><StockPage /></Suspense>;
}
