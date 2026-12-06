"""Dashboard-level services: market overview, comparison, and per-stock worked formula examples."""

from __future__ import annotations

from datetime import date, timedelta

from app.analytics import formulas as F
from app.analytics import indicators as ind
from app.analytics.snapshot import Snapshot, SnapshotService
from app.data.providers.base import MarketDataProvider
from app.engines.horizons import ENGINES, EngineContext, fundamental_score, risk_score, valuation_score
from app.engines.scoring import scale
from app.scanners.scanners import ScanFilters, run_scanner


def market_overview(p: MarketDataProvider, snaps: SnapshotService, ctx: EngineContext) -> dict:
    indices, imeta = p.indices()
    breadth, bmeta = p.breadth()
    all_s = snaps.all()
    nifty, _ = p.index_daily("NIFTY 50")
    nc = [c.c for c in nifty]
    trend = None
    if len(nc) > 60:
        e50 = ind.last(ind.ema(nc, 50))
        r20 = (nc[-1] / nc[-21] - 1) * 100
        trend = {"above_ema50": nc[-1] > e50, "return_20d": round(r20, 2), "ema50": round(e50, 2)}
    comps = []
    if breadth:
        tot = breadth.advancers + breadth.decliners
        ratio = breadth.advancers / tot if tot else 0.5
        comps.append(("Advancers vs decliners", scale(ratio, 0.3, 0.7), f"{breadth.advancers} up / {breadth.decliners} down", 0.4))
        comps.append(("Stocks above 50-day EMA", scale(breadth.pct_above_ema50, 25, 75), f"{breadth.pct_above_ema50:.0f}%", 0.3))
    if trend:
        tscore = (50 if trend["above_ema50"] else 20) + scale(trend["return_20d"], -5, 5) * 0.5
        comps.append(("NIFTY 50 trend", min(100, tscore), f"{'Above' if trend['above_ema50'] else 'Below'} 50-day EMA, {trend['return_20d']:+.1f}% in 20 sessions", 0.3))
    score = sum(c[1] * c[3] for c in comps) / sum(c[3] for c in comps) if comps else None
    label = (None if score is None else "Strongly positive" if score >= 75 else "Positive" if score >= 60 else
             "Neutral" if score >= 40 else "Cautious" if score >= 25 else "Bearish")
    sectors = sorted(
        [{"sector": k, **{kk: (None if vv is None else round(vv, 2)) for kk, vv in v.items()}} for k, v in snaps.sector_stats.items()],
        key=lambda x: -(x.get("avg_change_pct") or -99),
    )
    unusual = run_scanner("unusual-buying", all_s, ScanFilters(limit=5, min_score=55))
    breakouts = run_scanner("breakouts", all_s, ScanFilters(limit=5, min_score=50))
    undervalued = []
    for s in all_s:
        v, f, r = valuation_score(s), fundamental_score(s), risk_score(s)
        if v.score is None or f.score is None or f.score < 55 or (r.score or 0) >= 60:
            continue
        undervalued.append({
            "symbol": s.symbol, "name": s.company.name, "sector": s.company.sector, "price": s.get("price"),
            "change_pct": s.get("change_pct"), "valuation_score": round(v.score, 1), "fundamental_score": round(f.score, 1),
            "score": round(0.6 * v.score + 0.4 * f.score, 1),
            "reasons": [f"P/E {s.get('pe'):.1f}x vs sector {s.get('sector_median_pe'):.1f}x" if s.get("pe") and s.get("sector_median_pe") else "P/E not meaningful",
                        f"ROE {s.get('roe'):.1f}%" if s.get("roe") is not None else "ROE n/a"],
        })
    undervalued.sort(key=lambda x: -x["score"])
    today = ctx.today or date.today()
    events, emeta = p.events()
    upcoming = [e.model_dump(mode="json") for e in events if today <= e.date <= today + timedelta(days=45)][:12]
    anns, ameta = p.announcements()
    return {
        "indices": [i.model_dump() for i in indices],
        "indices_meta": imeta.model_dump(mode="json"),
        "breadth": breadth.model_dump() if breadth else None,
        "breadth_meta": bmeta.model_dump(mode="json"),
        "sentiment": {
            "score": None if score is None else round(score, 1), "label": label,
            "components": [{"name": c[0], "score": round(c[1], 1), "detail": c[2], "weight": c[3]} for c in comps],
            "method": "Weighted blend of breadth (40%), share of stocks above their 50-day EMA (30%) and the NIFTY 50 trend (30%). It describes conditions, not the future.",
        },
        "sectors": sectors,
        "unusual_buying": unusual,
        "breakouts": breakouts,
        "undervalued": undervalued[:5],
        "events": upcoming,
        "events_meta": emeta.model_dump(mode="json"),
        "announcements": [a.model_dump(mode="json") for a in anns[:8]],
        "announcements_meta": ameta.model_dump(mode="json"),
    }


COMPARE_METRICS = [
    ("pe", "P/E", "lower", "pe"), ("peg", "PEG", "lower", "peg"), ("ev_ebit", "EV/EBIT", "lower", "ev_ebit"),
    ("revenue_cagr_3y", "Revenue CAGR 3y (%)", "higher", "cagr"), ("profit_cagr_3y", "Profit CAGR 3y (%)", "higher", "cagr"),
    ("q_profit_yoy", "Qtr profit YoY (%)", "higher", "yoy"), ("roe", "ROE (%)", "higher", "roe"), ("roce", "ROCE (%)", "higher", "roce"),
    ("de", "Debt / equity", "lower", "de"), ("fcf_margin", "FCF margin (%)", "higher", "fcf"),
    ("ocf_to_net_profit", "Cash conversion (x)", "higher", "cash_conversion"),
    ("rs_nifty_63", "Rel. strength 63d (pp)", "higher", "relative_strength"), ("vol_ann", "Volatility (%)", "lower", "volatility"),
    ("sector_return_21d", "Sector return 21d (%)", "higher", "sector_momentum"),
]


def compare(snaps: list[Snapshot], ctx: EngineContext) -> dict:
    rows = []
    wins = {s.symbol: 0 for s in snaps}
    for key, label, better, learn in COMPARE_METRICS:
        vals = {s.symbol: s.get(key) for s in snaps}
        have = {k: v for k, v in vals.items() if v is not None}
        best = None
        if len(have) >= 2:
            best = (min if better == "lower" else max)(have, key=have.get)
            wins[best] += 1
        rows.append({"key": key, "label": label, "better": better, "learn_key": learn,
                     "values": {k: (None if v is None else round(v, 2)) for k, v in vals.items()}, "best": best})
    scores = {}
    for s in snaps:
        scores[s.symbol] = {h: round(fn(s, ctx)["score"].score or 0, 1) for h, fn in ENGINES.items()}
        scores[s.symbol]["risk"] = round(risk_score(s).score or 0, 1)
    narrative = []
    for h in ("long", "medium", "swing", "intraday"):
        best = max(scores, key=lambda k: scores[k][h])
        narrative.append(f"{h.title()} horizon: {best} scores highest ({scores[best][h]:.0f}/100).")
    leader = max(wins, key=wins.get)
    lowest_risk = min(scores, key=lambda k: scores[k]["risk"])
    summary = (f"{leader} wins the most head-to-head metrics ({wins[leader]} of {len(COMPARE_METRICS)}). "
               f"{lowest_risk} has the lowest measured risk. 'Stronger' depends on your horizon: see the per-horizon scores.")
    return {
        "symbols": [s.symbol for s in snaps],
        "companies": [{"symbol": s.symbol, "name": s.company.name, "sector": s.company.sector, "cap_tier": s.company.cap_tier,
                       "price": s.get("price"), "market_cap_cr": s.get("market_cap_cr")} for s in snaps],
        "metrics": rows, "wins": wins, "scores": scores, "summary": summary, "narrative": narrative,
        "data_status": sorted({s.quote_meta.status.value for s in snaps}),
    }


def formulas_for(s: Snapshot) -> list[dict]:
    """Every formula worked through with this stock's actual numbers."""
    out = []
    a = s.annual
    q = s.quote
    if q:
        out.append(F.order_book_imbalance(q.buy_qty, q.sell_qty))
    if len(a) >= 6:
        out.append(F.cagr(a[-6].revenue, a[-1].revenue, 5, "Revenue"))
        out.append(F.cagr(a[-6].net_profit, a[-1].net_profit, 5, "Net Profit"))
    if len(a) >= 2:
        out.append(F.roe(a[-1].net_profit, a[-2].equity, a[-1].equity))
        r = F.roce(a[-1].ebit, a[-2].capital_employed, a[-1].capital_employed)
        if s.is_lender:
            r.caveat = "ROCE is not meaningful for lenders; shown only to illustrate the formula."
        out.append(r)
        d = F.debt_to_equity(a[-1].total_debt, a[-1].equity)
        if s.is_lender:
            d.caveat = "High D/E is normal for banks and NBFCs because borrowing is their business model."
        out.append(d)
        out.append(F.free_cash_flow(a[-1].operating_cash_flow, a[-1].capex))
    price, eps = s.get("price"), s.get("ttm_eps")
    if price and eps is not None:
        pe = F.pe_ratio(price, eps)
        out.append(pe)
        out.append(F.peg_ratio(pe.value, s.get("profit_cagr_3y")))
    atr = s.get("atr_d")
    if price and atr:
        out.append(F.risk_reward(price, price - 2 * atr, price + 4 * atr))
        out[-1].caveat = "Example only: stop at 2x ATR below and target at 4x ATR above the current price."
    return [f.to_dict() for f in out]
