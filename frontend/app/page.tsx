"use client";
import Link from "next/link";
import { useApi } from "@/lib/api";
import { compact, crore, inr, num } from "@/lib/format";
import { DivergingBars, Sparkline } from "@/components/charts";
import { LearnMore } from "@/components/LearnMore";
import { Change, DataBadge, ErrorBox, Loading, PageHeader, ScoreBar, ScoreChip, Section, SymbolLink } from "@/components/ui";

export default function Dashboard() {
  const { data, error, loading, reload } = useApi<any>("/api/market/overview");
  if (error) return <ErrorBox error={error} retry={reload} />;
  if (loading && !data) return <Loading label="Loading market overview" />;
  if (!data) return null;
  const b = data.breadth;
  const main = ["NIFTY 50", "BANK NIFTY", "SENSEX", "NIFTY NEXT 50"];
  const idx = [...data.indices].sort((a: any, z: any) => (main.indexOf(a.name) + 1 || 99) - (main.indexOf(z.name) + 1 || 99));

  return (
    <div className="space-y-5">
      <PageHeader title="Market overview" subtitle="What the market is doing right now, and which stocks deserve a closer look and why."
        right={<DataBadge meta={data.indices_meta} />} />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {idx.map((i: any) => (
          <div key={i.name} className="card p-4 fade-in">
            <div className="flex items-center justify-between">
              <span className="text-xs text-ink-2">{i.name}</span>
              <DataBadge meta={data.indices_meta} iconOnly />
            </div>
            <div className="num mt-2 text-lg font-semibold">{num(i.value, 2)}</div>
            <div className="mt-0.5 flex items-end justify-between">
              <Change value={i.change_pct} className="text-xs" />
              <Sparkline values={i.history.slice(-60)} width={84} height={28} label={i.name} />
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Section title="Market sentiment" subtitle={data.sentiment.method}>
          <div className="flex items-baseline gap-3">
            <span className="num text-4xl font-semibold">{data.sentiment.score?.toFixed(0) ?? "—"}</span>
            <span className="text-sm text-ink-2">/ 100 · <span className="text-ink">{data.sentiment.label}</span></span>
          </div>
          <div className="mt-4 space-y-3">
            {data.sentiment.components.map((c: any) => (
              <div key={c.name}>
                <ScoreBar value={c.score} label={`${c.name} (${Math.round(c.weight * 100)}%)`} />
                <div className="mt-0.5 text-[11px] text-ink-3">{c.detail}</div>
              </div>
            ))}
          </div>
        </Section>

        <Section title={<span className="flex items-center gap-1">Breadth <LearnMore k="breadth" /></span>} right={<DataBadge meta={data.breadth_meta} compact />}>
          {b ? (
            <>
              <div className="flex justify-between text-sm">
                <span className="text-up-ink">▲ {b.advancers} advancing</span>
                <span className="text-down-ink">{b.decliners} declining ▼</span>
              </div>
              <div className="mt-2 flex h-2.5 gap-[2px] overflow-hidden rounded" title={`${b.advancers} advancing / ${b.decliners} declining / ${b.unchanged} unchanged`}>
                <div className="bg-up" style={{ flex: b.advancers }} />
                {b.unchanged ? <div className="bg-ink-3" style={{ flex: b.unchanged }} /> : null}
                <div className="bg-down" style={{ flex: b.decliners }} />
              </div>
              <dl className="mt-5 grid grid-cols-2 gap-4 text-sm">
                <Stat label="Above 50-day EMA" value={`${b.pct_above_ema50.toFixed(0)}%`} />
                <Stat label="Above 200-day EMA" value={`${b.pct_above_ema200.toFixed(0)}%`} />
                <Stat label="52-week highs / lows" value={`${b.new_highs_52w} / ${b.new_lows_52w}`} />
                <Stat label="Total traded value" value={`₹${compact(b.total_traded_value)}`} />
                <Stat label="Total volume (shares)" value={compact(b.total_volume)} />
              </dl>
            </>
          ) : <p className="text-sm text-ink-3">Breadth unavailable.</p>}
        </Section>

        <Section title="Sector performance today" subtitle="Average change of stocks in the covered universe">
          <DivergingBars rows={data.sectors.map((s: any) => ({ label: s.sector, value: s.avg_change_pct, sub: `${s.count} stocks · 21d ${s.avg_return_21d?.toFixed(1)}%` }))} />
        </Section>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <IdeaList title="Unusual buying activity" learn="obi" href="/discover?scanner=unusual-buying" rows={data.unusual_buying}
          note="Pending-order and volume signals. Imbalance is intent, not proof." />
        <IdeaList title="Approaching breakout" learn="breakout" href="/discover?scanner=breakouts" rows={data.breakouts}
          note="At or near the prior 40-session high." />
        <IdeaList title="Potentially undervalued" learn="pe" href="/discover?scanner=low-price-potential" rows={data.undervalued}
          note="Valuation score blended with fundamentals ≥ 55 and moderate risk." />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Upcoming events" right={<DataBadge meta={data.events_meta} compact />}>
          <ul className="divide-y divide-line/60 text-sm">
            {data.events.map((e: any, i: number) => (
              <li key={i} className="flex items-center justify-between gap-3 py-2">
                <span className="num w-24 shrink-0 text-xs text-ink-3">{new Date(e.date).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}</span>
                <span className="flex-1 truncate text-ink-2">{e.title}</span>
                {e.symbol ? <Link href={`/stock/${e.symbol}`} className="text-xs font-medium text-accent hover:underline">{e.symbol}</Link> : null}
              </li>
            ))}
          </ul>
        </Section>
        <Section title="Disclosures and announcements" right={<DataBadge meta={data.announcements_meta} compact />}>
          <ul className="divide-y divide-line/60 text-sm">
            {data.announcements.map((a: any, i: number) => (
              <li key={i} className="flex items-center gap-3 py-2">
                <span className="w-24 shrink-0 rounded border border-line px-1.5 py-0.5 text-center text-[10px] uppercase tracking-wide text-ink-3">{a.category}</span>
                <span className="flex-1 truncate text-ink-2" title={a.detail || a.title}>{a.title}</span>
                <Link href={`/stock/${a.symbol}`} className="text-xs font-medium text-accent hover:underline">{a.symbol}</Link>
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-ink-3">{label}</dt>
      <dd className="num mt-0.5 text-ink">{value}</dd>
    </div>
  );
}

function IdeaList({ title, rows, note, href, learn }: { title: string; rows: any[]; note: string; href: string; learn: string }) {
  return (
    <Section title={<span className="flex items-center gap-1">{title} <LearnMore k={learn} /></span>} subtitle={note}
      right={<Link href={href} className="text-xs text-accent hover:underline">Open scanner →</Link>}>
      {rows.length === 0 ? <p className="text-sm text-ink-3">Nothing qualifies right now.</p> : (
        <ul className="space-y-3">
          {rows.map((r) => (
            <li key={r.symbol} className="flex items-start gap-3">
              <ScoreChip value={r.score} />
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <SymbolLink symbol={r.symbol} />
                  <span className="text-xs"><span className="num text-ink-2">₹{inr(r.price, 2)}</span> <Change value={r.change_pct} /></span>
                </div>
                <p className="mt-0.5 line-clamp-2 text-xs text-ink-3">{(r.reasons || [])[0]}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}
