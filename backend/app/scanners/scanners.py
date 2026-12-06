"""Stock discovery scanners.

Every result explains itself: the signals that triggered it, the reasons it ranks where it
does, and the cautions that argue against it. No scanner equates a low share price, a high order
count or a large imbalance with a good investment.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field

from app.analytics import formulas as F
from app.analytics.snapshot import Snapshot
from app.engines import metrics_lib as M
from app.engines.scoring import Component, Metric, band, combine, fmt, metric, scale


@dataclass
class ScanFilters:
    sectors: list[str] = field(default_factory=list)
    cap_tiers: list[str] = field(default_factory=list)
    index: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    min_traded_value_cr: float | None = None
    min_volume: float | None = None
    min_score: float = 0.0
    limit: int = 50

    def accept(self, s: Snapshot) -> bool:
        p = s.get("price")
        if self.sectors and s.company.sector not in self.sectors:
            return False
        if self.cap_tiers and s.company.cap_tier not in self.cap_tiers:
            return False
        if self.index and self.index not in s.company.indices:
            return False
        if self.min_price is not None and (p is None or p < self.min_price):
            return False
        if self.max_price is not None and (p is None or p > self.max_price):
            return False
        if self.min_traded_value_cr is not None and (s.get("median_traded_value_cr") or 0) < self.min_traded_value_cr:
            return False
        if self.min_volume is not None and (s.get("volume") or 0) < self.min_volume:
            return False
        return True


def _row(s: Snapshot, score: float | None, signals: list[dict], reasons: list[str], cautions: list[str], extra: dict | None = None,
         breakdown=None) -> dict:
    return {
        "symbol": s.symbol,
        "name": s.company.name,
        "sector": s.company.sector,
        "cap_tier": s.company.cap_tier,
        "price": s.get("price"),
        "change_pct": s.get("change_pct"),
        "market_cap_cr": s.get("market_cap_cr"),
        "score": None if score is None else round(score, 1),
        "signals": signals,
        "reasons": reasons,
        "cautions": cautions,
        "data_status": s.quote_meta.status.value,
        "as_of": s.quote_meta.as_of.isoformat() if s.quote_meta.as_of else None,
        "breakdown": breakdown.to_dict() if breakdown else None,
        **(extra or {}),
    }


def _sig(label: str, value, display: str, learn_key: str) -> dict:
    return {"label": label, "value": value, "display": display, "learn_key": learn_key}


# ============================================================ A. order-book anomalies
def detect_order_book_anomalies(s: Snapshot) -> list[dict]:
    """Heuristics for spoofing-like behaviour and temporary liquidity. They flag PATTERNS that
    deserve caution; they cannot prove intent, and exchange surveillance has far richer data."""
    book = s.book
    if len(book) < 6:
        return []
    out = []
    bids = [b.bid_qty_top5 for b in book]
    traded = [b.traded_qty_since_last for b in book]
    med_bid = statistics.median(bids)
    med_traded = statistics.median(traded) or 1
    for i in range(1, len(book) - 1):
        if bids[i] >= 4 * med_bid and bids[i + 1] <= bids[i] * 0.3 and traded[i + 1] < 0.6 * med_traded:
            out.append({
                "type": "vanishing_bid",
                "time": book[i].t.isoformat(),
                "detail": (f"Top-5 bid quantity jumped to {F.inr(bids[i])} ({bids[i] / med_bid:.1f}x normal) and then fell "
                           f"to {F.inr(bids[i + 1])} with little trading in between: a spoofing-like pattern (large orders "
                           "placed and cancelled without being filled)."),
            })
    tb = [b.total_buy_qty for b in book]
    mean_tb = statistics.mean(tb)
    if mean_tb and statistics.pstdev(tb) / mean_tb > 0.35:
        out.append({
            "type": "unstable_depth",
            "time": None,
            "detail": "Total pending buy quantity swung widely through the session: displayed liquidity may be temporary.",
        })
    return out


def unusual_buying(s: Snapshot) -> dict:
    q = s.quote
    obi = s.get("obi")
    chg, atrp = s.get("change_pct"), s.get("atr_pct")
    stability = None if chg is None or not atrp else abs(chg) / atrp
    comps = [
        Component("obi", "Order book imbalance", 20, [
            metric("obi", "OBI", obi, lambda x: scale(x, 0.0, 0.5), "Buy quantity dominates (OBI {v:+.2f}).",
                   "No buy-side dominance (OBI {v:+.2f}).", fmt(obi, "", 2), "obi"),
            metric("buy_qty_to_traded_qty", "Pending buy qty / traded qty", s.get("buy_qty_to_traded_qty"),
                   lambda x: scale(x, 0.05, 0.4), "Pending buy quantity equals {v:.0%} of today's traded quantity.",
                   "Pending buy quantity equals {v:.0%} of today's traded quantity.", fmt(s.get("buy_qty_to_traded_qty"), "x", 2), "order_quantity"),
        ]),
        Component("volume", "Volume", 20, [
            metric("rvol", "Relative volume", s.get("rvol"), lambda x: scale(x, 0.8, 2.5),
                   "Volume is {v:.1f}x normal.", "Volume is {v:.1f}x normal.", fmt(s.get("rvol"), "x", 2), "relative_volume"),
            M.volume_trend(s),
        ]),
        Component("delivery", "Delivery", 20, [M.delivery_trend(s)]),
        Component("stability", "Price stability despite demand", 10, [
            metric("stability", "Move vs typical range", stability, lambda x: scale(x, 1.2, 0.2),
                   "Price moved only {v:.2f}x its typical daily range: demand is being absorbed without a spike.",
                   "Price moved {v:.2f}x its typical range: much of the move may already have happened.", fmt(stability, "x", 2), "atr"),
        ]),
        Component("institutional", "Institutional activity", 15, [M.institutional_change(s)]),
        Component("accumulation", "Accumulation indicators", 15, [M.accumulation(s)]),
    ]
    r = combine("unusual_buying", comps)
    anomalies = detect_order_book_anomalies(s)
    cautions = [a["detail"] for a in anomalies]
    score = r.score
    if anomalies and score is not None:
        score = max(0.0, score - 20)
    abo, aso = s.get("avg_buy_order_size"), s.get("avg_sell_order_size")
    if abo and aso and abo < 0.25 * aso:
        cautions.append(f"Many small buy orders (average {abo:,.0f} shares vs {aso:,.0f} on the sell side): order COUNT is high, "
                        "but this looks retail-driven rather than institutional.")
    if (s.get("delivery_pct") or 100) < 25:
        cautions.append(f"Delivery is only {s.get('delivery_pct'):.0f}%: most volume is intraday speculation, not investors taking delivery.")
    if chg is not None and chg > 6:
        cautions.append(f"Already up {chg:.1f}% today: chasing extended moves is risky.")
    cautions.append("Order book imbalance shows pending intent, not completed buying; orders can be cancelled at any time.")
    signals = []
    if q:
        signals = [
            _sig("Buy quantity (pending)", q.buy_qty, F.inr(q.buy_qty), "order_quantity"),
            _sig("Sell quantity (pending)", q.sell_qty, F.inr(q.sell_qty), "order_quantity"),
            _sig("Buy orders (count)", q.buy_orders, F.inr(q.buy_orders), "order_count"),
            _sig("Sell orders (count)", q.sell_orders, F.inr(q.sell_orders), "order_count"),
            _sig("Traded quantity", q.volume, F.inr(q.volume), "traded_quantity"),
            _sig("Traded value", q.traded_value, f"Rs {q.traded_value / 1e7:,.2f} cr", "traded_value"),
            _sig("OBI", obi, fmt(obi, "", 4), "obi"),
            _sig("Delivery % (5d)", s.get("delivery_pct_5d"), fmt(s.get("delivery_pct_5d"), "%"), "delivery"),
        ]
    obi_formula = F.order_book_imbalance(q.buy_qty, q.sell_qty).to_dict() if q else None
    return _row(s, score, signals, r.strengths or ["No strong accumulation signal."], cautions,
                {"anomalies": anomalies, "obi_formula": obi_formula}, r)


# ============================================================ B. low price, high potential
def low_price_high_potential(s: Snapshot) -> dict:
    comps = [
        Component("valuation", "Valuation", 30, [M.pe_vs_sector(s), M.peg(s), M.ev_ebit(s), M.fcf_yield(s)]),
        Component("growth", "Growth", 25, [M.revenue_cagr_3y(s), M.q_revenue_yoy(s), M.profit_cagr_3y(s)]),
        Component("margins", "Improving margins", 15, [M.q_margin_trend(s), M.margin_trend_3y(s)]),
        Component("health", "Debt and cash flow", 20, [M.debt_to_equity(s), M.cash_conversion(s), M.fcf_years(s)]),
        Component("institutional", "Institutional interest", 10, [M.institutional_change(s)]),
    ]
    r = combine("low_price_high_potential", comps)
    cautions = ["A low share price says nothing about value: a Rs 50 share can be expensive and a Rs 5,000 share cheap. "
                "Judge by market cap, earnings and cash flow."]
    if (s.get("pledge_pct") or 0) > 10:
        cautions.append(f"Promoter pledge of {s.get('pledge_pct'):.0f}%.")
    cautions += [f"Governance flag: {f}" for f in s.qual.governance_flags]
    if (s.get("ocf_to_net_profit") or 1) < 0.6:
        cautions.append("Low cash conversion: cheap on earnings, but the earnings are not turning into cash (a classic value trap).")
    if (s.get("q_profit_yoy") or 0) < 0:
        cautions.append("Profits are falling: a low P/E may reflect a shrinking business.")
    signals = [
        _sig("Market cap", s.get("market_cap_cr"), fmt(s.get("market_cap_cr"), " cr", 0, "Rs "), "market_cap"),
        _sig("Enterprise value", s.get("ev_cr"), fmt(s.get("ev_cr"), " cr", 0, "Rs "), "enterprise_value"),
        _sig("Shares outstanding", s.get("shares_outstanding"), fmt((s.get("shares_outstanding") or 0) / 1e7, " cr", 2), "shares_outstanding"),
        _sig("P/E", s.get("pe"), fmt(s.get("pe"), "x"), "pe"),
        _sig("EV/EBIT", s.get("ev_ebit"), fmt(s.get("ev_ebit"), "x"), "ev_ebit"),
        _sig("PEG", s.get("peg"), fmt(s.get("peg"), "", 2), "peg"),
        _sig("Revenue CAGR 3y", s.get("revenue_cagr_3y"), fmt(s.get("revenue_cagr_3y"), "%"), "cagr"),
        _sig("Debt/Equity", s.get("de"), fmt(s.get("de"), "", 2), "de"),
    ]
    return _row(s, r.score, signals, r.strengths or ["Fundamentals are not strong enough to stand out."], cautions, None, r)


# ============================================================ C. future NIFTY candidates
def future_nifty(s: Snapshot, universe: list[Snapshot]) -> dict | None:
    if "NIFTY 50" in s.company.indices:
        return None
    members = [u for u in universe if "NIFTY 50" in u.company.indices and u.get("free_float_mcap_cr")]
    if not members:
        return None
    # Approximates NSE's replacement rule: a non-member is typically eligible only when its free-float
    # market cap is at least 1.5x that of the smallest current constituent.
    threshold = 1.5 * min(u.get("free_float_mcap_cr") for u in members)
    liq_threshold = min(u.get("median_traded_value_cr") or 0 for u in members)
    ff = s.get("free_float_mcap_cr") or 0
    ratio = ff / threshold if threshold else None
    g = s.get("profit_cagr_3y") or s.get("revenue_cagr_3y")
    years = None
    if ratio and ratio < 1 and g and g > 0:
        years = math.log(1 / ratio) / math.log(1 + g / 100)
    peers = sorted([u for u in universe if u.company.sector == s.company.sector], key=lambda u: -(u.get("market_cap_cr") or 0))
    rank = next(i for i, u in enumerate(peers) if u.symbol == s.symbol) + 1
    liq_ratio = (s.get("median_traded_value_cr") or 0) / liq_threshold if liq_threshold else None
    comps = [
        Component("size", "Free-float market cap vs entry threshold (1.5x smallest member)", 25, [
            metric("ff_ratio", "Free-float m-cap / entry threshold", ratio, lambda x: scale(x, 0.1, 1.0),
                   "At {v:.0%} of the entry threshold (1.5x the smallest constituent's free-float market cap).",
                   "Only {v:.0%} of the entry threshold (1.5x the smallest constituent's free-float market cap).", fmt(None if ratio is None else ratio * 100, "%", 0), "free_float"),
        ]),
        Component("liquidity", "Trading liquidity", 15, [
            metric("liq_ratio", "Traded value vs least liquid member", liq_ratio, lambda x: scale(x, 0.1, 1.0),
                   "Liquidity is {v:.0%} of the least liquid NIFTY 50 member.", "Liquidity is {v:.0%} of the least liquid member.",
                   fmt(None if liq_ratio is None else liq_ratio * 100, "%", 0), "liquidity"),
        ]),
        Component("growth", "Growth", 20, [M.revenue_cagr_5y(s), M.profit_cagr_3y(s)]),
        Component("profitability", "Profitability", 15, [M.roe(s), M.roce(s)]),
        Component("governance", "Governance", 10, [M.governance_flags(s), M.pledge(s)]),
        Component("leadership", "Sector leadership and consistency", 10, [
            Metric("sector_rank", "Market-cap rank in sector (sample universe)", rank, f"#{rank} of {len(peers)}",
                   max(0.0, 100 - (rank - 1) * 30), f"Ranked #{rank} of {len(peers)} by market cap in {s.company.sector}.", "sector_leadership"),
            M.growth_consistency(s),
        ]),
        Component("institutional", "Institutional participation", 5, [M.institutional_level(s)]),
    ]
    r = combine("future_nifty", comps)
    reasons = list(r.strengths)
    if years is not None:
        reasons.insert(0, f"If free-float market cap compounds at its {g:.0f}% profit growth rate, it would reach today's entry "
                          f"threshold in about {years:.1f} years (the threshold itself also moves).")
    elif ratio and ratio >= 1:
        reasons.insert(0, "Free-float market cap already exceeds the approximate entry threshold (1.5x the smallest constituent).")
    cautions = [
        "Potential candidate only, not a predicted inclusion. NSE's semi-annual index review applies its own rules "
        "(free-float market cap ranking, liquidity/impact cost, F&O eligibility and listing history).",
    ]
    if s.company.free_float_pct is not None and s.company.free_float_pct < 30:
        cautions.append(f"Low free float ({s.company.free_float_pct:.0f}%) reduces index weight eligibility.")
    cautions += [f"Governance flag: {f}" for f in s.qual.governance_flags]
    signals = [
        _sig("Free-float m-cap", ff, fmt(ff, " cr", 0, "Rs "), "free_float"),
        _sig("Entry threshold (1.5x smallest member)", threshold, fmt(threshold, " cr", 0, "Rs "), "free_float"),
        _sig("Years to threshold at current growth", years, fmt(years, " yrs"), "cagr"),
        _sig("Median traded value", s.get("median_traded_value_cr"), fmt(s.get("median_traded_value_cr"), " cr", 1, "Rs "), "liquidity"),
        _sig("ROCE / ROE", s.get("roce") or s.get("roe"), f"{fmt(s.get('roce'), '%')} / {fmt(s.get('roe'), '%')}", "roce"),
    ]
    return _row(s, r.score, signals, reasons, cautions, {"years_to_threshold": years, "ff_ratio": ratio}, r)


# ============================================================ D. emerging growth
def emerging_growth(s: Snapshot) -> dict | None:
    if s.company.cap_tier == "large":
        return None
    comps = [
        Component("tailwind", "Industry tailwinds", 15, [M.qual_rating(s, "industry_outlook", "Industry outlook", "industry_outlook")]),
        Component("growth", "Consistent revenue growth", 25, [M.revenue_cagr_3y(s), M.growth_consistency(s), M.q_revenue_yoy(s)]),
        Component("efficiency", "Improving ROCE and ROE", 20, [M.roce(s), M.roe(s), M.roce_trend(s)]),
        Component("moat", "Competitive advantage", 10, [M.qual_rating(s, "moat_rating", "Moat", "moat")]),
        Component("management", "Management execution", 10, [M.qual_rating(s, "management_rating", "Management", "management"), M.margin_trend_3y(s)]),
        Component("balance", "Balance sheet", 15, [M.debt_to_equity(s), M.cash_conversion(s)]),
        Component("earnings", "Long-term earnings potential", 5, [M.profit_cagr_3y(s)]),
    ]
    r = combine("emerging_growth", comps)
    cautions = [f"{s.company.cap_tier.title()}-cap: higher business risk, lower liquidity and sharper drawdowns than large caps."]
    if (s.get("vol_ann") or 0) > 40:
        cautions.append(f"Annualised volatility of {s.get('vol_ann'):.0f}%: expect large swings.")
    if (s.get("median_traded_value_cr") or 0) < 5:
        cautions.append(f"Thin liquidity (Rs {s.get('median_traded_value_cr'):.1f} cr a day): exits can move the price.")
    if (s.get("pledge_pct") or 0) > 5:
        cautions.append(f"Promoter pledge {s.get('pledge_pct'):.0f}%.")
    cautions += [f"Governance flag: {f}" for f in s.qual.governance_flags]
    if (s.get("pe") or 0) > 60:
        cautions.append(f"Valuation already rich (P/E {s.get('pe'):.0f}x): growth must persist for years to justify it.")
    signals = [
        _sig("Revenue CAGR 3y", s.get("revenue_cagr_3y"), fmt(s.get("revenue_cagr_3y"), "%"), "cagr"),
        _sig("ROCE (now vs 3y ago)", s.get("roce"), f"{fmt(s.get('roce'), '%')} vs {fmt(s.get('roce_3y_ago'), '%')}", "roce"),
        _sig("D/E", s.get("de"), fmt(s.get("de"), "", 2), "de"),
        _sig("Industry outlook", s.qual.industry_outlook, fmt(s.qual.industry_outlook, "/10", 0), "industry_outlook"),
        _sig("Market cap", s.get("market_cap_cr"), fmt(s.get("market_cap_cr"), " cr", 0, "Rs "), "market_cap"),
    ]
    return _row(s, r.score, signals, r.strengths or ["Growth profile is not yet convincing."], cautions, None, r)


# ============================================================ dashboard helpers
def breakout_watch(s: Snapshot) -> dict | None:
    p, hi = s.get("price"), s.get("high_40d_prior")
    if not p or not hi:
        return None
    dist = (p / hi - 1) * 100
    if dist < -3:
        return None
    rv = s.get("rvol") or 0
    state = "Broke out" if dist > 0 else "Approaching"
    sc = band(dist, -1, 3, 4) * 0.6 + scale(rv, 0.8, 2.5) * 0.4
    reasons = [f"{state}: {dist:+.1f}% vs the prior 40-session high of {hi:,.2f}.",
               f"Relative volume {rv:.1f}x" + (" confirms the move." if rv >= 1.5 else ": volume confirmation is missing.")]
    cautions = ["Breakouts frequently fail; wait for a daily close and volume confirmation."]
    if (s.get("rsi_d") or 0) > 72:
        cautions.append(f"RSI {s.get('rsi_d'):.0f}: stretched.")
    return _row(s, sc, [_sig("40d high", hi, f"{hi:,.2f}", "breakout"), _sig("Rel. volume", rv, f"{rv:.2f}x", "relative_volume")],
                reasons, cautions, {"distance_pct": round(dist, 2), "state": state})


SCANNERS = {
    "unusual-buying": ("Unusual Buying Interest", "Order book imbalance, volume, delivery and accumulation, with spoofing checks."),
    "low-price-potential": ("Low Price, High Potential", "Fundamentally improving companies below a price cap. Price alone never qualifies a stock."),
    "future-nifty": ("Future NIFTY Candidates", "Companies growing towards large-cap / NIFTY 50 eligibility. Potential candidates, not predictions."),
    "emerging-growth": ("Emerging Growth", "Small and mid caps with tailwinds, consistent growth and improving returns on capital."),
    "breakouts": ("Breakout Watch", "Stocks at or approaching their 40-session high."),
}


def run_scanner(name: str, snaps: list[Snapshot], filters: ScanFilters) -> list[dict]:
    out: list[dict] = []
    for s in snaps:
        if not filters.accept(s):
            continue
        if name == "unusual-buying":
            row = unusual_buying(s)
        elif name == "low-price-potential":
            if filters.max_price is None and (s.get("price") or 0) > 500:
                continue
            row = low_price_high_potential(s)
        elif name == "future-nifty":
            row = future_nifty(s, snaps)
        elif name == "emerging-growth":
            row = emerging_growth(s)
        elif name == "breakouts":
            row = breakout_watch(s)
        else:
            raise KeyError(name)
        if row is None or row["score"] is None or row["score"] < filters.min_score:
            continue
        out.append(row)
    out.sort(key=lambda r: r["score"], reverse=True)
    return out[: filters.limit]
