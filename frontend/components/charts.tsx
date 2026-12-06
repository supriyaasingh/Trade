"use client";
import { useEffect, useRef, useState } from "react";
import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  IChartApi,
  LineSeries,
  Time,
  createChart,
} from "lightweight-charts";

// Validated dark-mode reference palette
export const C = {
  surface: "#18191d",
  grid: "#23252b",
  text: "#a3a4ab",
  up: "#0aac23",
  down: "#dc3c3d",
  s1: "#338ced", // series 1 blue
  s2: "#e76624", // series 2 orange
  s3: "#00a888", // series 3 aqua
  violet: "#9887ef",
  cat: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
};
const IST = 19800; // lightweight-charts renders timestamps as UTC; shift so axes read in IST

function baseChart(el: HTMLElement, height: number): IChartApi {
  return createChart(el, {
    height,
    autoSize: true,
    layout: { background: { type: ColorType.Solid, color: C.surface }, textColor: C.text, fontSize: 11, attributionLogo: false },
    grid: { vertLines: { color: C.grid }, horzLines: { color: C.grid } },
    rightPriceScale: { borderColor: "#2a2c33" },
    timeScale: { borderColor: "#2a2c33" },
    crosshair: { mode: CrosshairMode.Normal },
  });
}

function emaSeries(closes: number[], n: number) {
  const k = 2 / (n + 1);
  const out: (number | null)[] = [];
  let prev: number | null = null;
  closes.forEach((c, i) => {
    if (i < n - 1) return out.push(null);
    if (prev === null) prev = closes.slice(0, n).reduce((a, b) => a + b, 0) / n;
    else prev = c * k + prev * (1 - k);
    out.push(prev);
  });
  return out;
}

export type CandleRow = { t: number; o: number; h: number; l: number; c: number; v: number };

/** Candlestick + volume with EMA overlays (daily: 20/50/200, intraday: 9/21 + VWAP). */
export function PriceChart({ candles, intraday, height = 380, levels }: { candles: CandleRow[]; intraday?: boolean; height?: number; levels?: { price: number; label: string; color: string }[] }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current || !candles.length) return;
    const chart = baseChart(ref.current, height);
    chart.applyOptions({ timeScale: { timeVisible: !!intraday, secondsVisible: false } });
    const shift = IST;
    const t = (x: number) => (x + shift) as Time;
    const cs = chart.addSeries(CandlestickSeries, {
      upColor: C.up, downColor: C.down, borderUpColor: C.up, borderDownColor: C.down, wickUpColor: C.up, wickDownColor: C.down,
    });
    cs.setData(candles.map((x) => ({ time: t(x.t), open: x.o, high: x.h, low: x.l, close: x.c })));
    const vol = chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    vol.setData(candles.map((x) => ({ time: t(x.t), value: x.v, color: x.c >= x.o ? "rgba(10,172,35,0.35)" : "rgba(220,60,61,0.35)" })));
    const closes = candles.map((x) => x.c);
    const emas = intraday ? [[9, C.s1], [21, C.s2]] : [[20, C.s1], [50, C.s2], [200, C.violet]];
    for (const [n, color] of emas as [number, string][]) {
      const e = emaSeries(closes, n);
      const ls = chart.addSeries(LineSeries, { color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, title: `EMA ${n}` });
      ls.setData(candles.flatMap((x, i) => (e[i] === null ? [] : [{ time: t(x.t), value: e[i] as number }])));
    }
    if (intraday) {
      let pv = 0, vv = 0;
      const vw = candles.map((x) => { pv += ((x.h + x.l + x.c) / 3) * x.v; vv += x.v; return { time: t(x.t), value: pv / vv }; });
      chart.addSeries(LineSeries, { color: C.s3, lineWidth: 2, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, title: "VWAP" }).setData(vw);
    }
    for (const lv of levels || []) cs.createPriceLine({ price: lv.price, color: lv.color, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: lv.label });
    if (!intraday) chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, candles.length - 180), to: candles.length + 3 });
    else chart.timeScale().fitContent();
    return () => chart.remove();
  }, [candles, intraday, height, levels]);
  return <div ref={ref} style={{ height }} className="w-full overflow-hidden rounded-lg" />;
}

/** Two-line comparison (e.g. strategy vs benchmark) on one shared axis, with a legend. */
export function LineCompare({ series, height = 260 }: { series: { name: string; color: string; points: { time: string; value: number }[] }[]; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = baseChart(ref.current, height);
    chart.applyOptions({ localization: { priceFormatter: (p: number) => `₹${Math.round(p).toLocaleString("en-IN")}` } });
    for (const s of series) {
      const ls = chart.addSeries(LineSeries, { color: s.color, lineWidth: 2, priceLineVisible: false, title: s.name });
      ls.setData(s.points.filter((p) => p.value !== null && p.value !== undefined).map((p) => ({ time: p.time as Time, value: p.value })));
    }
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [series, height]);
  return (
    <div>
      <div className="mb-2 flex gap-4 text-xs text-ink-2">
        {series.map((s) => (
          <span key={s.name} className="flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4 rounded" style={{ background: s.color }} />
            {s.name}
          </span>
        ))}
      </div>
      <div ref={ref} style={{ height }} className="w-full overflow-hidden rounded-lg" />
    </div>
  );
}

/** Single-series sparkline with a hover readout. Colour reflects direction over the window. */
export function Sparkline({ values, width = 120, height = 36, label }: { values: number[]; width?: number; height?: number; label?: string }) {
  const [hover, setHover] = useState<number | null>(null);
  if (values.length < 2) return null;
  const min = Math.min(...values), max = Math.max(...values);
  const sx = (i: number) => (i / (values.length - 1)) * (width - 4) + 2;
  const sy = (v: number) => height - 3 - ((v - min) / (max - min || 1)) * (height - 6);
  const d = values.map((v, i) => `${i ? "L" : "M"}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join("");
  const color = values[values.length - 1] >= values[0] ? C.up : C.down;
  return (
    <div className="relative" style={{ width, height }}>
      <svg
        width={width} height={height} role="img" aria-label={label ? `${label} trend` : "trend"}
        onMouseMove={(e) => {
          const r = (e.currentTarget as SVGElement).getBoundingClientRect();
          setHover(Math.round(((e.clientX - r.left - 2) / (width - 4)) * (values.length - 1)));
        }}
        onMouseLeave={() => setHover(null)}
      >
        <path d={d} fill="none" stroke={color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {hover !== null && hover >= 0 && hover < values.length ? (
          <>
            <line x1={sx(hover)} x2={sx(hover)} y1={0} y2={height} stroke="#6e7079" strokeWidth={1} />
            <circle cx={sx(hover)} cy={sy(values[hover])} r={4} fill={color} stroke={C.surface} strokeWidth={2} />
          </>
        ) : null}
      </svg>
      {hover !== null && hover >= 0 && hover < values.length ? (
        <div className="pointer-events-none absolute -top-7 left-1/2 -translate-x-1/2 rounded border border-line bg-bg px-1.5 py-0.5 text-[10px] whitespace-nowrap text-ink num">
          {values[hover].toLocaleString("en-IN", { maximumFractionDigits: 2 })} · {values.length - 1 - hover}d ago
        </div>
      ) : null}
    </div>
  );
}

/** Diverging horizontal bars around zero (e.g. sector change). Value labels in text ink. */
export function DivergingBars({ rows, unit = "%" }: { rows: { label: string; value: number | null; sub?: string }[]; unit?: string }) {
  const max = Math.max(0.01, ...rows.map((r) => Math.abs(r.value ?? 0)));
  return (
    <div className="space-y-1.5">
      {rows.map((r) => {
        const v = r.value ?? 0;
        const w = (Math.abs(v) / max) * 50;
        return (
          <div key={r.label} className="group grid grid-cols-[minmax(0,8.5rem)_1fr_4rem] items-center gap-3 text-xs" title={`${r.label}: ${v > 0 ? "+" : ""}${v.toFixed(2)}${unit}${r.sub ? ` · ${r.sub}` : ""}`}>
            <span className="truncate text-ink-2 group-hover:text-ink">{r.label}</span>
            <div className="relative h-4">
              <div className="absolute left-1/2 top-0 h-4 w-px bg-line" />
              <div
                className="absolute top-0.5 h-3 transition-all group-hover:brightness-125"
                style={{
                  left: v >= 0 ? "50%" : `${50 - w}%`, width: `${Math.max(w, 0.5)}%`,
                  background: v >= 0 ? C.up : C.down,
                  borderRadius: v >= 0 ? "0 4px 4px 0" : "4px 0 0 4px",
                }}
              />
            </div>
            <span className="num text-right text-ink">{v > 0 ? "+" : ""}{v.toFixed(2)}{unit}</span>
          </div>
        );
      })}
    </div>
  );
}

/** Stacked allocation bar (categorical, fixed slot order, 2px surface gaps) with legend. */
export function AllocationBar({ parts }: { parts: { label: string; value: number }[] }) {
  const shown = parts.slice(0, 7);
  const other = parts.slice(7).reduce((a, b) => a + b.value, 0);
  const all = other > 0 ? [...shown, { label: "Other", value: other }] : shown;
  return (
    <div>
      <div className="flex h-3 w-full gap-[2px] overflow-hidden rounded">
        {all.map((p, i) => (
          <div key={p.label} title={`${p.label}: ${p.value.toFixed(1)}%`} style={{ width: `${p.value}%`, background: p.label === "Other" ? "#6e7079" : C.cat[i] }} className="hover:brightness-125" />
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2">
        {all.map((p, i) => (
          <span key={p.label} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: p.label === "Other" ? "#6e7079" : C.cat[i] }} />
            {p.label} <span className="num text-ink">{p.value.toFixed(1)}%</span>
          </span>
        ))}
      </div>
    </div>
  );
}
