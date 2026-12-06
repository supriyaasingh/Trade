"use client";
import { inr, pct } from "@/lib/format";
import { LearnMore } from "./LearnMore";
import { Bullets, Disclosure, Meter, scoreTone } from "./ui";

export const HORIZONS = [
  { value: "intraday", label: "Intraday", hint: "Minutes to one session" },
  { value: "swing", label: "Swing", hint: "1 week to 3 months" },
  { value: "medium", label: "Medium-term", hint: "3 to 12 months" },
  { value: "long", label: "Long-term", hint: "1 to 5+ years" },
] as const;
export type Horizon = (typeof HORIZONS)[number]["value"];

/**
 * Full transparency for a score: the weighted formula, each component, and for every metric its
 * input value, its 0-100 score and why. Missing metrics are listed, never guessed.
 */
export function ScoreExplain({ result, invert = false }: { result: any; invert?: boolean }) {
  if (!result) return null;
  return (
    <div>
      <div className="mb-4 grid grid-cols-3 gap-3 text-xs">
        <Fact label="Confidence" value={`${result.confidence} · ${Math.round(result.confidence_value * 100)}%`} />
        <Fact label="Data completeness" value={`${Math.round(result.coverage * 100)}% of weight`} />
        <Fact label="Uncertainty" value={`± ${result.uncertainty} points`} />
      </div>
      <div className="mb-4 rounded-lg border border-line bg-bg-2 px-3 py-2.5">
        <div className="eyebrow mb-1">Calculation</div>
        <code className="block font-mono text-[11px] leading-relaxed text-ink-2">{result.calculation}</code>
      </div>
      <div>
        {result.components.map((c: any) => (
          <Disclosure key={c.key}
            title={<span className="flex items-center gap-2">{c.name}<span className="text-xs text-ink-3">weight {c.weight}%</span></span>}
            right={<span className="flex w-36 items-center gap-2"><Meter value={c.score} invert={invert} /><span className={`num w-7 text-right text-xs font-semibold ${scoreTone(c.score, invert).text}`}>{c.score === null ? "n/a" : Math.round(c.score)}</span></span>}>
            {c.note ? <p className="mb-2 text-xs text-ink-3">{c.note}</p> : null}
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-xs">
                <thead>
                  <tr className="text-left text-[10px] uppercase tracking-wide text-ink-3">
                    <th className="pb-1.5 font-medium">Metric</th><th className="pb-1.5 text-right font-medium">Input</th><th className="pb-1.5 text-right font-medium">Score</th><th className="pb-1.5 pl-4 font-medium">Why</th>
                  </tr>
                </thead>
                <tbody>
                  {c.metrics.map((m: any) => (
                    <tr key={m.key} className="border-t border-line align-top">
                      <td className="py-2 pr-3 text-ink-2"><span className="flex items-center gap-1">{m.label}{m.learn_key ? <LearnMore k={m.learn_key} /> : null}</span></td>
                      <td className={`num py-2 text-right whitespace-nowrap ${m.score === null ? "text-ink-3" : "text-ink"}`}>{m.display}</td>
                      <td className={`num py-2 text-right ${scoreTone(m.score, invert).text}`}>{m.score === null ? "—" : Math.round(m.score)}</td>
                      <td className="py-2 pl-4 leading-relaxed text-ink-3">{m.explanation}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Disclosure>
        ))}
      </div>
      {result.missing?.length ? (
        <p className="mt-4 rounded-lg border border-warn/25 bg-warn/[0.05] px-3 py-2 text-xs text-ink-2">
          <span className="font-medium text-warn">Excluded for missing data:</span> {result.missing.join("; ")}
        </p>
      ) : null}
      <p className="mt-3 text-[11px] text-ink-3">{result.disclaimer}</p>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line px-3 py-2">
      <div className="text-[11px] text-ink-3">{label}</div>
      <div className="num mt-0.5 text-[13px] capitalize text-ink">{value}</div>
    </div>
  );
}

/** Entry / exit analysis for intraday and swing setups. Levels are for analysis, never orders. */
export function PlanView({ plan, compact }: { plan: any; compact?: boolean }) {
  if (!plan) return null;
  if (!plan.available) return <p className="text-xs text-ink-3">{plan.blockers?.join(" ") || "Plan unavailable."}</p>;
  if (!plan.entry_zone) {
    return (
      <div className="text-xs">
        <div className="font-medium text-ink">No long setup{plan.bias ? ` · ${plan.bias}` : ""}</div>
        {plan.blockers?.length ? <div className="mt-2"><Bullets items={plan.blockers} tone="warn" /></div> : null}
      </div>
    );
  }
  const rows: [string, React.ReactNode, string?][] = [
    ["Entry zone", `${inr(plan.entry_zone[0], 2)} – ${inr(plan.entry_zone[1], 2)}`],
    ["Stop-loss", `${inr(plan.stop_loss, 2)}${plan.risk_pct ? ` (${pct(-plan.risk_pct, 1)})` : ""}`, "text-down"],
    ["Target 1", inr(plan.target_1, 2), "text-up"],
    ["Target 2", inr(plan.target_2, 2), "text-up"],
    ["Risk / reward", `${plan.risk_reward_t1?.toFixed(2)} : 1`],
  ];
  return (
    <div className="text-xs">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <span className="font-medium text-ink">{plan.setup}</span>
        {plan.illustrative_only ? <span className="rounded-md border border-accent/30 px-1.5 py-0.5 text-[10px] text-accent-ink">Illustrative only</span>
          : plan.actionable ? <span className="rounded-md border border-up/30 px-1.5 py-0.5 text-[10px] text-up">Fresh live data</span> : null}
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
        {rows.map(([k, v, cls]) => (
          <div key={k} className="contents">
            <dt className="flex items-center gap-1 text-ink-3">{k}{k === "Risk / reward" ? <LearnMore k="risk_reward" /> : null}</dt>
            <dd className={`num text-right ${cls || "text-ink"}`}>{v}</dd>
          </div>
        ))}
      </dl>
      {!compact ? (
        <>
          {plan.holding_period ? <p className="mt-3 text-ink-3">Holding period: {plan.holding_period}</p> : null}
          {plan.rr_formula ? <code className="mt-3 block rounded-md border border-line bg-bg-2 px-2.5 py-2 font-mono text-[11px] text-ink-2">{plan.rr_formula.formula}<br />{plan.rr_formula.substituted}</code> : null}
          {plan.thesis ? <p className="mt-3 leading-relaxed text-ink-2">{plan.thesis}</p> : null}
          {plan.invalidation?.length ? <div className="mt-3"><div className="eyebrow mb-2">Invalidation</div><Bullets items={plan.invalidation} tone="warn" /></div> : null}
          {plan.blockers?.length ? <p className="mt-3 text-warn">{plan.blockers[0]}</p> : null}
        </>
      ) : null}
    </div>
  );
}

export function ScenarioView({ s }: { s: any }) {
  if (!s) return null;
  if (!s.available) return <p className="text-xs text-ink-3">{s.reason}</p>;
  const tone: Record<string, string> = { bull: "text-up", base: "text-ink", bear: "text-down" };
  return (
    <div className="text-xs">
      <div className="mb-3 text-ink-3">{s.horizon} scenarios · what the assumptions imply</div>
      <div className="space-y-2.5">
        {(["bull", "base", "bear"] as const).map((k) => {
          const c = s.cases[k];
          const v = c.implied_value_change_pct ?? c.implied_value_cagr_pct;
          return (
            <div key={k} className="flex items-start gap-3">
              <span className="w-10 shrink-0 font-medium capitalize text-ink-2">{k}</span>
              <span className="flex-1 leading-relaxed text-ink-3">{c.assumption}</span>
              <span className={`num shrink-0 font-medium ${tone[k]}`}>{pct(v, 1)}{c.implied_value_cagr_pct !== undefined ? "/yr" : ""}</span>
            </div>
          );
        })}
      </div>
      {s.method ? <code className="mt-3 block font-mono text-[11px] text-ink-3">{s.method}</code> : null}
      <p className="mt-2 text-[11px] text-ink-3">{s.caveat}</p>
    </div>
  );
}
