"use client";
import Link from "next/link";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, KeyRound, LogOut, PlugZap, ShieldCheck, TriangleAlert } from "lucide-react";
import { API_URL, api, invalidate, useApi } from "@/lib/api";
import { ago, istTime } from "@/lib/format";
import { Bullets, Button, DataBadge, ErrorState, KV, LoadingPanel, PageHeader, Panel } from "@/components/ui";

const REASONS: Record<string, string> = {
  state: "The sign-in request could not be verified (it may have expired). Please try again.",
  cancelled: "Sign-in was cancelled on the Zerodha page.",
  denied: "This Zerodha user is not on the allowed list for this StockMind server.",
  exchange: "Zerodha rejected the session exchange. Check the API secret and redirect URL.",
};

function Settings() {
  const sp = useSearchParams();
  const { data: auth, error, reload } = useApi<any>("/api/auth/status");
  const { data: status, reload: reloadStatus } = useApi<any>("/api/data/status");
  const [busy, setBusy] = useState(false);
  const flag = sp.get("kite");
  const logout = async () => {
    setBusy(true);
    try { await api("/api/auth/kite/logout", { method: "POST" }); invalidate("/api"); await reload(); await reloadStatus(); } finally { setBusy(false); }
  };
  if (error) return <ErrorState error={error} retry={reload} />;
  if (!auth) return <LoadingPanel rows={6} />;
  const k = auth.kite;
  const sess = k?.session;
  return (
    <div className="space-y-6">
      <PageHeader title="Settings" description="Data sources, your Zerodha connection and how StockMind handles credentials and market data." />

      {flag === "connected" ? <Banner tone="up" icon={<CheckCircle2 size={15} />}>Zerodha connected. Live data and your account views are now available.</Banner> : null}
      {flag === "error" ? <Banner tone="down" icon={<TriangleAlert size={15} />}>{REASONS[sp.get("reason") || ""] || "Zerodha sign-in failed."}</Banner> : null}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <Panel title="Zerodha Kite Connect" subtitle="Primary source for live quotes, market depth, historical candles, holdings and orders"
          actions={k ? <span className={`inline-flex items-center gap-1.5 text-xs ${k.connected ? "text-up" : "text-ink-3"}`}><span className={`h-1.5 w-1.5 rounded-full ${k.connected ? "bg-up" : "bg-ink-3"}`} />{k.connected ? "Connected" : "Not connected"}</span> : null}>
          {!k ? (
            <div className="space-y-3 text-[13px] text-ink-2">
              <p>Kite is not the active provider. StockMind is running on <span className="text-ink">{status?.provider?.name || auth.provider}</span>.</p>
              <p className="text-xs text-ink-3">To enable it, set these on the backend (never in the frontend):</p>
              <code className="block rounded-lg border border-line bg-bg-2 px-3 py-2.5 font-mono text-[11px] leading-relaxed text-ink-2">
                STOCKMIND_PROVIDER=kite<br />STOCKMIND_KITE_API_KEY=…<br />STOCKMIND_KITE_API_SECRET=…<br />STOCKMIND_SECRET_KEY=&lt;32+ random characters&gt;<br />STOCKMIND_APP_URL=https://your-domain
              </code>
              <p className="text-xs text-ink-3">Register <span className="font-mono text-ink-2">https://your-domain/api/auth/kite/callback</span> as the redirect URL in the Kite developer console. Full steps are in docs/KITE.md.</p>
            </div>
          ) : k.config_error ? (
            <Banner tone="warn" icon={<TriangleAlert size={15} />}>{k.config_error}</Banner>
          ) : (
            <div className="space-y-5">
              {sess ? (
                <KV rows={[
                  { k: "User", v: `${sess.user_name || ""} (${sess.user_id})` },
                  { k: "Signed in", v: istTime(sess.login_at) },
                  { k: "Session expires", v: `${istTime(sess.expires_at)} · Kite tokens expire daily at 6:00 IST` },
                                  ]} />
              ) : <p className="text-[13px] text-ink-2">Sign in with your Zerodha account. You will be sent to Zerodha to log in, then returned here.</p>}
              <div className="flex flex-wrap gap-2">
                {k.connected && auth.signed_in ? (
                  <Button onClick={logout} disabled={busy} icon={<LogOut size={14} />}>Disconnect</Button>
                ) : (
                  <Button variant="primary" href={`${API_URL}/api/auth/kite/login`} external icon={<PlugZap size={14} />}>{k.connected ? "Sign in to this browser" : "Connect Zerodha"}</Button>
                )}
              </div>
              <div className="rounded-lg border border-line bg-bg-2 px-4 py-3">
                <div className="eyebrow mb-2">Live stream</div>
                <KV rows={[
                  { k: "WebSocket", v: <span className="capitalize">{k.ticker?.state || "disabled"}</span> },
                  ...(k.ticker?.subscribed !== undefined ? [{ k: "Instruments", v: String(k.ticker.subscribed) }] : []),
                  ...(k.ticker?.last_message_at ? [{ k: "Last message", v: ago(new Date(k.ticker.last_message_at * 1000).toISOString()) }] : []),
                  ...(k.ticker?.reconnects ? [{ k: "Reconnects", v: String(k.ticker.reconnects) }] : []),
                  ...(k.ticker?.note ? [{ k: "Note", v: k.ticker.note, muted: true }] : []),
                ]} />
              </div>
            </div>
          )}
        </Panel>

        <Panel title="Security" actions={<ShieldCheck size={16} className="text-up" />}>
          <Bullets items={[
            "The API key, secret and access token stay on the server. The browser only holds a signed, HttpOnly session cookie.",
            "Access tokens are encrypted at rest (Fernet, key derived from STOCKMIND_SECRET_KEY) and deleted on sign-out or expiry.",
            "Sign-in uses Zerodha's OAuth flow with a one-time state value to block forged callbacks.",
            "Requests to Kite respect its rate limits, retry transient errors with backoff and stop immediately on token errors.",
            "StockMind is read-only: it never places, modifies or cancels orders. Paper trading is simulated separately.",
          ]} />
        </Panel>
      </div>

      <Panel title="Data sources" subtitle={status ? `Checked ${istTime(status.checked_at)}` : undefined} bodyClass="p-0"
        actions={<Button size="sm" variant="ghost" onClick={reloadStatus}>Refresh</Button>}>
        {!status ? <div className="p-5"><LoadingPanel rows={4} /></div> : (
          <>
            <div className="border-b border-line px-5 py-3 text-xs text-ink-2">{status.provider.note}</div>
            <ul className="divide-y divide-line">
              {status.feeds.map((f: any) => (
                <li key={f.feed} className="grid gap-2 px-5 py-3 sm:grid-cols-[200px_minmax(0,1fr)_auto] sm:items-center">
                  <div className="text-[13px] font-medium text-ink">{f.feed}</div>
                  <div className="min-w-0 text-xs text-ink-3"><span className="text-ink-2">{f.source}</span>{f.staleness?.message ? ` · ${f.staleness.message}` : ""}{f.missing?.length ? ` · missing: ${f.missing.join(", ")}` : ""}</div>
                  <DataBadge status={f.status} asOf={f.as_of} staleness={f.staleness} />
                </li>
              ))}
            </ul>
          </>
        )}
      </Panel>

      <Panel title="Market data usage" actions={<KeyRound size={15} className="text-ink-3" />}>
        <div className="space-y-2 text-[13px] leading-relaxed text-ink-2">
          <p>Data received through Kite Connect is licensed to you for personal use. When Kite is active, every market-data page requires your own Zerodha sign-in, and StockMind does not share or redistribute that data.</p>
          <p>Follow Zerodha&apos;s API terms and the applicable exchange and SEBI requirements. Zerodha Coin does not provide a public live stock API; mutual fund holdings come from Kite&apos;s read-only MF endpoints, and NAVs from AMFI.</p>
          <p>Research scores rank how well metrics fit a horizon. They are not probabilities of profit and not investment advice. <Link href="/learn" className="text-accent-ink hover:underline">How every metric is calculated</Link></p>
        </div>
      </Panel>
    </div>
  );
}

function Banner({ tone, icon, children }: { tone: "up" | "down" | "warn"; icon: React.ReactNode; children: React.ReactNode }) {
  const cls = { up: "border-up/25 bg-up/[0.06] text-up", down: "border-down/25 bg-down/[0.06] text-down", warn: "border-warn/25 bg-warn/[0.06] text-warn" }[tone];
  return <div className={`flex items-start gap-2.5 rounded-lg border px-4 py-3 text-[13px] ${cls}`}>{icon}<span className="text-ink-2">{children}</span></div>;
}

export default function Page() {
  return <Suspense fallback={<LoadingPanel />}><Settings /></Suspense>;
}
