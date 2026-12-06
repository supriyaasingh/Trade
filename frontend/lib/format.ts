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
  return x > 0 ? "text-up-ink" : "text-down-ink";
}
