"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { qs, useApi } from "@/lib/api";
import { cr, inr } from "@/lib/format";
import { LearnMore } from "./LearnMore";
import { ScoreExplain } from "./research";
import {
  Bullets, Button, Chip, DataBadge, DataNotice, Delta, Disclosure, EmptyState, ErrorState, LoadingPanel, Score, WatchButton,
} from "./ui";

/** Master-detail view of a scanner: ranked list on the left, the selected stock's evidence on the right. */
export function ScannerView({ name, intro, extra }: { name: string; intro?: React.ReactNode; extra?: (r: any) => React.ReactNode }) {
  const [cap, setCap] = useState<string[]>([]);
  const [sector, setSector] = useState<string[]>([]);
  const { data, error, loading, reload } = useApi<any>(`/api/scanners/${name}${qs({ cap, sector, limit: 60 })}`);
  const [sel, setSel] = useState<string | null>(null);
  const rows: any[] = data?.results || [];
  useEffect(() => { if (rows.length && !rows.find((r) => r.symbol === sel)) setSel(rows[0].symbol); }, [rows, sel]);
  const current = rows.find((r) => r.symbol === sel);
  const meta = rows[0] ? { source: "", status: rows[0].data_status, as_of: rows[0].as_of } : null;

  if (error) return <ErrorState error={error} retry={reload} />;
  if (!data) return <LoadingPanel rows={8} />;
  return (
    <div className="space-y-4">
      {intro ? <div className="text-[13px] leading-relaxed text-ink-2">{intro}</div> : null}
      <div className="flex flex-wrap items-center gap-1.5">
        {["large", "mid", "small", "micro"].map((c) => <Chip key={c} active={cap.includes(c)} onClick={() => setCap(cap.includes(c) ? cap.filter((x) => x !== c) : [...cap, c])}>{c} cap</Chip>)}
        {sector.length ? <Chip active onClick={() => setSector([])}>Clear sector</Chip> : null}
      </div>
      <DataNotice meta={meta as any} />
      {rows.length === 0 ? <div className="panel"><EmptyState title="Nothing qualifies right now" body="Try removing a filter. Scanners only list stocks whose evidence clears a minimum bar." /></div> : (
        <div className={`grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(380px,460px)] ${loading ? "opacity-60" : ""}`}>
          <section className="panel overflow-hidden">
            <div className="flex items-center justify-between border-b border-line px-5 py-3 text-xs text-ink-3">
              <span><span className="num text-ink">{rows.length}</span> results · {data.description}</span>
            </div>
            <ul className="max-h-[760px] divide-y divide-line overflow-y-auto">
              {rows.map((r, i) => (
                <li key={r.symbol}>
                  <button onClick={() => setSel(r.symbol)} aria-current={sel === r.symbol}
                    className={`flex w-full items-center gap-4 px-5 py-3 text-left transition-colors ${sel === r.symbol ? "bg-raised/70" : "hover:bg-raised/35"}`}>
                    <span className="num w-5 shrink-0 text-xs text-ink-3">{i + 1}</span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2"><span className="text-[13px] font-semibold text-ink">{r.symbol}</span><span className="hidden truncate text-xs text-ink-3 sm:inline">{r.name}</span></span>
                      <span className="mt-0.5 block truncate text-xs text-ink-3">{(r.reasons || [])[0] || r.sector}</span>
                    </span>
                    <span className="hidden text-right sm:block">
                      <span className="num block text-[13px] text-ink">{inr(r.price, 2)}</span>
                      <Delta value={r.change_pct} className="text-xs" />
                    </span>
                    <Score value={r.score} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
          {current ? <Detail r={current} extra={extra} onSector={(s) => setSector([s])} /> : null}
        </div>
      )}
    </div>
  );
}

function Detail({ r, extra, onSector }: { r: any; extra?: (r: any) => React.ReactNode; onSector: (s: string) => void }) {
  return (
    <aside className="panel fade-in h-fit lg:sticky lg:top-20" key={r.symbol}>
      <div className="border-b border-line px-5 py-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2"><span className="text-base font-semibold text-ink">{r.symbol}</span><WatchButton symbol={r.symbol} /></div>
            <div className="truncate text-xs text-ink-3">{r.name}</div>
            <button onClick={() => onSector(r.sector)} className="mt-1 text-[11px] text-ink-3 hover:text-ink">{r.sector} · <span className="capitalize">{r.cap_tier}</span> cap · {cr(r.market_cap_cr)}</button>
          </div>
          <div className="text-right">
            <div className="num text-lg font-semibold text-ink">₹{inr(r.price, 2)}</div>
            <Delta value={r.change_pct} className="text-xs" />
          </div>
        </div>
        <div className="mt-3 flex items-center justify-between">
          <DataBadge status={r.data_status} asOf={r.as_of} />
          <span className="flex items-center gap-2 text-xs text-ink-3">Scanner score <Score value={r.score} /></span>
        </div>
      </div>
      <div className="space-y-5 px-5 py-4">
        {extra ? extra(r) : null}
        <div>
          <div className="eyebrow mb-2.5">Evidence</div>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
            {r.signals.map((s: any) => (
              <div key={s.label} className="min-w-0">
                <dt className="flex items-center gap-1 text-[11px] text-ink-3"><span className="truncate">{s.label}</span>{s.learn_key ? <LearnMore k={s.learn_key} /> : null}</dt>
                <dd className={`num mt-0.5 text-[13px] ${s.value === null ? "text-ink-3" : "text-ink"}`}>{s.display}</dd>
              </div>
            ))}
          </dl>
        </div>
        {r.reasons?.length ? <div><div className="eyebrow mb-2.5">Why it appears</div><Bullets items={r.reasons} tone="up" /></div> : null}
        {r.cautions?.length ? <div><div className="eyebrow mb-2.5">Cautions</div><Bullets items={r.cautions} tone="warn" /></div> : null}
        {r.breakdown ? (
          <div className="border-t border-line pt-1">
            <Disclosure title="How this score was calculated"><ScoreExplain result={r.breakdown} /></Disclosure>
          </div>
        ) : null}
        <Button href={`/stock/${r.symbol}`} variant="secondary" className="w-full" icon={<ArrowUpRight size={14} />}>Open full research</Button>
      </div>
    </aside>
  );
}

export function SetupsNote({ status }: { status?: string }) {
  if (!status) return null;
  const live = status === "live" || status === "delayed";
  return (
    <div className={`rounded-lg border px-3 py-2 text-xs ${live ? "border-line bg-bg-2 text-ink-2" : "border-accent/25 bg-accent/[0.06] text-accent-ink"}`}>
      {live ? "Entry zones are produced only when the quote is fresh. Stale quotes are flagged and their levels marked not actionable."
        : "The current data is not a live feed, so every entry zone below is illustrative only and must not be traded. Connect a live source in Settings."}
      {" "}<Link href="/settings" className="underline">Data sources</Link>
    </div>
  );
}
