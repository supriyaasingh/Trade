"use client";
import { useApi } from "@/lib/api";

export type FilterState = { sector: string[]; cap: string[]; min_price?: string; max_price?: string; min_traded_value_cr?: string; min_score?: string; index?: string };
export const emptyFilters: FilterState = { sector: [], cap: [] };
const CAPS = ["large", "mid", "small", "micro"];
const INDICES = ["NIFTY 50", "NIFTY NEXT 50", "NIFTY 100", "NIFTY 200", "NIFTY 500", "NIFTY MIDCAP 150", "NIFTY SMALLCAP 250", "BANK NIFTY", "SENSEX"];

export function Filters({ value, onChange, showPrice = true }: { value: FilterState; onChange: (f: FilterState) => void; showPrice?: boolean }) {
  const { data } = useApi<any>("/api/universe?limit=1");
  const sectors: string[] = data?.sectors || [];
  const toggle = (k: "sector" | "cap", v: string) =>
    onChange({ ...value, [k]: value[k].includes(v) ? value[k].filter((x) => x !== v) : [...value[k], v] });
  const input = (k: keyof FilterState, label: string, ph: string) => (
    <label className="flex flex-col gap-1 text-[11px] text-ink-3">
      {label}
      <input type="number" inputMode="decimal" value={(value[k] as string) || ""} placeholder={ph}
        onChange={(e) => onChange({ ...value, [k]: e.target.value })}
        className="w-28 rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink focus:border-accent focus:outline-none" />
    </label>
  );
  return (
    <div className="card space-y-3 p-4">
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <div className="mb-1 text-[11px] text-ink-3">Market cap</div>
          <div className="flex gap-1">
            {CAPS.map((c) => (
              <button key={c} onClick={() => toggle("cap", c)} aria-pressed={value.cap.includes(c)}
                className={`rounded-md border px-2 py-1 text-xs capitalize ${value.cap.includes(c) ? "border-accent bg-accent/20 text-ink" : "border-line text-ink-2 hover:text-ink"}`}>{c}</button>
            ))}
          </div>
        </div>
        <label className="flex flex-col gap-1 text-[11px] text-ink-3">
          Index
          <select value={value.index || ""} onChange={(e) => onChange({ ...value, index: e.target.value || undefined })}
            className="rounded-md border border-line bg-bg px-2 py-1 text-sm text-ink">
            <option value="">All</option>
            {INDICES.map((i) => <option key={i}>{i}</option>)}
          </select>
        </label>
        {showPrice ? input("min_price", "Min price ₹", "0") : null}
        {showPrice ? input("max_price", "Max price ₹", "any") : null}
        {input("min_traded_value_cr", "Min daily value (₹ cr)", "0")}
        {input("min_score", "Min score", "0")}
        <button onClick={() => onChange(emptyFilters)} className="ml-auto text-xs text-ink-3 hover:text-ink">Reset filters</button>
      </div>
      {sectors.length ? (
        <div className="flex flex-wrap gap-1">
          {sectors.map((s) => (
            <button key={s} onClick={() => toggle("sector", s)} aria-pressed={value.sector.includes(s)}
              className={`rounded-full border px-2.5 py-0.5 text-[11px] ${value.sector.includes(s) ? "border-accent bg-accent/20 text-ink" : "border-line text-ink-3 hover:text-ink"}`}>{s}</button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function filterParams(f: FilterState) {
  return { sector: f.sector, cap: f.cap, index: f.index, min_price: f.min_price, max_price: f.max_price, min_traded_value_cr: f.min_traded_value_cr, min_score: f.min_score };
}
