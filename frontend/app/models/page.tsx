"use client";
import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { inr, pct } from "@/lib/format";
import { C, LineCompare } from "@/components/charts";
import { LearnMore } from "@/components/LearnMore";
import { BulletList, ErrorBox, Loading, PageHeader, Section, Tabs } from "@/components/ui";

export default function Models() {
  const [model, setModel] = useState<"logistic" | "gradient_boosting">("logistic");
  const [h, setH] = useState<"10" | "21" | "42">("21");
  const { data, error, loading, reload } = useApi<any>(`/api/models/report?model=${model}&horizon=${h}`);
  const series = useMemo(() => data?.backtest?.available ? [
    { name: "Strategy (after costs, before tax)", color: C.s1, points: data.backtest.curve.map((p: any) => ({ time: p.date, value: p.equity })) },
    { name: "NIFTY 50 (buy and hold)", color: C.s2, points: data.backtest.curve.filter((p: any) => p.benchmark).map((p: any) => ({ time: p.date, value: p.benchmark })) },
  ] : [], [data]);
  return (
    <div className="space-y-5">
      <PageHeader title="Model lab" subtitle="How the prediction models perform on data they have never seen: walk-forward validation, a calibration check, and a backtest with Indian transaction costs, slippage, liquidity limits and tax."
        right={<div className="flex gap-2">
          <Tabs value={model} onChange={setModel} options={[{ value: "logistic", label: "Logistic regression" }, { value: "gradient_boosting", label: "Gradient boosting" }]} />
          <Tabs value={h} onChange={setH} options={[{ value: "10", label: "10d" }, { value: "21", label: "21d" }, { value: "42", label: "42d" }]} />
        </div>} />
      {error ? <ErrorBox error={error} retry={reload} /> : loading && !data ? <Loading label="Training models with walk-forward validation (first run takes a few seconds)" /> : data ? (
        <>
          <Section title="Out-of-sample verdict">
            <p className={`text-lg ${data.out_of_sample.auc < 0.53 ? "text-warn" : "text-ink"}`}>{data.out_of_sample.verdict}</p>
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
              <Stat label={<>AUC <LearnMore k="auc" /></>} value={data.out_of_sample.auc?.toFixed(3)} sub="0.500 = coin flip" />
              <Stat label="Accuracy" value={pct(data.out_of_sample.accuracy * 100, 1, false)} sub={`naive ${pct(data.out_of_sample.naive_accuracy * 100, 1, false)}`} />
              <Stat label={<>Brier <LearnMore k="brier" /></>} value={data.out_of_sample.brier.toFixed(4)} sub={`naive ${data.out_of_sample.brier_naive.toFixed(4)}`} />
              <Stat label="Base rate (up)" value={pct(data.out_of_sample.base_rate_up * 100, 1, false)} />
              <Stat label="OOS predictions" value={inr(data.out_of_sample.n_predictions)} />
              <Stat label="Folds" value={String(data.validation.folds.length)} />
            </div>
            <p className="mt-4 text-sm text-ink-2">{data.model_label}. Target: {data.label}.</p>
          </Section>
          <div className="grid gap-5 lg:grid-cols-2">
            <Section title={<span className="flex items-center gap-1">Validation design <LearnMore k="walk_forward" /></span>}>
              <BulletList items={[data.validation.method, data.validation.purge, `Embargo of ${data.validation.embargo_days} sessions after each purge`, data.backtest.survivorship || "", "Features use only data available at each day's close"].filter(Boolean)} />
              <table className="mt-4 w-full text-xs">
                <thead><tr className="text-ink-3"><th className="text-left font-normal">Test window</th><th className="text-right font-normal">Train rows</th><th className="text-right font-normal">Accuracy</th><th className="text-right font-normal">Base rate</th><th className="text-right font-normal">AUC</th></tr></thead>
                <tbody>{data.validation.folds.map((f: any) => (
                  <tr key={f.test_start} className="border-t border-line/60"><td className="py-1">{f.test_start} → {f.test_end}</td><td className="num text-right">{inr(f.n_train)}</td>
                    <td className="num text-right">{(f.accuracy * 100).toFixed(1)}%</td><td className="num text-right">{(f.base_rate * 100).toFixed(1)}%</td><td className="num text-right">{f.auc?.toFixed(3) ?? "—"}</td></tr>
                ))}</tbody>
              </table>
            </Section>
            <Section title="Calibration" subtitle="When the model says X%, how often did prices actually rise?">
              <table className="w-full text-xs">
                <thead><tr className="text-ink-3"><th className="text-left font-normal">Predicted bucket</th><th className="text-right font-normal">Avg predicted</th><th className="text-right font-normal">Observed</th><th className="text-right font-normal">n</th></tr></thead>
                <tbody>{data.out_of_sample.calibration.map((c: any) => (
                  <tr key={c.bin} className="border-t border-line/60"><td className="py-1">{c.bin}</td><td className="num text-right">{(c.predicted * 100).toFixed(1)}%</td><td className="num text-right">{(c.observed * 100).toFixed(1)}%</td><td className="num text-right">{inr(c.n)}</td></tr>
                ))}</tbody>
              </table>
              {data.feature_weights ? (
                <>
                  <div className="mt-5 mb-1 text-xs text-ink-3">Standardised feature weights (logistic)</div>
                  <table className="w-full text-xs"><tbody>{data.feature_weights.map((f: any) => (
                    <tr key={f.feature} className="border-t border-line/60"><td className="py-1 text-ink-2">{f.feature}</td><td className={`num text-right ${f.weight >= 0 ? "text-up-ink" : "text-down-ink"}`}>{f.weight > 0 ? "+" : ""}{f.weight.toFixed(3)}</td></tr>
                  ))}</tbody></table>
                </>
              ) : null}
            </Section>
          </div>
          {data.backtest.available ? (
            <Section title="Backtest on out-of-sample predictions" subtitle={data.backtest.strategy}>
              <LineCompare series={series} />
              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
                <Stat label="CAGR (after costs)" value={pct(data.backtest.cagr_pct, 1)} />
                <Stat label="CAGR after est. tax" value={pct(data.backtest.cagr_after_tax_pct, 1)} />
                <Stat label="NIFTY 50 CAGR" value={pct(data.backtest.benchmark_cagr_pct, 1)} />
                <Stat label="Sharpe" value={String(data.backtest.sharpe ?? "—")} />
                <Stat label="Max drawdown" value={pct(data.backtest.max_drawdown_pct, 1)} />
                <Stat label="Hit rate" value={data.backtest.hit_rate != null ? pct(data.backtest.hit_rate * 100, 0, false) : "—"} />
                <Stat label="Costs paid" value={`₹${inr(data.backtest.total_costs)}`} sub={`${data.backtest.cost_drag_pct_of_capital}% of capital`} />
                <Stat label="Est. tax (STCG)" value={`₹${inr(data.backtest.estimated_tax)}`} />
              </div>
              <p className="mt-4 rounded-md border border-warn/40 bg-warn/5 p-3 text-sm text-warn">{data.backtest.statistical_note}</p>
              <details className="mt-3 text-xs text-ink-3">
                <summary className="cursor-pointer">Cost model assumptions</summary>
                <pre className="mt-2 overflow-x-auto rounded border border-line bg-bg p-3">{JSON.stringify(data.backtest.costs, null, 2)}</pre>
              </details>
            </Section>
          ) : null}
          <Section title="Limitations"><BulletList items={data.limitations} tone="warn" /></Section>
        </>
      ) : null}
    </div>
  );
}

function Stat({ label, value, sub }: { label: React.ReactNode; value?: string; sub?: string }) {
  return (
    <div className="rounded-lg border border-line p-3">
      <div className="flex items-center gap-1 text-[11px] text-ink-3">{label}</div>
      <div className="num mt-1 text-base">{value ?? "—"}</div>
      {sub ? <div className="text-[10px] text-ink-3">{sub}</div> : null}
    </div>
  );
}
