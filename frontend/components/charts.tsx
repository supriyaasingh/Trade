"use client";
import { ReactNode, useEffect, useRef, useState } from "react";
import {
  AreaSeries, CandlestickSeries, ColorType, CrosshairMode, HistogramSeries, IChartApi, ISeriesApi, LineSeries, LineStyle, Time, createChart,
} from "lightweight-charts";

/* Chart palette. Categorical slots validated for CVD and contrast on the card surface (#151923). */
export const C = {
  card: "#151923",
  grid: "rgba(146,154,170,0.07)",
  axis: "#6b7385",
  border: "#222837",
  text: "#929aaa",
  up: "#20c997",
  down: "#ff6577",
  accent: "#8b7cff",
  cat: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"],
  ema: { 9: "#338ced", 20: "#338ced", 21: "#e76624", 50: "#e76624", 200: "#d28e05" } as Record<number, string>,
  vwap: "#00a888",
};
const IST = 19800; // the library renders timestamps as UTC; shift so axes read in IST

function baseChart(el: HTMLElement, height: number, opts: { time?: boolean; priceFormat?: (p: number) => string } = {}): IChartApi {
  return createChart(el, {
    height,
    autoSize: true,
    layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: C.axis, fontSize: 11, fontFamily: "Inter Variable, Inter, system-ui", attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: C.grid } },
    rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.12, bottom: 0.08 } },
    timeScale: { borderVisible: false, timeVisible: !!opts.time, secondsVisible: false, fixLeftEdge: true, fixRightEdge: true },
    crosshair: {
      mode: CrosshairMode.Magnet,
      vertLine: { color: "rgba(146,154,170,0.35)", width: 1, style: LineStyle.Dashed, labelBackgroundColor: "#1c2230" },
      horzLine: { color: "rgba(146,154,170,0.35)", width: 1, style: LineStyle.Dashed, labelBackgroundColor: "#1c2230" },
    },
    localization: opts.priceFormat ? { priceFormatter: opts.priceFormat } : undefined,
    handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
    handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
  });
}

const fmt = (v: number, d = 2) => v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtTime = (t: number, intraday: boolean) =>
  new Date((t) * 1000).toLocaleString("en-IN", intraday
    ? { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }
    : { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Kolkata" });

function ema(values: number[], n: number): (number | null)[] {
  const k = 2 / (n + 1);
  let prev: number | null = null;
  return values.map((v, i) => {
    if (i < n - 1) return null;
    prev = prev === null ? values.slice(0, n).reduce((a, b) => a + b, 0) / n : v * k + prev * (1 - k);
    return prev;
  });
}

export type CandleRow = { t: number; o: number; h: number; l: number; c: number; v: number };
export type Indicators = { ema20?: boolean; ema50?: boolean; ema200?: boolean; ema9?: boolean; ema21?: boolean; vwap?: boolean; volume?: boolean };
type Level = { price: number; label: string; color: string };

/** Candlesticks with volume, EMA/VWAP overlays, plan levels and a crosshair OHLC legend. */
export function PriceChart({ candles, intraday = false, height = 420, levels, indicators, visibleBars }: {
  candles: CandleRow[]; intraday?: boolean; height?: number; levels?: Level[]; indicators: Indicators; visibleBars?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const last = candles[candles.length - 1];
  const [hover, setHover] = useState<{ row: CandleRow; prev?: CandleRow; vals: Record<string, number | null> } | null>(null);

  useEffect(() => {
    if (!ref.current || !candles.length) return;
    const chart = baseChart(ref.current, height, { time: intraday, priceFormat: (p) => fmt(p) });
    const t = (x: number) => (x + IST) as Time;
    const cs = chart.addSeries(CandlestickSeries, {
      upColor: C.up, downColor: C.down, borderVisible: false, wickUpColor: C.up, wickDownColor: C.down, priceLineColor: "#6b7385",
    });
    cs.setData(candles.map((x) => ({ time: t(x.t), open: x.o, high: x.h, low: x.l, close: x.c })));
    if (indicators.volume !== false) {
      const vol = chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
      vol.priceScale().applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
      vol.setData(candles.map((x) => ({ time: t(x.t), value: x.v, color: x.c >= x.o ? "rgba(32,201,151,0.28)" : "rgba(255,101,119,0.28)" })));
    }
    const closes = candles.map((x) => x.c);
    const overlays: { key: string; series: ISeriesApi<"Line">; values: (number | null)[] }[] = [];
    const wanted: [string, number][] = intraday
      ? ([["ema9", 9], ["ema21", 21]] as [string, number][]).filter(([k]) => (indicators as any)[k])
      : ([["ema20", 20], ["ema50", 50], ["ema200", 200]] as [string, number][]).filter(([k]) => (indicators as any)[k]);
    for (const [key, n] of wanted) {
      const values = ema(closes, n);
      const s = chart.addSeries(LineSeries, { color: C.ema[n], lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
      s.setData(candles.flatMap((x, i) => (values[i] === null ? [] : [{ time: t(x.t), value: values[i] as number }])));
      overlays.push({ key: `EMA ${n}`, series: s, values });
    }
    if (intraday && indicators.vwap) {
      let pv = 0, vv = 0;
      const values = candles.map((x) => { pv += ((x.h + x.l + x.c) / 3) * x.v; vv += x.v; return vv ? pv / vv : null; });
      const s = chart.addSeries(LineSeries, { color: C.vwap, lineWidth: 2, lineStyle: LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
      s.setData(candles.flatMap((x, i) => (values[i] === null ? [] : [{ time: t(x.t), value: values[i] as number }])));
      overlays.push({ key: "VWAP", series: s, values });
    }
    for (const lv of levels || []) cs.createPriceLine({ price: lv.price, color: lv.color, lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: true, title: lv.label });
    if (visibleBars && candles.length > visibleBars) chart.timeScale().setVisibleLogicalRange({ from: candles.length - visibleBars, to: candles.length - 1 });
    else chart.timeScale().fitContent();
    const index = new Map(candles.map((x, i) => [x.t + IST, i]));
    chart.subscribeCrosshairMove((p) => {
      if (!p.time) { setHover(null); return; }
      const i = index.get(p.time as number);
      if (i === undefined) return;
      setHover({ row: candles[i], prev: candles[i - 1], vals: Object.fromEntries(overlays.map((o) => [o.key, o.values[i]])) });
    });
    return () => chart.remove();
  }, [candles, intraday, height, levels, indicators, visibleBars]);

  const row = hover?.row || last;
  const prev = hover ? hover.prev : candles[candles.length - 2];
  const ch = row && prev ? (row.c / prev.c - 1) * 100 : null;
  return (
    <div className="relative">
      {row ? (
        <div className="pointer-events-none absolute left-0 top-0 z-10 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-ink-3">
          <span className="text-ink-2">{fmtTime(row.t, intraday)}</span>
          <span>O <span className="num text-ink">{fmt(row.o)}</span></span>
          <span>H <span className="num text-ink">{fmt(row.h)}</span></span>
          <span>L <span className="num text-ink">{fmt(row.l)}</span></span>
          <span>C <span className="num text-ink">{fmt(row.c)}</span></span>
          {ch !== null ? <span className={`num ${ch >= 0 ? "text-up" : "text-down"}`}>{ch >= 0 ? "+" : ""}{ch.toFixed(2)}%</span> : null}
          <span>Vol <span className="num text-ink">{compactVol(row.v)}</span></span>
          {hover ? Object.entries(hover.vals).map(([k, v]) => v === null ? null : (
            <span key={k} className="flex items-center gap-1"><span className="h-0.5 w-2.5 rounded" style={{ background: k === "VWAP" ? C.vwap : C.ema[Number(k.split(" ")[1])] }} />{k} <span className="num text-ink">{fmt(v)}</span></span>
          )) : null}
        </div>
      ) : null}
      <div ref={ref} style={{ height }} className="w-full pt-6" />
    </div>
  );
}

function compactVol(v: number) {
  if (v >= 1e7) return `${(v / 1e7).toFixed(2)}Cr`;
  if (v >= 1e5) return `${(v / 1e5).toFixed(2)}L`;
  if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K`;
  return String(Math.round(v));
}

type Pt = { t?: number; time?: string; value: number };
const toTime = (p: Pt) => (p.t !== undefined ? ((p.t + IST) as Time) : (p.time as Time));

/** Area chart for an index or NAV with a crosshair readout. Colour follows the period's direction unless fixed. */
export function AreaChart({ points, height = 320, color, intraday = false, format = (v: number) => fmt(v), header }: {
  points: Pt[]; height?: number; color?: string; intraday?: boolean; format?: (v: number) => string; header?: (hover: { value: number; label: string; change: number | null } | null) => ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<{ value: number; label: string; change: number | null } | null>(null);
  useEffect(() => {
    if (!ref.current || points.length < 2) return;
    const chart = baseChart(ref.current, height, { time: intraday, priceFormat: format });
    const first = points[0].value, lastV = points[points.length - 1].value;
    const col = color || (lastV >= first ? C.up : C.down);
    const s = chart.addSeries(AreaSeries, {
      lineColor: col, lineWidth: 2, topColor: `${col}2e`, bottomColor: `${col}00`, priceLineVisible: false, lastValueVisible: true,
      crosshairMarkerRadius: 4, crosshairMarkerBorderColor: C.card, crosshairMarkerBorderWidth: 2,
    });
    s.setData(points.map((p) => ({ time: toTime(p), value: p.value })));
    s.createPriceLine({ price: first, color: "rgba(146,154,170,0.35)", lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: false, title: "" });
    chart.timeScale().fitContent();
    chart.subscribeCrosshairMove((p) => {
      const d = p.time ? (p.seriesData.get(s) as { value?: number } | undefined) : undefined;
      if (!d || d.value === undefined) { setHover(null); return; }
      const label = typeof p.time === "number" ? fmtTime((p.time as number) - IST, intraday) : String(p.time);
      setHover({ value: d.value, label, change: first ? (d.value / first - 1) * 100 : null });
    });
    return () => chart.remove();
  }, [points, height, color, intraday, format]);
  return (
    <div>
      {header ? header(hover) : null}
      <div ref={ref} style={{ height }} className="w-full" />
    </div>
  );
}

/** Several series on one axis (e.g. growth of 100). Legend always shown; values on hover. */
export function LineCompare({ series, height = 300, format = (v: number) => fmt(v) }: {
  series: { name: string; color?: string; points: Pt[] }[]; height?: number; format?: (v: number) => string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [vals, setVals] = useState<Record<string, number> | null>(null);
  const [label, setLabel] = useState<string | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = baseChart(ref.current, height, { priceFormat: format });
    const made = series.map((s, i) => {
      const ls = chart.addSeries(LineSeries, { color: s.color || C.cat[i % C.cat.length], lineWidth: 2, priceLineVisible: false, lastValueVisible: true, crosshairMarkerBorderColor: C.card, crosshairMarkerBorderWidth: 2 });
      ls.setData(s.points.filter((p) => p.value !== null && p.value !== undefined).map((p) => ({ time: toTime(p), value: p.value })));
      return [s.name, ls] as const;
    });
    chart.timeScale().fitContent();
    chart.subscribeCrosshairMove((p) => {
      if (!p.time) { setVals(null); setLabel(null); return; }
      const v: Record<string, number> = {};
      for (const [name, ls] of made) {
        const d = p.seriesData.get(ls) as { value?: number } | undefined;
        if (d?.value !== undefined) v[name] = d.value;
      }
      setVals(v);
      setLabel(typeof p.time === "number" ? fmtTime((p.time as number) - IST, false) : String(p.time));
    });
    return () => chart.remove();
  }, [series, height, format]);
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-2">
        {series.map((s, i) => (
          <span key={s.name} className="flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-3.5 rounded" style={{ background: s.color || C.cat[i % C.cat.length] }} />
            {s.name}
            {vals?.[s.name] !== undefined ? <span className="num text-ink">{format(vals[s.name])}</span> : null}
          </span>
        ))}
        {label ? <span className="ml-auto text-ink-3">{label}</span> : null}
      </div>
      <div ref={ref} style={{ height }} className="w-full" />
    </div>
  );
}

/** Small trend line. Colour reflects direction over the window. */
export function Sparkline({ values, width = 96, height = 28, label }: { values: number[]; width?: number; height?: number; label?: string }) {
  if (!values || values.length < 2) return <div style={{ width, height }} />;
  const min = Math.min(...values), max = Math.max(...values);
  const sx = (i: number) => (i / (values.length - 1)) * (width - 2) + 1;
  const sy = (v: number) => height - 2 - ((v - min) / (max - min || 1)) * (height - 4);
  const d = values.map((v, i) => `${i ? "L" : "M"}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join("");
  const col = values[values.length - 1] >= values[0] ? C.up : C.down;
  const area = `${d}L${sx(values.length - 1).toFixed(1)},${height}L${sx(0).toFixed(1)},${height}Z`;
  const id = `sp${Math.abs(values.reduce((a, b) => a + b, 0) | 0)}${values.length}`;
  return (
    <svg width={width} height={height} role="img" aria-label={label ? `${label} trend` : "trend"} className="overflow-visible">
      <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor={col} stopOpacity="0.18" /><stop offset="100%" stopColor={col} stopOpacity="0" /></linearGradient></defs>
      <path d={area} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={col} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}

/** Diverging bars around zero (e.g. sector change). Value labels use text ink, not series colour. */
export function DivergingBars({ rows, unit = "%" }: { rows: { label: string; value: number | null; sub?: string }[]; unit?: string }) {
  const max = Math.max(0.01, ...rows.map((r) => Math.abs(r.value ?? 0)));
  return (
    <div className="space-y-2">
      {rows.map((r) => {
        const v = r.value ?? 0;
        const w = (Math.abs(v) / max) * 50;
        return (
          <div key={r.label} className="group grid grid-cols-[minmax(0,9rem)_1fr_3.75rem] items-center gap-3 text-xs" title={`${r.label}: ${v > 0 ? "+" : ""}${v.toFixed(2)}${unit}${r.sub ? ` · ${r.sub}` : ""}`}>
            <span className="truncate text-ink-2 group-hover:text-ink">{r.label}</span>
            <div className="relative h-3.5">
              <div className="absolute left-1/2 top-0 h-3.5 w-px bg-line-2" />
              <div className="absolute top-[3px] h-2 transition-all duration-500 group-hover:brightness-125"
                style={{ left: v >= 0 ? "50%" : `${50 - w}%`, width: `${Math.max(w, 0.6)}%`, background: v >= 0 ? C.up : C.down, borderRadius: v >= 0 ? "0 3px 3px 0" : "3px 0 0 3px" }} />
            </div>
            <span className="num text-right text-ink">{v > 0 ? "+" : ""}{v.toFixed(2)}{unit}</span>
          </div>
        );
      })}
    </div>
  );
}

/** Horizontal magnitude bars (single hue). */
export function HBars({ rows, max, unit = "%", color = C.accent, digits = 1 }: { rows: { label: ReactNode; value: number; key?: string }[]; max?: number; unit?: string; color?: string; digits?: number }) {
  const m = max ?? Math.max(0.01, ...rows.map((r) => r.value));
  return (
    <div className="space-y-2.5">
      {rows.map((r, i) => (
        <div key={r.key || i} className="grid grid-cols-[minmax(0,10rem)_1fr_3.5rem] items-center gap-3 text-xs">
          <span className="truncate text-ink-2">{r.label}</span>
          <div className="h-1.5 rounded-full bg-raised"><div className="h-1.5 rounded-full transition-all duration-500" style={{ width: `${(r.value / m) * 100}%`, background: color }} /></div>
          <span className="num text-right text-ink">{r.value.toFixed(digits)}{unit}</span>
        </div>
      ))}
    </div>
  );
}

/** Stacked composition bar with legend (fixed categorical order, 2px gaps). */
export function StackBar({ parts, colors }: { parts: { label: string; value: number }[]; colors?: Record<string, string> }) {
  // Five categorical hues in fixed order; anything beyond folds into "Other" rather than reusing a colour.
  const sorted = parts.filter((p) => p.value > 0.05).sort((a, b) => b.value - a.value);
  const shown = sorted.length > 5 ? [...sorted.slice(0, 4), { label: "Other", value: sorted.slice(4).reduce((a, b) => a + b.value, 0) }] : sorted;
  const total = shown.reduce((a, b) => a + b.value, 0) || 1;
  const col = (p: { label: string }, i: number) => colors?.[p.label] || (p.label === "Other" ? "#4b5366" : C.cat[i]);
  return (
    <div>
      <div className="flex h-2.5 w-full gap-[2px] overflow-hidden rounded-full">
        {shown.map((p, i) => <div key={p.label} title={`${p.label}: ${p.value.toFixed(1)}%`} style={{ width: `${(p.value / total) * 100}%`, background: col(p, i) }} className="transition-all duration-500 hover:brightness-125" />)}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-ink-2">
        {shown.map((p, i) => (
          <span key={p.label} className="flex items-center gap-1.5 capitalize">
            <span className="inline-block h-2 w-2 rounded-sm" style={{ background: col(p, i) }} />
            {p.label} <span className="num text-ink">{p.value.toFixed(1)}%</span>
          </span>
        ))}
      </div>
    </div>
  );
}

/** Where today's price sits in its day (or 52-week) range. */
export function RangeBar({ low, high, value, className = "" }: { low?: number | null; high?: number | null; value?: number | null; className?: string }) {
  if (low === null || low === undefined || high === null || high === undefined || value === null || value === undefined || high <= low) return <span className="text-ink-3">—</span>;
  const p = Math.min(100, Math.max(0, ((value - low) / (high - low)) * 100));
  return (
    <div className={`relative h-1 w-20 rounded-full bg-raised ${className}`} title={`Low ${fmt(low)} · High ${fmt(high)}`}>
      <div className="absolute -top-[3px] h-2.5 w-[3px] rounded-full bg-ink" style={{ left: `calc(${p}% - 1.5px)` }} />
    </div>
  );
}
