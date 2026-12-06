"use client";
import Link from "next/link";
import { ReactNode, useState } from "react";
import { changeClass, pct, timeLabel } from "@/lib/format";
import { LearnMore } from "./LearnMore";

export type Meta = {
  source: string;
  status: "live" | "delayed" | "end_of_day" | "sample" | "unavailable";
  as_of?: string | null;
  delay_seconds?: number | null;
  note?: string | null;
  missing?: string[];
};

const STATUS_STYLE: Record<string, { label: string; cls: string; icon: string }> = {
  live: { label: "Live", cls: "text-up-ink border-up/40 bg-up/10", icon: "●" },
  delayed: { label: "Delayed", cls: "text-warn border-warn/40 bg-warn/10", icon: "◷" },
  end_of_day: { label: "End of day", cls: "text-accent-2 border-accent-2/40 bg-accent-2/10", icon: "◐" },
  sample: { label: "Sample data", cls: "text-serious border-serious/40 bg-serious/10", icon: "◇" },
  unavailable: { label: "Unavailable", cls: "text-ink-3 border-line bg-surface-2", icon: "○" },
};

/** Every live value shows its data status and timestamp. */
export function DataBadge({ meta, status, asOf, compact, iconOnly }: { meta?: Meta | null; status?: string; asOf?: string | null; compact?: boolean; iconOnly?: boolean }) {
  const st = meta?.status || status || "unavailable";
  const s = STATUS_STYLE[st] || STATUS_STYLE.unavailable;
  const at = meta?.as_of ?? asOf;
  const delay = meta?.delay_seconds ? ` · ${Math.round(meta.delay_seconds / 60)} min delay` : "";
  const title = [meta?.source, at ? `As of ${timeLabel(at)}` : null, meta?.note, meta?.missing?.length ? `Missing: ${meta.missing.join(", ")}` : null]
    .filter(Boolean)
    .join("\n");
  if (iconOnly)
    return <span title={`${s.label}\n${title}`} aria-label={s.label} className={`inline-flex h-5 w-5 items-center justify-center rounded-full border text-[10px] ${s.cls}`}>{s.icon}</span>;
  return (
    <span title={title} className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${s.cls}`}>
      <span aria-hidden>{s.icon}</span>
      {s.label}
      {!compact && at ? <span className="text-ink-3 font-normal">· {timeLabel(at)}{delay}</span> : null}
    </span>
  );
}

export function Change({ value, className = "" }: { value?: number | null; className?: string }) {
  const arrow = value === null || value === undefined || value === 0 ? "" : value > 0 ? "▲ " : "▼ ";
  return <span className={`num ${changeClass(value)} ${className}`}>{arrow}{pct(value)}</span>;
}

export function scoreColor(v?: number | null, invert = false) {
  if (v === null || v === undefined) return "bg-ink-3";
  const x = invert ? 100 - v : v;
  return x >= 70 ? "bg-up" : x >= 45 ? "bg-warn" : "bg-down";
}

export function ScoreBar({ value, invert = false, label, uncertainty }: { value?: number | null; invert?: boolean; label?: string; uncertainty?: number }) {
  return (
    <div className="w-full">
      {label ? (
        <div className="mb-1 flex justify-between text-xs text-ink-2">
          <span>{label}</span>
          <span className="num text-ink">
            {value === null || value === undefined ? "n/a" : value.toFixed(0)}
            {uncertainty ? <span className="text-ink-3"> ±{uncertainty.toFixed(0)}</span> : null}
          </span>
        </div>
      ) : null}
      <div className="relative h-1.5 w-full rounded-full bg-surface-2" role="meter" aria-valuenow={value ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        {value !== null && value !== undefined ? (
          <div className={`h-1.5 rounded-full ${scoreColor(value, invert)} transition-all duration-500`} style={{ width: `${Math.max(2, value)}%` }} />
        ) : null}
        {uncertainty && value !== null && value !== undefined ? (
          <div className="absolute top-[-2px] h-2.5 rounded-sm border border-ink-2/40" style={{ left: `${Math.max(0, value - uncertainty)}%`, width: `${Math.min(100, 2 * uncertainty)}%` }} />
        ) : null}
      </div>
    </div>
  );
}

export function ScoreChip({ value, invert = false }: { value?: number | null; invert?: boolean }) {
  if (value === null || value === undefined) return <span className="text-ink-3">n/a</span>;
  const x = invert ? 100 - value : value;
  const cls = x >= 70 ? "text-up-ink border-up/40" : x >= 45 ? "text-warn border-warn/40" : "text-down-ink border-down/40";
  return <span className={`num inline-block min-w-10 rounded-md border px-1.5 py-0.5 text-center text-xs ${cls}`}>{value.toFixed(0)}</span>;
}

export function StatusPill({ code, label }: { code: string; label: string }) {
  const map: Record<string, string> = {
    strong: "text-up-ink border-up/40 bg-up/10",
    watchlist: "text-warn border-warn/40 bg-warn/10",
    avoid: "text-down-ink border-down/40 bg-down/10",
  };
  const icon: Record<string, string> = { strong: "◆", watchlist: "◎", avoid: "⚠" };
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${map[code] || ""}`}>
      <span aria-hidden>{icon[code]}</span>
      {label}
    </span>
  );
}

export function Section({ title, subtitle, right, children, className = "" }: { title: ReactNode; subtitle?: ReactNode; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card p-5 fade-in ${className}`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold tracking-wide text-ink">{title}</h2>
          {subtitle ? <p className="mt-0.5 text-xs text-ink-3">{subtitle}</p> : null}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
      <span className="h-3 w-3 animate-spin rounded-full border-2 border-accent border-t-transparent" />
      {label}…
    </div>
  );
}

export function ErrorBox({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="rounded-lg border border-down/40 bg-down/10 p-4 text-sm text-down-ink">
      <div className="font-medium">Could not load data</div>
      <div className="mt-1 text-ink-2">{error.message}</div>
      <div className="mt-1 text-xs text-ink-3">Is the API running? Locally: `vercel dev` from the repo root, or uvicorn on :8000 with NEXT_PUBLIC_API_URL set.</div>
      {retry ? <button onClick={retry} className="mt-2 rounded border border-line px-2 py-1 text-xs text-ink hover:bg-surface-2">Retry</button> : null}
    </div>
  );
}

export function Tabs<T extends string>({ value, onChange, options }: { value: T; onChange: (v: T) => void; options: { value: T; label: string; hint?: string }[] }) {
  return (
    <div className="flex flex-wrap gap-1 rounded-lg border border-line bg-surface p-1" role="tablist">
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          aria-selected={value === o.value}
          title={o.hint}
          onClick={() => onChange(o.value)}
          className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${value === o.value ? "bg-accent/20 text-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink"}`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function SymbolLink({ symbol, name, horizon }: { symbol: string; name?: string; horizon?: string }) {
  return (
    <Link href={`/stock/${symbol}${horizon ? `?horizon=${horizon}` : ""}`} className="group">
      <div className="font-semibold text-ink group-hover:text-accent">{symbol}</div>
      {name ? <div className="truncate text-xs text-ink-3">{name}</div> : null}
    </Link>
  );
}

export function MetricRow({ label, display, learnKey, missing }: { label: string; display: string; learnKey?: string | null; missing?: string | null }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-line/60 py-1.5 text-sm last:border-0">
      <span className="flex items-center gap-1 text-ink-2">
        {label}
        {learnKey ? <LearnMore k={learnKey} /> : null}
      </span>
      <span className={`num ${missing ? "text-ink-3" : "text-ink"}`} title={missing || undefined}>{display}</span>
    </div>
  );
}

export function Collapsible({ title, children, defaultOpen = false }: { title: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="rounded-lg border border-line">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center justify-between px-3 py-2 text-left text-sm text-ink hover:bg-surface-2" aria-expanded={open}>
        {title}
        <span className="text-ink-3">{open ? "−" : "+"}</span>
      </button>
      {open ? <div className="border-t border-line px-3 py-3">{children}</div> : null}
    </div>
  );
}

export function BulletList({ items, tone = "neutral" }: { items: string[]; tone?: "up" | "down" | "warn" | "neutral" }) {
  const dot = { up: "text-up-ink", down: "text-down-ink", warn: "text-warn", neutral: "text-accent" }[tone];
  const icon = { up: "+", down: "−", warn: "!", neutral: "•" }[tone];
  return (
    <ul className="space-y-1.5 text-sm text-ink-2">
      {items.map((x, i) => (
        <li key={i} className="flex gap-2">
          <span className={`${dot} mt-0.5 w-3 shrink-0 text-center font-bold`} aria-hidden>{icon}</span>
          <span>{x}</span>
        </li>
      ))}
    </ul>
  );
}

export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {subtitle ? <p className="mt-1 max-w-3xl text-sm text-ink-2">{subtitle}</p> : null}
      </div>
      {right}
    </div>
  );
}
