"use client";
import { inr, pct } from "@/lib/format";
import { LearnMore } from "./LearnMore";

export const HORIZON_OPTS = [
  { value: "intraday", label: "Intraday", hint: "Minutes to one session" },
  { value: "swing", label: "Short-term / swing", hint: "1 week to 3 months" },
  { value: "medium", label: "Medium-term", hint: "3 to 12 months" },
  { value: "long", label: "Long-term", hint: "1 to 5+ years" },
] as const;
export function Plan({ plan }: { plan: any }) {
  if (!plan.available) return <p className="text-ink-3">Plan unavailable: {plan.blockers?.join(" ")}</p>;
  if (!plan.entry_zone) return (
    <div>
      <div className="font-medium text-ink">No long setup ({plan.bias})</div>
      <ul className="mt-1 space-y-1 text-ink-3">{plan.blockers?.map((b: string) => <li key={b}>• {b}</li>)}</ul>
    </div>
  );
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <span className="font-medium text-ink">{plan.setup}</span>
        {plan.illustrative_only ? <span className="rounded border border-serious/40 px-1.5 text-[10px] text-serious">Illustrative only</span> :
          plan.actionable ? <span className="rounded border border-up/40 px-1.5 text-[10px] text-up-ink">Fresh data</span> : null}
      </div>
      <dl className="num grid grid-cols-2 gap-x-3 gap-y-1">
        <dt className="text-ink-3">Entry zone</dt><dd className="text-right">{inr(plan.entry_zone[0], 2)} – {inr(plan.entry_zone[1], 2)}</dd>
        <dt className="text-ink-3">Stop-loss</dt><dd className="text-right text-down-ink">{inr(plan.stop_loss, 2)} ({pct(-plan.risk_pct)})</dd>
        <dt className="text-ink-3">Target 1 / 2</dt><dd className="text-right text-up-ink">{inr(plan.target_1, 2)} / {inr(plan.target_2, 2)}</dd>
        <dt className="flex items-center gap-1 text-ink-3">Risk/reward <LearnMore k="risk_reward" /></dt><dd className="text-right">{plan.risk_reward_t1?.toFixed(2)} : 1</dd>
      </dl>
      <div className="text-ink-3">{plan.holding_period}</div>
      {plan.blockers?.length ? <div className="text-serious">{plan.blockers[0]}</div> : null}
    </div>
  );
}

export function Scenarios({ s }: { s: any }) {
  if (!s.available) return <p className="text-ink-3">{s.reason}</p>;
  const tone: Record<string, string> = { bull: "text-up-ink", base: "text-ink", bear: "text-down-ink" };
  return (
    <div className="space-y-2">
      <div className="font-medium text-ink">{s.horizon} scenarios (illustrative)</div>
      {(["bull", "base", "bear"] as const).map((k) => {
        const c = s.cases[k];
        const v = c.implied_value_change_pct ?? c.implied_value_cagr_pct;
        return (
          <div key={k} className="flex items-start justify-between gap-2" title={c.assumption}>
            <span className="w-10 capitalize text-ink-3">{k}</span>
            <span className="flex-1 text-ink-3">{c.assumption}</span>
            <span className={`num whitespace-nowrap ${tone[k]}`}>{pct(v, 1)}{c.implied_value_cagr_pct !== undefined ? "/yr" : ""}</span>
          </div>
        );
      })}
      <p className="text-[10px] text-ink-3">{s.caveat}</p>
    </div>
  );
}

