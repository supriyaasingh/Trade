"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity, Bell, Briefcase, ChevronsLeft, ChevronsRight, FileSearch, FlaskConical, Gem, LayoutDashboard, Menu, PieChart, Rocket,
  Search, Settings, Sparkles, TrendingUp, X, Zap,
} from "lucide-react";
import { API_URL, AUTH_EVENT, api, useApi } from "@/lib/api";
import { marketStatus } from "@/lib/market";
import { Button } from "./ui";

type NavItem = { href: string; label: string; icon: typeof Activity; match?: string[] };
const NAV: { group: string; items: NavItem[] }[] = [
  { group: "Markets", items: [
    { href: "/", label: "Overview", icon: LayoutDashboard },
    { href: "/market-watch", label: "Market Watch", icon: Activity },
  ] },
  { group: "Discover", items: [
    { href: "/discover", label: "AI Stock Discovery", icon: Sparkles },
    { href: "/intraday", label: "Intraday Scanner", icon: Zap },
    { href: "/swing", label: "Swing Trading", icon: TrendingUp },
    { href: "/undervalued", label: "Undervalued Gems", icon: Gem },
    { href: "/future-leaders", label: "Future Leaders", icon: Rocket },
  ] },
  { group: "Research", items: [
    { href: "/research", label: "Stock Research", icon: FileSearch, match: ["/stock/", "/compare"] },
    { href: "/funds", label: "Mutual Funds", icon: PieChart },
  ] },
  { group: "Manage", items: [
    { href: "/portfolio", label: "Portfolio", icon: Briefcase },
    { href: "/backtesting", label: "Backtesting", icon: FlaskConical },
    { href: "/alerts", label: "Alerts", icon: Bell },
  ] },
];
const SETTINGS: NavItem = { href: "/settings", label: "Settings", icon: Settings, match: ["/learn"] };
const BOTTOM: NavItem[] = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/market-watch", label: "Watch", icon: Activity },
  { href: "/discover", label: "Discover", icon: Sparkles },
  { href: "/research", label: "Research", icon: FileSearch, match: ["/stock/"] },
  { href: "/portfolio", label: "Portfolio", icon: Briefcase },
];

function isActive(path: string, item: NavItem) {
  if (item.href === "/") return path === "/";
  return path === item.href || path.startsWith(item.href + "/") || !!item.match?.some((m) => path.startsWith(m));
}

function Logo({ collapsed }: { collapsed?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5" aria-label="StockMind home">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-[#8b7cff] to-[#5d4fd6] text-[13px] font-bold text-white">S</span>
      {!collapsed ? <span className="text-[15px] font-semibold tracking-tight text-ink">StockMind<span className="text-ink-3"> AI</span></span> : null}
    </Link>
  );
}

function NavLinks({ collapsed, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const path = usePathname();
  return (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Main">
      {NAV.map((g) => (
        <div key={g.group}>
          {!collapsed ? <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-3/80">{g.group}</div> : <div className="mx-auto mb-2 h-px w-6 bg-line" />}
          <ul className="space-y-0.5">
            {g.items.map((it) => <NavRow key={it.href} item={it} active={isActive(path, it)} collapsed={collapsed} onNavigate={onNavigate} />)}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function NavRow({ item, active, collapsed, onNavigate }: { item: NavItem; active: boolean; collapsed?: boolean; onNavigate?: () => void }) {
  const Icon = item.icon;
  return (
    <li>
      <Link href={item.href} onClick={onNavigate} title={collapsed ? item.label : undefined} aria-current={active ? "page" : undefined}
        className={`group relative flex h-9 items-center gap-3 rounded-lg px-2.5 text-[13px] transition-colors ${collapsed ? "justify-center" : ""} ${active ? "bg-raised text-ink" : "text-ink-2 hover:bg-raised/60 hover:text-ink"}`}>
        {active ? <span className="absolute left-0 top-2 h-5 w-[2px] rounded-full bg-accent" aria-hidden /> : null}
        <Icon size={16} strokeWidth={1.8} className={active ? "text-accent-ink" : "text-ink-3 group-hover:text-ink-2"} />
        {!collapsed ? <span className="truncate">{item.label}</span> : null}
      </Link>
    </li>
  );
}

function SourceStatus({ collapsed }: { collapsed?: boolean }) {
  const { data } = useApi<any>("/api/meta");
  const p = data?.provider;
  if (!p) return null;
  const st = p.status as string;
  const label = st === "live" ? "Live data" : st === "sample" ? "Sample data" : st === "end_of_day" ? "End-of-day data" : "Data offline";
  const dot = st === "live" ? "bg-up" : st === "sample" ? "bg-accent" : st === "end_of_day" ? "bg-info" : "bg-ink-3";
  return (
    <Link href="/settings" title={`${p.name}: ${label}`} className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs text-ink-2 hover:bg-raised/60 ${collapsed ? "justify-center" : ""}`}>
      <span className={`h-2 w-2 shrink-0 rounded-full ${dot}`} />
      {!collapsed ? <span className="min-w-0"><span className="block truncate text-ink">{label}</span><span className="block truncate text-[11px] text-ink-3">{p.name}</span></span> : null}
    </Link>
  );
}

function Sidebar({ collapsed, toggle }: { collapsed: boolean; toggle: () => void }) {
  const path = usePathname();
  return (
    <aside className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-bg-2 transition-[width] duration-200 lg:flex ${collapsed ? "w-16" : "w-[232px]"}`}>
      <div className={`flex h-14 items-center border-b border-line ${collapsed ? "justify-center" : "px-5"}`}><Logo collapsed={collapsed} /></div>
      <NavLinks collapsed={collapsed} />
      <div className="space-y-0.5 border-t border-line px-3 py-3">
        <SourceStatus collapsed={collapsed} />
        <ul><NavRow item={SETTINGS} active={isActive(path, SETTINGS)} collapsed={collapsed} /></ul>
        <button onClick={toggle} className={`flex h-9 w-full items-center gap-3 rounded-lg px-2.5 text-[13px] text-ink-3 hover:bg-raised/60 hover:text-ink ${collapsed ? "justify-center" : ""}`}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} title={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
          {collapsed ? <ChevronsRight size={16} /> : <><ChevronsLeft size={16} /><span>Collapse</span></>}
        </button>
      </div>
    </aside>
  );
}

function MobileDrawer({ open, close }: { open: boolean; close: () => void }) {
  const path = usePathname();
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-[2px]" onClick={close} />
      <aside className="fade-in absolute inset-y-0 left-0 flex w-[280px] flex-col border-r border-line bg-bg-2">
        <div className="flex h-14 items-center justify-between border-b border-line px-5">
          <Logo />
          <button onClick={close} className="rounded-md p-1.5 text-ink-3 hover:bg-raised hover:text-ink" aria-label="Close navigation"><X size={18} /></button>
        </div>
        <NavLinks onNavigate={close} />
        <div className="border-t border-line px-3 py-3">
          <SourceStatus />
          <ul><NavRow item={SETTINGS} active={isActive(path, SETTINGS)} onNavigate={close} /></ul>
        </div>
      </aside>
    </div>
  );
}

function BottomNav() {
  const path = usePathname();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-bg-2/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden" aria-label="Primary">
      <ul className="grid grid-cols-5">
        {BOTTOM.map((it) => {
          const a = isActive(path, it);
          const Icon = it.icon;
          return (
            <li key={it.href}>
              <Link href={it.href} aria-current={a ? "page" : undefined} className={`flex h-14 flex-col items-center justify-center gap-1 text-[10px] font-medium ${a ? "text-ink" : "text-ink-3"}`}>
                <Icon size={18} strokeWidth={1.8} className={a ? "text-accent-ink" : ""} />{it.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function MarketPill() {
  const [s, setS] = useState<ReturnType<typeof marketStatus> | null>(null);
  useEffect(() => { setS(marketStatus()); const t = setInterval(() => setS(marketStatus()), 30000); return () => clearInterval(t); }, []);
  if (!s) return null;
  const dot = s.phase === "open" ? "bg-up animate-pulse" : s.phase === "pre_open" ? "bg-warn" : "bg-ink-3";
  return (
    <span title={s.detail} className="hidden items-center gap-2 rounded-full border border-line px-2.5 py-1 text-xs text-ink-2 sm:inline-flex">
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />{s.label}
    </span>
  );
}

/* ------------------------------------------------------------------ global search */
type Hit = { kind: "Stock" | "Fund" | "Page"; label: string; sub: string; href: string };
const PAGES: Hit[] = [...NAV.flatMap((g) => g.items), SETTINGS, { href: "/compare", label: "Compare stocks", icon: Activity }, { href: "/learn", label: "Glossary", icon: Activity }]
  .map((i) => ({ kind: "Page" as const, label: i.label, sub: "Go to page", href: i.href }));

function CommandSearch({ open, close }: { open: boolean; close: () => void }) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const [items, setItems] = useState<Hit[]>([]);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setQ(""); setSel(0);
    setTimeout(() => input.current?.focus(), 10);
    if (items.length) return;
    Promise.allSettled([api<any>("/api/universe?limit=500"), api<any>("/api/funds?limit=200&sort=name")]).then(([u, f]) => {
      const out: Hit[] = [];
      if (u.status === "fulfilled") out.push(...u.value.rows.map((r: any) => ({ kind: "Stock", label: r.symbol, sub: `${r.name} · ${r.sector}`, href: `/stock/${r.symbol}` })));
      if (f.status === "fulfilled") out.push(...f.value.rows.map((r: any) => ({ kind: "Fund", label: r.name, sub: `${r.category} · ${r.amc}`, href: `/funds/${r.code}` })));
      setItems(out);
    });
  }, [open, items.length]);

  const results = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return [...items.filter((i) => i.kind === "Stock").slice(0, 6), ...PAGES.slice(0, 6)];
    const score = (h: Hit) => {
      const l = h.label.toLowerCase(), sub = h.sub.toLowerCase();
      if (l === s) return 0;
      if (l.startsWith(s)) return 1;
      if (l.includes(s)) return 2;
      if (sub.includes(s)) return 3;
      return 9;
    };
    return [...items, ...PAGES].map((h) => [score(h), h] as const).filter(([x]) => x < 9).sort((a, b) => a[0] - b[0]).slice(0, 12).map(([, h]) => h);
  }, [q, items]);

  const go = useCallback((h?: Hit) => { if (!h) return; close(); router.push(h.href); }, [close, router]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center bg-black/60 px-4 pt-[12vh] backdrop-blur-[2px]" onClick={close} role="dialog" aria-modal="true" aria-label="Search">
      <div className="fade-in w-full max-w-xl overflow-hidden rounded-2xl border border-line-2 bg-card shadow-2xl shadow-black/50" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search size={16} className="text-ink-3" />
          <input ref={input} value={q} onChange={(e) => { setQ(e.target.value); setSel(0); }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(results.length - 1, s + 1)); }
              if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
              if (e.key === "Enter") go(results[sel]);
              if (e.key === "Escape") close();
            }}
            placeholder="Search stocks, funds and pages" aria-label="Search" className="h-12 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-3" />
          <kbd className="rounded border border-line px-1.5 py-0.5 text-[10px] text-ink-3">Esc</kbd>
        </div>
        <ul className="max-h-[50vh] overflow-y-auto p-2" role="listbox">
          {results.length === 0 ? <li className="px-3 py-6 text-center text-xs text-ink-3">{items.length ? "No matches" : "Loading…"}</li> : results.map((h, i) => (
            <li key={h.kind + h.href} role="option" aria-selected={i === sel}>
              <button onMouseEnter={() => setSel(i)} onClick={() => go(h)} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left ${i === sel ? "bg-raised" : ""}`}>
                <span className="w-11 shrink-0 text-[10px] font-medium uppercase tracking-wide text-ink-3">{h.kind}</span>
                <span className="min-w-0 flex-1"><span className="block truncate text-[13px] font-medium text-ink">{h.label}</span><span className="block truncate text-xs text-ink-3">{h.sub}</span></span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ sign-in gate */
function SignIn({ status }: { status: any }) {
  const k = status?.kite;
  return (
    <div className="flex min-h-[70vh] items-center justify-center px-4">
      <div className="panel w-full max-w-md p-8 text-center">
        <div className="mx-auto mb-5 w-fit"><Logo /></div>
        <h1 className="text-lg font-semibold">Sign in with Zerodha</h1>
        <p className="mt-2 text-sm text-ink-2">This deployment uses your Kite Connect account for live market data. Exchange data is licensed for your personal use, so every page requires your Zerodha session.</p>
        {k?.configured === false ? (
          <p className="mt-5 rounded-lg border border-warn/25 bg-warn/[0.06] px-3 py-2 text-xs text-warn">{k.config_error}</p>
        ) : (
          <div className="mt-6"><Button variant="primary" href={`${API_URL}/api/auth/kite/login`} external className="w-full">Continue to Kite login</Button></div>
        )}
        <p className="mt-5 text-[11px] leading-relaxed text-ink-3">You sign in on kite.zerodha.com. StockMind receives a session token that is encrypted on the server and never sent to this browser. StockMind never places orders.</p>
      </div>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [search, setSearch] = useState(false);
  const [auth, setAuth] = useState<any>(null);
  const [needAuth, setNeedAuth] = useState(false);
  const path = usePathname();

  useEffect(() => { setCollapsed(localStorage.getItem("sm.sidebar") === "collapsed"); }, []);
  useEffect(() => { setDrawer(false); }, [path]);
  useEffect(() => {
    api<any>("/api/auth/status").then((s) => { setAuth(s); setNeedAuth(s.auth_required && !s.signed_in); }).catch(() => {});
    const onAuth = () => setNeedAuth(true);
    window.addEventListener(AUTH_EVENT, onAuth);
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest("input, textarea, select");
      if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !typing)) { e.preventDefault(); setSearch(true); }
    };
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener(AUTH_EVENT, onAuth); window.removeEventListener("keydown", onKey); };
  }, []);

  const toggle = () => setCollapsed((c) => { localStorage.setItem("sm.sidebar", c ? "expanded" : "collapsed"); return !c; });
  const gate = needAuth && !path.startsWith("/settings");

  return (
    <div className="min-h-screen">
      <Sidebar collapsed={collapsed} toggle={toggle} />
      <MobileDrawer open={drawer} close={() => setDrawer(false)} />
      <CommandSearch open={search} close={() => setSearch(false)} />
      <div className={`transition-[padding] duration-200 ${collapsed ? "lg:pl-16" : "lg:pl-[232px]"}`}>
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur-md sm:px-6">
          <button onClick={() => setDrawer(true)} className="rounded-md p-1.5 text-ink-2 hover:bg-raised lg:hidden" aria-label="Open navigation"><Menu size={18} /></button>
          <div className="lg:hidden"><Logo collapsed /></div>
          <button onClick={() => setSearch(true)} className="flex h-9 w-full max-w-md items-center gap-2.5 rounded-lg border border-line bg-bg-2 px-3 text-left text-[13px] text-ink-3 transition-colors hover:border-line-2" aria-label="Search stocks, funds and pages">
            <Search size={15} /><span className="flex-1 truncate">Search stocks, funds, pages</span>
            <kbd className="hidden rounded border border-line px-1.5 py-0.5 text-[10px] sm:inline">⌘K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-2">
            <MarketPill />
            {auth?.kite ? (
              <Link href="/settings" className={`hidden items-center gap-2 rounded-full border px-2.5 py-1 text-xs md:inline-flex ${auth.kite.connected ? "border-up/30 text-up" : "border-line text-ink-2"}`}>
                <span className={`h-1.5 w-1.5 rounded-full ${auth.kite.connected ? "bg-up" : "bg-ink-3"}`} />{auth.kite.connected ? "Kite connected" : "Kite offline"}
              </Link>
            ) : null}
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1600px] px-4 pb-24 pt-6 sm:px-6 lg:px-8 lg:pb-12">
          {gate ? <SignIn status={auth} /> : children}
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
