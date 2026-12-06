"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Entry = { key: string; title: string; short: string; detail: string; formula?: string | null; how_to_read?: string | null; pitfalls?: string | null; example?: string | null };
const cache = new Map<string, Entry | null>();

/** "Learn more" button for any financial metric. Opens an explanation drawer. */
export function LearnMore({ k, label }: { k: string; label?: string }) {
  const [open, setOpen] = useState(false);
  const [entry, setEntry] = useState<Entry | null | undefined>(cache.get(k));

  useEffect(() => {
    if (!open || cache.has(k)) return;
    api<Entry>(`/api/learn/${k}`)
      .then((e) => { cache.set(k, e); setEntry(e); })
      .catch(() => { cache.set(k, null); setEntry(null); });
  }, [open, k]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <>
      <button
        onClick={(e) => { e.preventDefault(); e.stopPropagation(); setOpen(true); }}
        className={label ? "text-xs text-accent hover:underline" : "inline-flex h-4 w-4 items-center justify-center rounded-full border border-line text-[10px] text-ink-3 hover:border-accent hover:text-accent"}
        aria-label={`Learn more about ${k.replace(/_/g, " ")}`}
        title="Learn more"
      >
        {label || "?"}
      </button>
      {open ? (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50" onClick={() => setOpen(false)}>
          <aside role="dialog" aria-modal="true" className="fade-in h-full w-full max-w-md overflow-y-auto border-l border-line bg-surface p-6" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-start justify-between">
              <div className="text-xs uppercase tracking-wider text-accent">Learn</div>
              <button onClick={() => setOpen(false)} className="text-ink-3 hover:text-ink" aria-label="Close">✕</button>
            </div>
            {entry === undefined ? (
              <div className="text-sm text-ink-3">Loading…</div>
            ) : entry === null ? (
              <div className="text-sm text-ink-3">No explanation available for “{k}”.</div>
            ) : (
              <div className="space-y-4 text-sm leading-relaxed">
                <h3 className="text-lg font-semibold text-ink">{entry.title}</h3>
                <p className="text-ink">{entry.short}</p>
                <p className="text-ink-2">{entry.detail}</p>
                {entry.formula ? (
                  <div>
                    <div className="mb-1 text-xs uppercase tracking-wider text-ink-3">Formula</div>
                    <code className="block rounded-md border border-line bg-bg p-3 font-mono text-xs text-ink">{entry.formula}</code>
                  </div>
                ) : null}
                {entry.example ? <Block title="Example" text={entry.example} /> : null}
                {entry.how_to_read ? <Block title="How to read it" text={entry.how_to_read} /> : null}
                {entry.pitfalls ? <Block title="Watch out" text={entry.pitfalls} warn /> : null}
              </div>
            )}
          </aside>
        </div>
      ) : null}
    </>
  );
}

function Block({ title, text, warn }: { title: string; text: string; warn?: boolean }) {
  return (
    <div className={warn ? "rounded-md border border-warn/30 bg-warn/5 p-3" : ""}>
      <div className={`mb-1 text-xs uppercase tracking-wider ${warn ? "text-warn" : "text-ink-3"}`}>{warn ? "⚠ " : ""}{title}</div>
      <p className="text-ink-2">{text}</p>
    </div>
  );
}
