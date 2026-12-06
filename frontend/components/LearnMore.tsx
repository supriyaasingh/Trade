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
        className={label ? "text-xs font-medium text-accent-ink hover:underline" : "inline-flex h-[15px] w-[15px] shrink-0 items-center justify-center rounded-full border border-line-2 text-[9px] font-semibold text-ink-3 transition-colors hover:border-accent hover:text-accent-ink"}
        aria-label={`Learn more about ${k.replace(/_/g, " ")}`}
        title="Learn more"
      >
        {label || "?"}
      </button>
      {open ? (
        <div className="fixed inset-0 z-[70] flex justify-end bg-black/55 backdrop-blur-[2px]" onClick={(e) => { e.stopPropagation(); setOpen(false); }}>
          <aside role="dialog" aria-modal="true" aria-label="Explanation" className="fade-in h-full w-full max-w-md overflow-y-auto border-l border-line-2 bg-card p-7 text-left" onClick={(e) => e.stopPropagation()}>
            <div className="mb-5 flex items-center justify-between">
              <div className="eyebrow text-accent-ink">Learn more</div>
              <button onClick={() => setOpen(false)} className="rounded-md p-1 text-ink-3 hover:bg-raised hover:text-ink" aria-label="Close">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 6 6 18M6 6l12 12" /></svg>
              </button>
            </div>
            {entry === undefined ? (
              <div className="text-sm text-ink-3">Loading…</div>
            ) : entry === null ? (
              <div className="text-sm text-ink-3">No explanation available for “{k}”.</div>
            ) : (
              <div className="space-y-4 text-sm leading-relaxed">
                <h3 className="text-base font-semibold text-ink">{entry.title}</h3>
                <p className="text-ink">{entry.short}</p>
                <p className="text-ink-2">{entry.detail}</p>
                {entry.formula ? (
                  <div>
                    <div className="eyebrow mb-1.5">Formula</div>
                    <code className="block rounded-lg border border-line bg-bg-2 p-3 font-mono text-xs leading-relaxed text-ink">{entry.formula}</code>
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
    <div className={warn ? "rounded-lg border border-warn/25 bg-warn/[0.05] p-3" : ""}>
      <div className={`eyebrow mb-1.5 ${warn ? "!text-warn" : ""}`}>{title}</div>
      <p className="text-ink-2">{text}</p>
    </div>
  );
}
