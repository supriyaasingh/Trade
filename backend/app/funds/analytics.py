"""Fund analytics. Every figure carries its formula and inputs so it can be explained and checked."""

from __future__ import annotations

import math
import statistics
from datetime import date, timedelta

from app.funds.models import FundHolding, NavPoint

PERIODS = [("1M", 30), ("3M", 91), ("6M", 182), ("1Y", 365), ("3Y", 1095), ("5Y", 1826)]


def _nav_on_or_before(nav: list[NavPoint], d: date) -> NavPoint | None:
    lo, hi, best = 0, len(nav) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        if nav[mid].d <= d:
            best, lo = nav[mid], mid + 1
        else:
            hi = mid - 1
    return best


def trailing_returns(nav: list[NavPoint]) -> list[dict]:
    """Absolute return up to 1 year, CAGR beyond (the Indian fund-factsheet convention)."""
    out = []
    if len(nav) < 2:
        return out
    end = nav[-1]
    for label, days in PERIODS:
        start = _nav_on_or_before(nav, end.d - timedelta(days=days))
        if start is None or (end.d - nav[0].d).days < days - 3:
            out.append({"period": label, "value": None, "kind": "cagr" if days >= 365 else "absolute",
                        "reason": f"NAV history covers {(end.d - nav[0].d).days} days, fewer than {days}."})
            continue
        years = (end.d - start.d).days / 365.25
        if days >= 365:
            v = ((end.nav / start.nav) ** (1 / years) - 1) * 100
            formula = f"CAGR = ({end.nav:.2f} / {start.nav:.2f})^(1 / {years:.2f}) - 1 = {v:.2f}%"
        else:
            v = (end.nav / start.nav - 1) * 100
            formula = f"Return = {end.nav:.2f} / {start.nav:.2f} - 1 = {v:.2f}%"
        out.append({"period": label, "value": round(v, 2), "kind": "cagr" if days >= 365 else "absolute",
                    "from": start.d.isoformat(), "to": end.d.isoformat(), "formula": formula})
    return out


def _daily_returns(nav: list[NavPoint]) -> list[float]:
    return [math.log(b.nav / a.nav) for a, b in zip(nav, nav[1:]) if a.nav > 0 and b.nav > 0]


def risk_metrics(nav: list[NavPoint], risk_free_pct: float) -> dict:
    out: dict = {"risk_free_rate_pct": risk_free_pct}
    if len(nav) < 60:
        out["reason"] = "Fewer than 60 NAV observations"
        return out
    last_year = [p for p in nav if p.d >= nav[-1].d - timedelta(days=365)]
    r = _daily_returns(last_year)
    vol = statistics.stdev(r) * math.sqrt(252) * 100 if len(r) > 2 else None
    out["volatility_1y_pct"] = None if vol is None else round(vol, 2)
    out["volatility_formula"] = "Annualised volatility = stdev(daily log returns, last 1Y) x sqrt(252)"
    # Max drawdown over the full history
    peak, peak_d, mdd, mdd_from, mdd_to = nav[0].nav, nav[0].d, 0.0, nav[0].d, nav[0].d
    for p in nav:
        if p.nav > peak:
            peak, peak_d = p.nav, p.d
        dd = p.nav / peak - 1
        if dd < mdd:
            mdd, mdd_from, mdd_to = dd, peak_d, p.d
    out["max_drawdown_pct"] = round(mdd * 100, 2)
    out["max_drawdown_window"] = {"peak": mdd_from.isoformat(), "trough": mdd_to.isoformat()}
    ret_1y = next((x for x in trailing_returns(nav) if x["period"] == "1Y"), None)
    if ret_1y and ret_1y["value"] is not None and vol:
        sharpe = (ret_1y["value"] - risk_free_pct) / vol
        out["sharpe_1y"] = round(sharpe, 2)
        if vol < 1.0:
            out["sharpe_note"] = "Volatility is below 1%, so the Sharpe ratio is not meaningful for comparison."
        out["sharpe_formula"] = f"Sharpe = (1Y return {ret_1y['value']:.2f}% - risk-free {risk_free_pct:.2f}%) / volatility {vol:.2f}% = {sharpe:.2f}"
        down = [x for x in r if x < 0]
        if len(down) > 2:
            dd_dev = math.sqrt(sum(x * x for x in down) / len(r)) * math.sqrt(252) * 100
            out["sortino_1y"] = round((ret_1y["value"] - risk_free_pct) / dd_dev, 2) if dd_dev else None
    # Rolling 1-year returns: how consistent has the fund been?
    rolls = []
    for p in nav:
        s = _nav_on_or_before(nav, p.d - timedelta(days=365))
        if s is not None and (p.d - s.d).days >= 360 and s.d >= nav[0].d:
            rolls.append((p.nav / s.nav - 1) * 100)
    if len(rolls) >= 20:
        out["rolling_1y"] = {"count": len(rolls), "min": round(min(rolls), 2), "median": round(statistics.median(rolls), 2),
                             "max": round(max(rolls), 2), "pct_positive": round(sum(x > 0 for x in rolls) / len(rolls) * 100, 1)}
    return out


def calendar_returns(nav: list[NavPoint]) -> list[dict]:
    out, by_year = [], {}
    for p in nav:
        by_year.setdefault(p.d.year, []).append(p)
    years = sorted(by_year)
    for i, y in enumerate(years):
        pts = by_year[y]
        start = by_year[years[i - 1]][-1] if i > 0 else pts[0]
        partial = i == 0 or y == years[-1]
        out.append({"year": y, "return_pct": round((pts[-1].nav / start.nav - 1) * 100, 2), "partial": partial})
    return out


def allocation(holdings: list[FundHolding], cap_lookup: dict[str, str] | None = None) -> dict:
    cap_lookup = cap_lookup or {}
    by_class: dict[str, float] = {}
    by_sector: dict[str, float] = {}
    by_cap: dict[str, float] = {}
    by_rating: dict[str, float] = {}
    for h in holdings:
        by_class[h.asset_class] = by_class.get(h.asset_class, 0) + h.weight_pct
        if h.asset_class == "equity":
            by_sector[h.sector or "Unclassified"] = by_sector.get(h.sector or "Unclassified", 0) + h.weight_pct
            tier = cap_lookup.get(h.symbol or "", "unclassified")
            by_cap[tier] = by_cap.get(tier, 0) + h.weight_pct
        elif h.asset_class == "debt" and h.rating:
            by_rating[h.rating] = by_rating.get(h.rating, 0) + h.weight_pct
    eq = [h for h in holdings if h.asset_class == "equity"]
    total = sum(h.weight_pct for h in holdings)

    def rows(d):
        return [{"label": k, "weight_pct": round(v, 2)} for k, v in sorted(d.items(), key=lambda kv: -kv[1])]

    return {
        "asset_classes": rows(by_class), "sectors": rows(by_sector), "market_cap": rows(by_cap), "credit_ratings": rows(by_rating),
        "equity_pct": round(by_class.get("equity", 0), 2), "debt_pct": round(by_class.get("debt", 0), 2),
        "cash_pct": round(by_class.get("cash", 0), 2), "other_pct": round(by_class.get("other", 0), 2),
        "holdings_count": len(holdings), "equity_holdings_count": len(eq),
        "top10_pct": round(sum(h.weight_pct for h in sorted(holdings, key=lambda x: -x.weight_pct)[:10]), 2),
        "weights_total_pct": round(total, 2),
    }


def overlap(a: list[FundHolding], b: list[FundHolding]) -> dict:
    """Portfolio overlap = sum over common stocks of min(weight in A, weight in B)."""
    def key(h: FundHolding):
        return h.isin or h.symbol or h.name.lower()

    wa = {key(h): h for h in a if h.asset_class == "equity"}
    wb = {key(h): h for h in b if h.asset_class == "equity"}
    common = []
    for k in wa.keys() & wb.keys():
        common.append({"name": wa[k].name, "symbol": wa[k].symbol, "weight_a": wa[k].weight_pct, "weight_b": wb[k].weight_pct,
                       "overlap": min(wa[k].weight_pct, wb[k].weight_pct)})
    common.sort(key=lambda x: -x["overlap"])
    return {"overlap_pct": round(sum(x["overlap"] for x in common), 2), "common_count": len(common), "common": common,
            "formula": "Overlap = sum over shared stocks of min(weight in fund A, weight in fund B)"}


def look_through(items: list[tuple[str, float, list[FundHolding]]]) -> dict:
    """Combined exposure of several fund investments: (name, amount in Rs, holdings)."""
    total = sum(amt for _, amt, _ in items)
    if total <= 0:
        return {"total": 0, "asset_classes": [], "sectors": [], "stocks": []}
    cls: dict[str, float] = {}
    sec: dict[str, float] = {}
    stocks: dict[str, dict] = {}
    for _, amt, hs in items:
        share = amt / total
        for h in hs:
            w = h.weight_pct * share
            cls[h.asset_class] = cls.get(h.asset_class, 0) + w
            if h.asset_class == "equity":
                sec[h.sector or "Unclassified"] = sec.get(h.sector or "Unclassified", 0) + w
                k = h.symbol or h.isin or h.name
                st = stocks.setdefault(k, {"name": h.name, "symbol": h.symbol, "weight_pct": 0.0, "amount": 0.0, "funds": 0})
                st["weight_pct"] += w
                st["amount"] += amt * h.weight_pct / 100
                st["funds"] += 1

    def rows(d):
        return [{"label": k, "weight_pct": round(v, 2)} for k, v in sorted(d.items(), key=lambda kv: -kv[1])]

    top = sorted(stocks.values(), key=lambda x: -x["weight_pct"])[:20]
    for t in top:
        t["weight_pct"] = round(t["weight_pct"], 2)
        t["amount"] = round(t["amount"], 0)
    return {"total": total, "asset_classes": rows(cls), "sectors": rows(sec)[:12], "stocks": top,
            "equity_pct": round(cls.get("equity", 0), 2), "debt_pct": round(cls.get("debt", 0), 2),
            "note": "Look-through uses each fund's latest portfolio disclosure weighted by the amount invested."}
