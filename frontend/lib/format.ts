export function inr(x: number | null | undefined, decimals = 0): string {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return x.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}
export function price(x: number | null | undefined) {
  return x === null || x === undefined ? "—" : `₹${inr(x, 2)}`;
}
export function crore(x: number | null | undefined) {
  if (x === null || x === undefined) return "—";
  if (Math.abs(x) >= 1e5) return `₹${inr(x / 1e5, 2)} L cr`;
  return `₹${inr(x, 0)} cr`;
}
export function pct(x: number | null | undefined, d = 2, signed = true) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return `${signed && x > 0 ? "+" : ""}${x.toFixed(d)}%`;
}
export function num(x: number | null | undefined, d = 2) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return x.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });
}
export function compact(x: number | null | undefined) {
  if (x === null || x === undefined) return "—";
  if (x >= 1e7) return `${(x / 1e7).toFixed(2)} cr`;
  if (x >= 1e5) return `${(x / 1e5).toFixed(2)} L`;
  return inr(x);
}
export function timeLabel(iso?: string | null) {
  if (!iso) return "unknown time";
  const d = new Date(iso);
  return d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }) + " IST";
}
export function changeClass(x: number | null | undefined) {
  if (x === null || x === undefined || x === 0) return "text-ink-2";
  return x > 0 ? "text-up" : "text-down";
}

export function signed(x: number | null | undefined, d = 2) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return `${x > 0 ? "+" : ""}${x.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d })}`;
}
export function rupee(x: number | null | undefined, d = 2) {
  return x === null || x === undefined || Number.isNaN(x) ? "—" : `₹${inr(x, d)}`;
}
/** ₹ crore with lakh-crore compaction: 211046 -> ₹2.11 L cr */
export function cr(x: number | null | undefined) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  if (Math.abs(x) >= 1e5) return `₹${(x / 1e5).toFixed(2)} L cr`;
  if (Math.abs(x) >= 1000) return `₹${inr(x / 1000, 1)}k cr`;
  return `₹${inr(x, 0)} cr`;
}
export function ago(iso?: string | null) {
  if (!iso) return "—";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return `${Math.max(0, Math.round(s))}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}
export function istTime(iso?: string | null, withDate = true) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-IN", withDate
    ? { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }
    : { hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "Asia/Kolkata" });
}
export const tone = (x: number | null | undefined) => (x === null || x === undefined || x === 0 ? "text-ink-2" : x > 0 ? "text-up" : "text-down");
