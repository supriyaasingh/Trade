"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ReactNode, useState } from "react";
import { useApi } from "@/lib/api";

const NAV = [
  { href: "/", label: "Dashboard", icon: "◫" },
  { href: "/discover", label: "Discover", icon: "◎" },
  { href: "/engines", label: "Horizon engines", icon: "◧" },
  { href: "/compare", label: "Compare", icon: "⇆" },
  { href: "/portfolio", label: "Paper portfolio", icon: "◔" },
  { href: "/alerts", label: "Alerts", icon: "◉" },
  { href: "/models", label: "Model lab", icon: "∿" },
  { href: "/learn", label: "Learn", icon: "?" },
];

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const { data: meta, error } = useApi<any>("/api/meta");
  const status = meta?.provider?.status;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[220px_1fr]">
      <aside className={`${open ? "block" : "hidden"} border-b border-line bg-surface lg:sticky lg:top-0 lg:block lg:h-screen lg:border-b-0 lg:border-r`}>
        <div className="px-5 py-5">
          <Link href="/" className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-accent/20 text-accent">◆</span>
            <span className="font-semibold tracking-tight">StockMind <span className="text-accent">AI</span></span>
          </Link>
          <p className="mt-1 text-[11px] text-ink-3">Explainable Indian stock research</p>
        </div>
        <nav className="space-y-0.5 px-3" aria-label="Main">
          {NAV.map((n) => {
            const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
            return (
              <Link key={n.href} href={n.href} onClick={() => setOpen(false)}
                className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${active ? "bg-accent/15 text-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink"}`}>
                <span className="w-4 text-center text-ink-3" aria-hidden>{n.icon}</span>
                {n.label}
              </Link>
            );
          })}
        </nav>
        <div className="mx-5 mt-6 rounded-lg border border-line p-3 text-[11px] leading-relaxed text-ink-3">
          Research and education only, not investment advice. Scores are rankings, not probabilities.
        </div>
      </aside>
      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-bg/90 px-4 py-2.5 backdrop-blur lg:px-8">
          <button className="rounded border border-line px-2 py-1 text-sm lg:hidden" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>
          <SymbolSearch />
          <div className="ml-auto text-xs text-ink-3">
            {error ? <span className="text-down-ink">API offline</span> : meta ? <>Provider: <span className="text-ink-2">{meta.provider.name}</span></> : "…"}
          </div>
        </header>
        {status === "sample" ? (
          <div role="note" className="border-b border-serious/30 bg-serious/10 px-4 py-2 text-xs text-serious lg:px-8">
            <strong>◇ Sample data mode.</strong> Every company, price and figure shown is SYNTHETIC and belongs to a fictional company. It is not market data.
            Connect a licensed data provider (see docs/DATA.md) before using StockMind for real research.
          </div>
        ) : null}
        <main className="mx-auto max-w-[1400px] px-4 py-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}

function SymbolSearch() {
  const { data } = useApi<any>("/api/universe?limit=500");
  const [q, setQ] = useState("");
  const rows: any[] = data?.rows || [];
  const hits = q.length ? rows.filter((r) => r.symbol.toLowerCase().includes(q.toLowerCase()) || r.name.toLowerCase().includes(q.toLowerCase())).slice(0, 8) : [];
  return (
    <div className="relative w-full max-w-sm">
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search symbol or company…" aria-label="Search stocks"
        className="w-full rounded-md border border-line bg-surface px-3 py-1.5 text-sm placeholder:text-ink-3 focus:border-accent focus:outline-none" />
      {hits.length ? (
        <div className="absolute z-40 mt-1 w-full overflow-hidden rounded-md border border-line bg-surface shadow-xl">
          {hits.map((h) => (
            <Link key={h.symbol} href={`/stock/${h.symbol}`} onClick={() => setQ("")} className="flex items-center justify-between px-3 py-2 text-sm hover:bg-surface-2">
              <span><span className="font-medium">{h.symbol}</span> <span className="text-ink-3">{h.name}</span></span>
              <span className="text-xs text-ink-3">{h.sector}</span>
            </Link>
          ))}
        </div>
      ) : null}
    </div>
  );
}
