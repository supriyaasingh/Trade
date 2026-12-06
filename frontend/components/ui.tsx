"use client";
import Link from "next/link";
import { ReactNode, useState } from "react";
import { ChevronRight, CircleAlert, Inbox, RotateCw, Star } from "lucide-react";
import { pct, timeLabel, tone } from "@/lib/format";
import { useWatchlist } from "@/lib/watchlist";
import { LearnMore } from "./LearnMore";

/* ------------------------------------------------------------------ data status */
export type Meta = {
  source: string;
  status: "live" | "delayed" | "end_of_day" | "sample" | "unavailable";
  as_of?: string | null;
  delay_seconds?: number | null;
  note?: string | null;
  missing?: string[];
};
export type Staleness = { level: string; age_s: number | null; message: string };

const STATUS: Record<string, { label: string; dot: string; text: string; ring: string }> = {
  live: { label: "Live", dot: "bg-up", text: "text-up", ring: "border-up/30" },
  delayed: { label: "Delayed", dot: "bg-warn", text: "text-warn", ring: "border-warn/30" },
  stale: { label: "Stale", dot: "bg-warn", text: "text-warn", ring: "border-warn/30" },
  end_of_day: { label: "End of day", dot: "bg-info", text: "text-info", ring: "border-info/30" },
  sample: { label: "Sample data", dot: "bg-accent", text: "text-accent-ink", ring: "border-accent/30" },
  unavailable: { label: "Unavailable", dot: "bg-ink-3", text: "text-ink-3", ring: "border-line-2" },
};

/** Every value shows where it came from and how fresh it is. Hover for source, time and notes. */
export function DataBadge({ meta, status, asOf, staleness, compact, iconOnly, className = "" }: {
  meta?: Meta | null; status?: string; asOf?: string | null; staleness?: Staleness | null; compact?: boolean; iconOnly?: boolean; className?: string;
}) {
  let st = meta?.status || status || "unavailable";
  if (st === "live" && staleness?.level === "stale") st = "stale";
  const s = STATUS[st] || STATUS.unavailable;
  const at = meta?.as_of ?? asOf;
  const title = [s.label, meta?.source, at ? `As of ${timeLabel(at)}` : null, staleness?.message, meta?.note,
    meta?.missing?.length ? `Missing: ${meta.missing.join(", ")}` : null].filter(Boolean).join("\n");
  if (iconOnly) return <span title={title} aria-label={s.label} className={`inline-block h-1.5 w-1.5 shrink-0 rounded-full ${s.dot} ${className}`} />;
  return (
    <span title={title} className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${s.ring} ${s.text} ${className}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot} ${st === "live" ? "animate-pulse" : ""}`} aria-hidden />
      {s.label}
      {!compact && at ? <span className="font-normal text-ink-3">{timeLabel(at).replace(" IST", "")}</span> : null}
    </span>
  );
}

/** Banner shown when the data on a page is stale, sample or unavailable. */
export function DataNotice({ meta, staleness }: { meta?: Meta | null; staleness?: Staleness | null }) {
  const st = meta?.status;
  if (!st || (st === "live" && staleness?.level !== "stale")) return null;
  const msg = st === "sample" ? "Sample data for fictional companies. These values are illustrative and are not market data."
    : st === "unavailable" ? meta?.note || "This data is not available from the current source."
    : st === "end_of_day" ? "End-of-day data. Prices are not live."
    : staleness?.message || "Data may be stale.";
  const cls = st === "sample" ? "border-accent/25 bg-accent/[0.06] text-accent-ink" : st === "unavailable" ? "border-line-2 bg-raised text-ink-2" : "border-warn/25 bg-warn/[0.06] text-warn";
  return <div className={`flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${cls}`}><CircleAlert size={14} className="mt-0.5 shrink-0" />{msg}</div>;
}

/* ------------------------------------------------------------------ numbers */
export function Delta({ value, className = "", suffix = "%", digits = 2, plain }: { value?: number | null; className?: string; suffix?: string; digits?: number; plain?: boolean }) {
  if (value === null || value === undefined || Number.isNaN(value)) return <span className={`num text-ink-3 ${className}`}>—</span>;
  const txt = suffix === "%" ? pct(value, digits) : `${value > 0 ? "+" : ""}${value.toFixed(digits)}${suffix}`;
  return <span className={`num ${plain ? "" : tone(value)} ${className}`}>{txt}</span>;
}

export function Stat({ label, value, sub, valueClass = "", learn }: { label: ReactNode; value: ReactNode; sub?: ReactNode; valueClass?: string; learn?: string }) {
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-1 text-xs text-ink-3">{label}{learn ? <LearnMore k={learn} /> : null}</div>
      <div className={`num mt-1 text-[15px] font-medium text-ink ${valueClass}`}>{value}</div>
      {sub ? <div className="mt-0.5 text-xs text-ink-3">{sub}</div> : null}
    </div>
  );
}

/* ------------------------------------------------------------------ scores */
export function scoreTone(v?: number | null, invert = false) {
  if (v === null || v === undefined) return { bar: "bg-ink-3", text: "text-ink-3" };
  const x = invert ? 100 - v : v;
  return x >= 70 ? { bar: "bg-up", text: "text-up" } : x >= 45 ? { bar: "bg-warn", text: "text-warn" } : { bar: "bg-down", text: "text-down" };
}

export function Meter({ value, invert = false, uncertainty, className = "" }: { value?: number | null; invert?: boolean; uncertainty?: number; className?: string }) {
  const t = scoreTone(value, invert);
  return (
    <div className={`relative h-1 w-full rounded-full bg-raised ${className}`} role="meter" aria-valuenow={value ?? 0} aria-valuemin={0} aria-valuemax={100}>
      {value !== null && value !== undefined ? <div className={`h-1 rounded-full ${t.bar} transition-[width] duration-700`} style={{ width: `${Math.max(2, value)}%` }} /> : null}
      {uncertainty && value !== null && value !== undefined ? (
        <div className="absolute -top-[3px] h-[10px] rounded-sm border border-ink-2/30" style={{ left: `${Math.max(0, value - uncertainty)}%`, width: `${Math.min(100, 2 * uncertainty)}%` }} />
      ) : null}
    </div>
  );
}

export function ScoreRow({ label, value, invert, weight, note }: { label: ReactNode; value?: number | null; invert?: boolean; weight?: number; note?: ReactNode }) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-3 text-xs">
        <span className="text-ink-2">{label}{weight !== undefined ? <span className="text-ink-3"> · {weight}%</span> : null}</span>
        <span className={`num font-medium ${scoreTone(value, invert).text}`}>{value === null || value === undefined ? "n/a" : Math.round(value)}</span>
      </div>
      <Meter value={value} invert={invert} />
      {note ? <div className="mt-1 text-[11px] text-ink-3">{note}</div> : null}
    </div>
  );
}

export function Score({ value, invert = false }: { value?: number | null; invert?: boolean }) {
  const t = scoreTone(value, invert);
  if (value === null || value === undefined) return <span className="num text-ink-3">n/a</span>;
  return (
    <span className="num inline-flex items-center gap-2 text-[13px]">
      <span className={`w-6 text-right font-semibold ${t.text}`}>{Math.round(value)}</span>
      <span className="h-1 w-10 rounded-full bg-raised"><span className={`block h-1 rounded-full ${t.bar}`} style={{ width: `${value}%` }} /></span>
    </span>
  );
}

const RS: Record<string, string> = {
  strong: "text-up border-up/25 bg-up/[0.07]",
  watchlist: "text-warn border-warn/25 bg-warn/[0.07]",
  avoid: "text-down border-down/25 bg-down/[0.07]",
};
/** Research label. Never a buy or sell instruction. */
export function ResearchStatus({ code, label, short }: { code: string; label: string; short?: boolean }) {
  const text = short ? ({ strong: "Strong", watchlist: "Watchlist", avoid: "Avoid" } as Record<string, string>)[code] || label : label;
  return <span title={`${label}: a research label, not a buy or sell instruction`} className={`inline-flex items-center rounded-md border px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap ${RS[code] || "border-line text-ink-2"}`}>{text}</span>;
}

/* ------------------------------------------------------------------ layout */
export function PageHeader({ title, description, actions, meta }: { title: string; description?: ReactNode; actions?: ReactNode; meta?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-[22px] font-semibold tracking-tight text-ink">{title}</h1>
          {meta}
        </div>
        {description ? <p className="mt-1 max-w-2xl text-sm text-ink-2">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

export function Panel({ title, subtitle, actions, children, className = "", bodyClass = "p-5", footer, id }: {
  title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; bodyClass?: string; footer?: ReactNode; id?: string;
}) {
  return (
    <section id={id} className={`panel fade-in min-w-0 ${className}`}>
      {title || actions ? (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-3.5">
          <div className="min-w-0">
            {title ? <h2 className="text-[13px] font-semibold text-ink">{title}</h2> : null}
            {subtitle ? <p className="mt-0.5 text-xs text-ink-3">{subtitle}</p> : null}
          </div>
          {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
        </div>
      ) : null}
      <div className={bodyClass}>{children}</div>
      {footer ? <div className="border-t border-line px-5 py-3 text-xs text-ink-3">{footer}</div> : null}
    </section>
  );
}

/* ------------------------------------------------------------------ controls */
type BtnProps = { children?: ReactNode; onClick?: () => void; href?: string; variant?: "primary" | "secondary" | "ghost"; size?: "sm" | "md"; icon?: ReactNode; disabled?: boolean; type?: "button" | "submit"; className?: string; title?: string; external?: boolean };
export function Button({ children, onClick, href, variant = "secondary", size = "md", icon, disabled, type = "button", className = "", title, external }: BtnProps) {
  const base = `inline-flex items-center justify-center gap-1.5 rounded-lg font-medium whitespace-nowrap transition-colors disabled:opacity-40 disabled:pointer-events-none ${size === "sm" ? "h-7 px-2.5 text-xs" : "h-9 px-3.5 text-[13px]"}`;
  const v = {
    primary: "bg-accent text-[#0b0d12] hover:bg-[#9d90ff]",
    secondary: "border border-line-2 bg-raised/60 text-ink hover:bg-raised hover:border-[#38415a]",
    ghost: "text-ink-2 hover:bg-raised hover:text-ink",
  }[variant];
  const cls = `${base} ${v} ${className}`;
  if (href) return external ? <a href={href} className={cls} title={title}>{icon}{children}</a> : <Link href={href} className={cls} title={title}>{icon}{children}</Link>;
  return <button type={type} onClick={onClick} disabled={disabled} className={cls} title={title}>{icon}{children}</button>;
}

export function Segmented<T extends string>({ value, onChange, options, size = "md", className = "" }: {
  value: T; onChange: (v: T) => void; options: { value: T; label: ReactNode; hint?: string }[]; size?: "sm" | "md"; className?: string;
}) {
  return (
    <div role="tablist" className={`inline-flex max-w-full overflow-x-auto rounded-lg border border-line bg-bg-2 p-0.5 ${className}`}>
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={value === o.value} title={o.hint} onClick={() => onChange(o.value)}
          className={`whitespace-nowrap rounded-md font-medium transition-colors ${size === "sm" ? "px-2 py-1 text-[11px]" : "px-3 py-1.5 text-xs"} ${value === o.value ? "bg-raised text-ink shadow-[inset_0_0_0_1px_var(--color-line-2)]" : "text-ink-3 hover:text-ink"}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Underline tabs for switching sections of a page. */
export function Tabs<T extends string>({ value, onChange, options }: { value: T; onChange: (v: T) => void; options: { value: T; label: ReactNode; count?: number }[] }) {
  return (
    <div role="tablist" className="flex gap-6 overflow-x-auto border-b border-line">
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={value === o.value} onClick={() => onChange(o.value)}
          className={`-mb-px whitespace-nowrap border-b-2 pb-2.5 text-[13px] font-medium transition-colors ${value === o.value ? "border-accent text-ink" : "border-transparent text-ink-3 hover:text-ink-2"}`}>
          {o.label}{o.count !== undefined ? <span className="num ml-1.5 text-ink-3">{o.count}</span> : null}
        </button>
      ))}
    </div>
  );
}

export function Chip({ active, onClick, children }: { active?: boolean; onClick?: () => void; children: ReactNode }) {
  return (
    <button onClick={onClick} aria-pressed={active}
      className={`h-7 rounded-full border px-3 text-xs font-medium capitalize transition-colors ${active ? "border-accent/50 bg-accent/15 text-ink" : "border-line text-ink-2 hover:border-line-2 hover:text-ink"}`}>
      {children}
    </button>
  );
}

export const inputCls = "h-9 w-full rounded-lg border border-line bg-bg-2 px-3 text-[13px] text-ink placeholder:text-ink-3 outline-none transition-colors focus:border-accent/60";

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block min-w-0">
      <span className="mb-1.5 block text-xs text-ink-3">{label}</span>
      {children}
      {hint ? <span className="mt-1 block text-[11px] text-ink-3">{hint}</span> : null}
    </label>
  );
}

export function Disclosure({ title, right, children, defaultOpen = false }: { title: ReactNode; right?: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border-b border-line last:border-0">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center gap-2 py-3 text-left">
        <ChevronRight size={14} className={`shrink-0 text-ink-3 transition-transform ${open ? "rotate-90" : ""}`} />
        <span className="min-w-0 flex-1 text-[13px] text-ink">{title}</span>
        {right}
      </button>
      {open ? <div className="fade-in pb-4 pl-6">{children}</div> : null}
    </div>
  );
}

export function WatchButton({ symbol, withLabel }: { symbol: string; withLabel?: boolean }) {
  const w = useWatchlist();
  const on = w.has(symbol);
  return (
    <button onClick={(e) => { e.preventDefault(); e.stopPropagation(); w.toggle(symbol); }} aria-pressed={on}
      title={on ? "Remove from watchlist" : "Add to watchlist"} aria-label={on ? `Remove ${symbol} from watchlist` : `Add ${symbol} to watchlist`}
      className={`inline-flex items-center gap-1.5 rounded-md transition-colors ${withLabel ? "h-9 border border-line-2 bg-raised/60 px-3 text-[13px] font-medium hover:bg-raised" : "p-1 hover:bg-raised"} ${on ? "text-warn" : "text-ink-3 hover:text-ink"}`}>
      <Star size={withLabel ? 14 : 13} fill={on ? "currentColor" : "none"} />
      {withLabel ? (on ? "Watching" : "Watch") : null}
    </button>
  );
}

export function SymbolCell({ symbol, name, href }: { symbol: string; name?: string; href?: string }) {
  return (
    <Link href={href || `/stock/${symbol}`} className="group block min-w-0">
      <div className="text-[13px] font-semibold text-ink group-hover:text-accent-ink">{symbol}</div>
      {name ? <div className="max-w-[200px] truncate text-xs text-ink-3">{name}</div> : null}
    </Link>
  );
}

/* ------------------------------------------------------------------ states */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} />;
}

export function LoadingPanel({ rows = 5, className = "" }: { rows?: number; className?: string }) {
  return (
    <div className={`panel space-y-3 p-5 ${className}`} aria-busy="true" aria-label="Loading">
      <Skeleton className="h-4 w-40" />
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} className="h-9 w-full" />)}
    </div>
  );
}

export function EmptyState({ title, body, action, icon }: { title: string; body?: ReactNode; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full border border-line bg-bg-2 text-ink-3">{icon || <Inbox size={18} />}</div>
      <div className="text-sm font-medium text-ink">{title}</div>
      {body ? <div className="mt-1 max-w-md text-xs leading-relaxed text-ink-3">{body}</div> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="panel flex flex-col items-center px-6 py-10 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full border border-down/30 bg-down/10 text-down"><CircleAlert size={18} /></div>
      <div className="text-sm font-medium text-ink">Could not load this data</div>
      <div className="mt-1 max-w-md text-xs text-ink-3">{error.message}</div>
      {retry ? <div className="mt-4"><Button size="sm" onClick={retry} icon={<RotateCw size={12} />}>Try again</Button></div> : null}
    </div>
  );
}

export function KV({ rows }: { rows: { k: ReactNode; v: ReactNode; learn?: string | null; muted?: boolean; title?: string }[] }) {
  return (
    <dl className="divide-y divide-line">
      {rows.map((r, i) => (
        <div key={i} className="flex items-center justify-between gap-4 py-2 text-[13px]">
          <dt className="flex items-center gap-1 text-ink-2">{r.k}{r.learn ? <LearnMore k={r.learn} /> : null}</dt>
          <dd className={`num text-right ${r.muted ? "text-ink-3" : "text-ink"}`} title={r.title}>{r.v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Bullets({ items, tone: t = "neutral" }: { items: string[]; tone?: "up" | "down" | "warn" | "neutral" }) {
  const dot = { up: "bg-up", down: "bg-down", warn: "bg-warn", neutral: "bg-ink-3" }[t];
  return (
    <ul className="space-y-2 text-[13px] leading-relaxed text-ink-2">
      {items.map((x, i) => <li key={i} className="flex gap-2.5"><span className={`mt-[8px] h-1 w-1 shrink-0 rounded-full ${dot}`} aria-hidden /><span>{x}</span></li>)}
    </ul>
  );
}
