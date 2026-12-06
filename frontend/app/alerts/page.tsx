"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, useApi } from "@/lib/api";
import { timeLabel } from "@/lib/format";
import { DataBadge, ErrorBox, Loading, PageHeader, Section } from "@/components/ui";

function Alerts() {
  const sp = useSearchParams();
  const { data, error, reload } = useApi<any>("/api/alerts");
  const events = useApi<any[]>("/api/alerts/events");
  const [form, setForm] = useState({ kind: "price_above", symbol: sp.get("symbol") || "", threshold: "", note: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const [fired, setFired] = useState<any[] | null>(null);
  const kinds = data?.kinds || {};
  const spec = kinds[form.kind];

  const create = async () => {
    try {
      await api("/api/alerts", { method: "POST", body: JSON.stringify({ kind: form.kind, symbol: form.symbol || null, threshold: form.threshold === "" ? null : Number(form.threshold), note: form.note || null }) });
      setMsg(null); setForm({ ...form, threshold: "", note: "" }); reload();
    } catch (e: any) { setMsg(e.message); }
  };
  const evaluate = async () => { const r = await api<any>("/api/alerts/evaluate", { method: "POST" }); setFired(r.triggered); events.reload(); };
  const toggle = async (a: any) => { await api(`/api/alerts/${a.id}`, { method: "PATCH", body: JSON.stringify({ active: !a.active }) }); reload(); };
  const del = async (a: any) => { await api(`/api/alerts/${a.id}`, { method: "DELETE" }); reload(); };

  if (error) return <ErrorBox error={error} retry={reload} />;
  return (
    <div className="space-y-5">
      <PageHeader title="Alerts" subtitle="Rules are checked in the background (every 5 minutes by default) and on demand. Each trigger records the data status and timestamp it was based on."
        right={<button onClick={evaluate} className="rounded-md bg-accent/20 px-3 py-1.5 text-sm hover:bg-accent/30">Check alerts now</button>} />
      <Section title="New alert">
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-[11px] text-ink-3">Type
            <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} className="rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink">
              {Object.entries(kinds).map(([k, v]: any) => <option key={k} value={k}>{v.label}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-[11px] text-ink-3">Symbol {spec?.needs_symbol ? "(required)" : "(blank = whole universe)"}
            <input value={form.symbol} onChange={(e) => setForm({ ...form, symbol: e.target.value.toUpperCase() })} className="w-32 rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-[11px] text-ink-3">Threshold {spec?.unit ? `(${spec.unit})` : ""}
            <input value={form.threshold} placeholder={spec?.default != null ? String(spec.default) : ""} onChange={(e) => setForm({ ...form, threshold: e.target.value })} className="w-32 rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-[11px] text-ink-3">Note
            <input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} className="w-56 rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink" />
          </label>
          <button onClick={create} className="rounded-md bg-accent/20 px-3 py-1.5 text-sm hover:bg-accent/30">Create</button>
          {msg ? <span className="text-xs text-down-ink">{msg}</span> : null}
        </div>
      </Section>
      {fired ? (
        <Section title={`Check result: ${fired.length} trigger(s), ${fired.filter((f) => f.new).length} new`}>
          <ul className="space-y-2 text-sm">
            {fired.map((f, i) => (
              <li key={i} className="flex items-start gap-3">
                <span className={`mt-0.5 text-xs ${f.new ? "text-accent" : "text-ink-3"}`}>{f.new ? "NEW" : "seen"}</span>
                <span className="flex-1 text-ink-2">{f.message}</span>
                <DataBadge status={f.evidence.data_status} asOf={f.data_as_of} compact />
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Your alerts">
          {!data ? <Loading /> : data.alerts.length === 0 ? <p className="text-sm text-ink-3">No alerts yet.</p> : (
            <ul className="divide-y divide-line/60 text-sm">
              {data.alerts.map((a: any) => (
                <li key={a.id} className="flex items-center gap-3 py-2">
                  <span className={`h-2 w-2 rounded-full ${a.active ? "bg-up" : "bg-ink-3"}`} aria-label={a.active ? "active" : "paused"} />
                  <span className="flex-1"><span className="text-ink">{a.label}</span> <span className="text-ink-3">{a.symbol || "all stocks"}{a.threshold != null ? ` · ${a.threshold}` : ""}{a.note ? ` · ${a.note}` : ""}</span></span>
                  <button onClick={() => toggle(a)} className="text-xs text-ink-3 hover:text-ink">{a.active ? "Pause" : "Resume"}</button>
                  <button onClick={() => del(a)} className="text-xs text-ink-3 hover:text-down-ink">Delete</button>
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title="Trigger history">
          {!events.data ? <Loading /> : events.data.length === 0 ? <p className="text-sm text-ink-3">Nothing triggered yet.</p> : (
            <ul className="divide-y divide-line/60 text-sm">
              {events.data.map((e: any) => (
                <li key={e.id} className="py-2">
                  <div className="text-ink-2">{e.message}</div>
                  <div className="mt-0.5 flex gap-2 text-[11px] text-ink-3">Checked {timeLabel(e.triggered_at + "Z")} · data as of {timeLabel(e.data_as_of)} {e.evidence?.data_status ? <DataBadge status={e.evidence.data_status} compact /> : null}</div>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<Loading />}><Alerts /></Suspense>;
}
