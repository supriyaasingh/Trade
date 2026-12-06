"use client";
import { LearnMore } from "./LearnMore";
import { ScoreBar } from "./ui";

/** Full transparency for a score: components, weights, each metric and why it scored as it did. */
export function Breakdown({ result, invert = false }: { result: any; invert?: boolean }) {
  if (!result) return null;
  return (
    <div className="space-y-4">
      <div className="rounded-md border border-line bg-bg p-3 font-mono text-[11px] leading-relaxed text-ink-2">{result.calculation}</div>
      <div className="flex flex-wrap gap-3 text-xs text-ink-3">
        <span>Confidence: <span className="text-ink">{result.confidence}</span> ({Math.round(result.confidence_value * 100)}%)</span>
        <span>Uncertainty: <span className="num text-ink">±{result.uncertainty}</span></span>
        <span>Data coverage: <span className="num text-ink">{Math.round(result.coverage * 100)}%</span> of weight</span>
      </div>
      {result.components.map((c: any) => (
        <div key={c.key} className="rounded-lg border border-line p-3">
          <ScoreBar value={c.score} invert={invert} label={`${c.name} · weight ${c.weight}%`} />
          {c.note ? <p className="mt-1 text-xs text-ink-3">Guidance: {c.note}</p> : null}
          <table className="mt-2 w-full text-xs">
            <tbody>
              {c.metrics.map((m: any) => (
                <tr key={m.key} className="border-t border-line/50 align-top">
                  <td className="py-1.5 pr-2 text-ink-2">
                    <span className="flex items-center gap-1">{m.label}{m.learn_key ? <LearnMore k={m.learn_key} /> : null}</span>
                  </td>
                  <td className={`num py-1.5 pr-2 text-right whitespace-nowrap ${m.score === null ? "text-ink-3" : "text-ink"}`}>{m.display}</td>
                  <td className="num w-10 py-1.5 pr-2 text-right text-ink-3">{m.score === null ? "—" : Math.round(m.score)}</td>
                  <td className="py-1.5 text-ink-3">{m.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      {result.missing?.length ? (
        <div className="rounded-md border border-warn/30 bg-warn/5 p-3 text-xs text-ink-2">
          <span className="text-warn">⚠ Missing data, excluded rather than guessed:</span> {result.missing.join("; ")}
        </div>
      ) : null}
      <p className="text-[11px] text-ink-3">{result.disclaimer}</p>
    </div>
  );
}
