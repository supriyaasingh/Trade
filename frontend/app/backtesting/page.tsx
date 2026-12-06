"use client";
import { useState } from "react";
import { useApi } from "@/lib/api";
import { inr, pct } from "@/lib/format";
import { C, HBars, LineCompare } from "@/components/charts";
import { LearnMore } from "@/components/LearnMore";
import { Bullets, DataBadge, DataNotice, Delta, Disclosure, ErrorState, KV, LoadingPanel, PageHeader, Panel, Segmented, Stat } from "@/components/ui";

export default function Backtesting() {
  const [model, setModel] = useState<"logistic" | "gradient_boosting">("logistic");
  const { data: r, error, reload, loading } = useApi<any>(`/api/models/report?model=${model}`);
  if (error) return <ErrorState error={error} retry={reload} />;
  return (
    <div className="space-y-6">
      <PageHeader title="Backtesting"
        description="How the statistical model behaves on data it never saw: walk-forward validation, calibration and a cost- and tax-aware backtest. Read the limitations before the returns."
        actions={<Segmented value={model} onChange={setModel} options={[{ value: "logistic", label: "Logistic" }, { value: "gradient_boosting", label: "Gradient boosting" }]} />} />
      {!r ? <LoadingPanel rows={8} /> : <Report r={r} loading={loading} />}
    </div>
  );
}

function Report({ r, loading }: { r: any; loading: boolean }) {
  const o = r.out_of_sample;
  const b = r.backtest;
  const edge = o.available ? o.accuracy - o.naive_accuracy : null;
  return (
    <div className={`space-y-5 ${loading ? "opacity-60" : ""}`}>
      <DataNotice meta={{ source: "", status: r.data_status, as_of: null } as any} />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel title="Out-of-sample verdict" subtitle={`${r.model_label} · predicts ${r.label.toLowerCase()}`} actions={<DataBadge status={r.data_status} compact />}>
          {o.available ? (
            <>
              <div className="grid grid-cols-2 gap-x-4 gap-y-5 sm:grid-cols-4">
                <Stat label="AUC" value={o.auc.toFixed(3)} learn="auc" sub={<span className="text-[11px] text-ink-3">0.5 = coin flip</span>} />
                <Stat label="Accuracy" value={pct(o.accuracy * 100, 1, false)} sub={<span className="text-[11px] text-ink-3">naive {pct(o.naive_accuracy * 100, 1, false)}</span>} />
                <Stat label="Edge vs naive" value={<span className={edge! > 0.01 ? "text-up" : "text-ink-2"}>{edge! >= 0 ? "+" : ""}{(edge! * 100).toFixed(1)} pts</span>} />
                <Stat label="Brier score" value={o.brier.toFixed(3)} learn="brier" sub={<span className="text-[11px] text-ink-3">naive {o.brier_naive.toFixed(3)}</span>} />
              </div>
              <p className={`mt-5 rounded-lg border px-3 py-2.5 text-xs leading-relaxed ${o.auc < 0.55 ? "border-warn/25 bg-warn/[0.05] text-ink-2" : "border-line text-ink-2"}`}>
                {o.auc < 0.55 ? "No reliable edge: the model ranks winners above losers barely better than chance on unseen data. Treat its probabilities as weak context only."
                  : "Some ranking ability out of sample. Edges like this are fragile and can vanish when market conditions change."}
                {" "}{inr(o.n_predictions)} out-of-sample predictions.
              </p>
            </>
          ) : <p className="text-xs text-ink-3">{o.reason || "Not enough history to validate."}</p>}
        </Panel>
        <Panel title="Calibration" subtitle="When the model says 60%, does the stock rise about 60% of the time?">
          {o.available ? (
            <table className="w-full text-[13px]">
              <thead><tr className="text-[11px] uppercase tracking-wide text-ink-3"><th className="pb-2 text-left font-medium">Predicted band</th><th className="pb-2 text-right font-medium">Avg predicted</th><th className="pb-2 text-right font-medium">Observed</th><th className="pb-2 text-right font-medium">n</th></tr></thead>
              <tbody>{o.calibration.map((c: any) => (
                <tr key={c.bin} className="border-t border-line">
                  <td className="py-2 text-ink-2">{c.bin}</td><td className="num text-right">{pct(c.predicted * 100, 0, false)}</td>
                  <td className={`num text-right ${Math.abs(c.observed - c.predicted) > 0.1 ? "text-warn" : ""}`}>{pct(c.observed * 100, 0, false)}</td><td className="num text-right text-ink-3">{c.n}</td>
                </tr>
              ))}</tbody>
            </table>
          ) : null}
        </Panel>
      </div>

      {b.available ? (
        <Panel title="Backtest" subtitle={b.strategy}>
          <div className="grid grid-cols-2 gap-x-6 gap-y-5 md:grid-cols-4 xl:grid-cols-8">
            <Stat label="CAGR (pre-tax)" value={<Delta value={b.cagr_pct} digits={1} />} />
            <Stat label="CAGR after tax" value={<Delta value={b.cagr_after_tax_pct} digits={1} />} />
            <Stat label="NIFTY 50 CAGR" value={<Delta value={b.benchmark_cagr_pct} digits={1} />} />
            <Stat label="Volatility" value={pct(b.volatility_pct, 1, false)} learn="volatility" />
            <Stat label="Sharpe" value={b.sharpe} learn="sharpe" />
            <Stat label="Max drawdown" value={<span className="text-down">{pct(b.max_drawdown_pct, 1)}</span>} learn="drawdown" />
            <Stat label="Trades · hit rate" value={`${b.trades} · ${Math.round(b.hit_rate * 100)}%`} />
            <Stat label="Costs" value={`₹${inr(b.total_costs)}`} sub={<span className="text-[11px] text-ink-3">{b.cost_drag_pct_of_capital}% of capital</span>} />
          </div>
          <div className="mt-6">
            <LineCompare height={300} format={(v) => `₹${inr(v)}`} series={[
              { name: "Strategy", color: C.accent, points: b.curve.map((p: any) => ({ time: p.date, value: p.equity })) },
              { name: "NIFTY 50", color: "#6b7385", points: b.curve.map((p: any) => ({ time: p.date, value: p.benchmark })) },
            ]} />
          </div>
          <p className="mt-4 rounded-lg border border-warn/25 bg-warn/[0.05] px-3 py-2.5 text-xs leading-relaxed text-ink-2">{b.statistical_note}</p>
          <div className="mt-4">
            <Disclosure title="Costs, taxes and assumptions">
              <KV rows={[
                { k: "Period", v: `${b.start} to ${b.end} (${b.years} years)` },
                { k: "Starting capital", v: `₹${inr(b.capital)}` },
                { k: "Final equity (pre / post tax)", v: `₹${inr(b.final_equity)} / ₹${inr(b.final_equity_after_tax)}` },
                { k: "Estimated tax", v: `₹${inr(b.estimated_tax)}` },
                { k: "Turnover", v: `${b.turnover_x}×` },
                { k: "Brokerage", v: `${b.costs.brokerage_pct * 100}% capped at ₹${b.costs.brokerage_cap}` },
                { k: "STT · stamp duty", v: `${b.costs.stt_pct * 100}% · ${b.costs.stamp_duty_buy_pct * 100}% on buys` },
                { k: "Slippage", v: `${b.costs.base_slippage_bps} bps + impact ${b.costs.impact_bps_per_pct_adv} bps per 1% of ADV` },
                { k: "Survivorship", v: b.survivorship },
              ]} />
              <p className="mt-3 text-[11px] text-ink-3">{b.costs.note}</p>
            </Disclosure>
          </div>
        </Panel>
      ) : <Panel title="Backtest"><p className="text-xs text-ink-3">{b.reason}</p></Panel>}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel title="What the model weighs" subtitle="Standardised coefficients: sign shows direction, size shows influence">
          <HBars rows={r.feature_weights.map((f: any) => ({ label: f.feature, value: Math.abs(f.weight), key: f.feature }))} unit="" color={C.accent} digits={2} />
          <p className="mt-3 text-[11px] text-ink-3">Negative weights (shown by magnitude): {r.feature_weights.filter((f: any) => f.weight < 0).map((f: any) => f.feature).join(", ") || "none"}.</p>
        </Panel>
        <Panel title="Validation method">
          <KV rows={[
            { k: "Method", v: r.validation.method },
            { k: "Purging", v: r.validation.purge },
            { k: "Embargo", v: `${r.validation.embargo_days} sessions` },
            { k: "Horizon", v: `${r.horizon_days} sessions`, learn: "walk_forward" },
          ]} />
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[460px] text-xs">
              <thead><tr className="text-[10px] uppercase tracking-wide text-ink-3"><th className="pb-2 text-left font-medium">Test window</th><th className="pb-2 text-right font-medium">Train n</th><th className="pb-2 text-right font-medium">Accuracy</th><th className="pb-2 text-right font-medium">Base rate</th><th className="pb-2 text-right font-medium">AUC</th></tr></thead>
              <tbody>{r.validation.folds.map((f: any) => (
                <tr key={f.test_start} className="border-t border-line"><td className="py-1.5 text-ink-2">{f.test_start} → {f.test_end}</td><td className="num text-right">{inr(f.n_train)}</td>
                  <td className="num text-right">{pct(f.accuracy * 100, 1, false)}</td><td className="num text-right text-ink-3">{pct(f.base_rate * 100, 1, false)}</td><td className="num text-right">{f.auc?.toFixed(3) ?? "—"}</td></tr>
              ))}</tbody>
            </table>
          </div>
        </Panel>
      </div>

      <Panel title="Limitations"><Bullets items={r.limitations} tone="warn" /><p className="mt-3 text-[11px] text-ink-3">Inputs: {r.features.join(", ")}. <LearnMore k="walk_forward" label="About walk-forward testing" /></p></Panel>
    </div>
  );
}
