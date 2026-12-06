"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowUpRight, GitCompareArrows, Search } from "lucide-react";
import { useApi } from "@/lib/api";
import { useWatchlist } from "@/lib/watchlist";
import { cr, inr } from "@/lib/format";
import { DataTable } from "@/components/DataTable";
import { Button, Chip, DataBadge, Delta, EmptyState, ErrorState, LoadingPanel, PageHeader, Panel, Score, SymbolCell, WatchButton, inputCls } from "@/components/ui";

export default function Research() {
  const { data, error, reload } = useApi<any>("/api/universe?limit=500");
  const wl = useWatchlist();
  const [q, setQ] = useState("");
  const [sector, setSector] = useState<string | null>(null);
  const rows: any[] = data?.rows || [];
  const filtered = useMemo(() => {
    const t = q.trim().toLowerCase();
    return rows.filter((r) => (!sector || r.sector === sector) && (!t || r.symbol.toLowerCase().includes(t) || r.name.toLowerCase().includes(t)));
  }, [rows, q, sector]);
  const watched = rows.filter((r) => wl.has(r.symbol));

  if (error) return <ErrorState error={error} retry={reload} />;
  return (
    <div className="space-y-6">
      <PageHeader title="Stock Research"
        description="Open any company for its full research page: chart, technicals, fundamentals, valuation, ownership, business quality, risk and an explanation of every score."
        actions={<Button href="/compare" icon={<GitCompareArrows size={14} />}>Compare stocks</Button>} />

      <div className="relative">
        <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-3" />
        <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by company name or symbol"
          className={`${inputCls} !h-11 pl-10 !text-[14px]`} aria-label="Search stocks" />
      </div>

      {watched.length && !q ? (
        <section>
          <div className="eyebrow mb-3">Your watchlist</div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
            {watched.slice(0, 8).map((r) => (
              <Link key={r.symbol} href={`/stock/${r.symbol}`} className="panel group flex items-center justify-between gap-3 p-4 transition-colors hover:border-line-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 text-[13px] font-semibold text-ink">{r.symbol}<ArrowUpRight size={13} className="text-ink-3 opacity-0 transition-opacity group-hover:opacity-100" /></div>
                  <div className="truncate text-xs text-ink-3">{r.name}</div>
                </div>
                <div className="text-right"><div className="num text-[13px]">₹{inr(r.price, 2)}</div><Delta value={r.change_pct} className="text-xs" /></div>
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      <div className="flex flex-wrap gap-1.5">
        <Chip active={!sector} onClick={() => setSector(null)}>All sectors</Chip>
        {(data?.sectors || []).map((s: string) => <Chip key={s} active={sector === s} onClick={() => setSector(sector === s ? null : s)}>{s}</Chip>)}
      </div>

      <Panel bodyClass="p-0" title="Universe" subtitle={data ? `${filtered.length} of ${data.count} companies · ranked by long-term research score` : undefined}
        actions={rows[0] ? <DataBadge status={rows[0].data_status} compact /> : null}>
        {!data ? <div className="p-5"><LoadingPanel rows={8} /></div> : (
          <DataTable rows={filtered} rowKey={(r) => r.symbol} href={(r) => `/stock/${r.symbol}`} initialSort={{ key: "score", dir: "desc" }} maxHeight={720} caption="Stock universe"
            empty={<EmptyState title="No companies match" body="Try a different name or symbol." />}
            columns={[
              { key: "s", header: "Company", sort: (r) => r.symbol, cell: (r) => <div className="flex items-center gap-2"><WatchButton symbol={r.symbol} /><SymbolCell symbol={r.symbol} name={r.name} href={`/stock/${r.symbol}`} /></div> },
              { key: "sec", header: "Sector", sort: (r) => r.sector, cell: (r) => <span className="text-xs text-ink-2">{r.sector}</span>, hide: "md" },
              { key: "p", header: "Price", align: "right", sort: (r) => r.price, cell: (r) => <span className="num">{inr(r.price, 2)}</span> },
              { key: "c", header: "Chg", align: "right", sort: (r) => r.change_pct, cell: (r) => <Delta value={r.change_pct} /> },
              { key: "m", header: "M-cap", align: "right", sort: (r) => r.market_cap_cr, cell: (r) => <span className="num text-ink-2">{cr(r.market_cap_cr)}</span>, hide: "sm" },
              { key: "pe", header: "P/E", align: "right", sort: (r) => r.pe, cell: (r) => <span className="num text-ink-2">{r.pe == null ? "—" : `${r.pe.toFixed(1)}×`}</span>, hide: "lg", learn: "pe" },
              { key: "roe", header: "ROE", align: "right", sort: (r) => r.roe, cell: (r) => <span className="num text-ink-2">{r.roe == null ? "—" : `${r.roe.toFixed(1)}%`}</span>, hide: "lg", learn: "roe" },
              { key: "score", header: "Score", sort: (r) => r.score, cell: (r) => <Score value={r.score} />, learn: "ranking_score" },
            ]} />
        )}
      </Panel>
    </div>
  );
}
