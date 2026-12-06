"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { BellRing, Pause, Play, Plus, Trash2 } from "lucide-react";
import { api, useApi } from "@/lib/api";
import { istTime } from "@/lib/format";
import { Button, DataBadge, EmptyState, ErrorState, Field, LoadingPanel, PageHeader, Panel, inputCls } from "@/components/ui";

function Alerts() {
  const sp = useSearchParams();
  const { data, error, reload } = useApi<any>("/api/alerts");
  const events = useApi<any[]>("/api/alerts/events");
  const [form, setForm] = useState({ kind: "price_above", symbol: sp.get("symbol") || "", threshold: "", note: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const [fired, setFired] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  const kinds = data?.kinds || {};
  const spec = kinds[form.kind];

  const create = async () => {
    try {
      await api("/api/alerts", { method: "POST", body: JSON.stringify({ kind: form.kind, symbol: form.symbol || null, threshold: form.threshold === "" ? null : Number(form.threshold), note: form.note || null }) });
      setMsg(null); setForm({ ...form, threshold: "", note: "" }); reload();
    } catch (e: any) { setMsg(e.message); }
  };
  const evaluate = async () => {
    setBusy(true);
    try { const r = await api<any>("/api/alerts/evaluate", { method: "POST" }); setFired(r.triggered); events.reload(); } finally { setBusy(false); }
  };
  const toggle = async (a: any) => { await api(`/api/alerts/${a.id}`, { method: "PATCH", body: JSON.stringify({ active: !a.active }) }); reload(); };
  const del = async (a: any) => { await api(`/api/alerts/${a.id}`, { method: "DELETE" }); reload(); };

  if (error) return <ErrorState error={error} retry={reload} />;
  return (
    <div className="space-y-6">
      <PageHeader title="Alerts"
        description="Rules are checked in the background on a long-running server, and whenever you press “Check now”. Each trigger records the data status and timestamp it was based on."
        actions={<Button variant="primary" onClick={evaluate} disabled={busy} icon={<BellRing size={14} />}>{busy ? "Checking…" : "Check now"}</Button>} />

      <Panel title="New alert">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Type">
            <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} className={`${inputCls} w-56`}>
              {Object.entries(kinds).map(([k, v]: any) => <option key={k} value={k}>{v.label}</option>)}
            </select>
          </Field>
          <Field label={`Symbol ${spec?.needs_symbol ? "(required)" : "(blank = all stocks)"}`}>
            <input value={form.symbol} onChange={(e) => setForm({ ...form, symbol: e.target.value.toUpperCase() })} className={`${inputCls} w-36`} />
          </Field>
          <Field label={`Threshold${spec?.unit ? ` (${spec.unit})` : ""}`}>
            <input inputMode="decimal" value={form.threshold} placeholder={spec?.default != null ? String(spec.default) : ""} onChange={(e) => setForm({ ...form, threshold: e.target.value })} className={`${inputCls} w-32`} />
          </Field>
          <Field label="Note">
            <input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} className={`${inputCls} w-64`} />
          </Field>
          <Button onClick={create} icon={<Plus size={14} />}>Create alert</Button>
          {msg ? <span className="text-xs text-down">{msg}</span> : null}
        </div>
      </Panel>

      {fired ? (
        <Panel title={`Check result: ${fired.length} triggered, ${fired.filter((f) => f.new).length} new`}>
          {fired.length === 0 ? <p className="text-xs text-ink-3">No rule matched the current data.</p> : (
            <ul className="divide-y divide-line">
              {fired.map((f, i) => (
                <li key={i} className="flex items-start gap-3 py-2.5 text-[13px]">
                  <span className={`mt-0.5 rounded px-1.5 text-[10px] font-semibold ${f.new ? "bg-accent/15 text-accent-ink" : "text-ink-3"}`}>{f.new ? "NEW" : "SEEN"}</span>
                  <span className="flex-1 text-ink-2">{f.message}</span>
                  <DataBadge status={f.evidence.data_status} asOf={f.data_as_of} compact />
                </li>
              ))}
            </ul>
          )}
        </Panel>
      ) : null}

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Your alerts" bodyClass="p-0">
          {!data ? <div className="p-5"><LoadingPanel rows={3} /></div> : data.alerts.length === 0 ? <EmptyState title="No alerts yet" body="Create one above, or use “Create alert” on a stock page." /> : (
            <ul className="divide-y divide-line">
              {data.alerts.map((a: any) => (
                <li key={a.id} className="flex items-center gap-3 px-5 py-3 text-[13px]">
                  <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${a.active ? "bg-up" : "bg-ink-3"}`} />
                  <span className="min-w-0 flex-1">
                    <span className="text-ink">{a.label}</span>
                    <span className="block truncate text-xs text-ink-3">{a.symbol || "All stocks"}{a.threshold != null ? ` · ${a.threshold}` : ""}{a.note ? ` · ${a.note}` : ""}{a.active ? "" : " · paused"}</span>
                  </span>
                  <button onClick={() => toggle(a)} className="rounded p-1.5 text-ink-3 hover:bg-raised hover:text-ink" aria-label={a.active ? "Pause alert" : "Resume alert"}>{a.active ? <Pause size={14} /> : <Play size={14} />}</button>
                  <button onClick={() => del(a)} className="rounded p-1.5 text-ink-3 hover:bg-raised hover:text-down" aria-label="Delete alert"><Trash2 size={14} /></button>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Panel title="Trigger history" bodyClass="p-0">
          {!events.data ? <div className="p-5"><LoadingPanel rows={3} /></div> : events.data.length === 0 ? <EmptyState title="Nothing triggered yet" /> : (
            <ul className="max-h-[520px] divide-y divide-line overflow-y-auto">
              {events.data.map((e: any) => (
                <li key={e.id} className="px-5 py-3">
                  <div className="text-[13px] text-ink-2">{e.message}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-ink-3">Checked {istTime(e.triggered_at + "Z")} · data as of {istTime(e.data_as_of)} {e.evidence?.data_status ? <DataBadge status={e.evidence.data_status} compact /> : null}</div>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  );
}

export default function Page() {
  return <Suspense fallback={<LoadingPanel />}><Alerts /></Suspense>;
}
