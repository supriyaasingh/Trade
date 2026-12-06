"""The four horizon engines (intraday, swing, medium-term, long-term) plus the cross-horizon
sub-scores (technical, fundamental, valuation, risk) used on the research card.

Each engine has its own components and weights, chosen for what matters over that horizon:
intraday is almost entirely price, volume and order flow; long-term is almost entirely
business quality and valuation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.analytics import formulas as F
from app.analytics.snapshot import Snapshot
from app.core.config import settings
from app.core.models import Breadth, MarketEvent
from app.engines import metrics_lib as M
from app.engines.scoring import Component, Metric, ScoreResult, band, combine, fmt, metric, scale

HORIZONS = {
    "intraday": "Intraday (minutes to one session)",
    "swing": "Short-term / swing (1 week to 3 months)",
    "medium": "Medium-term (3 to 12 months)",
    "long": "Long-term (1 to 5+ years)",
}


@dataclass
class EngineContext:
    breadth: Breadth | None = None
    events: list[MarketEvent] = field(default_factory=list)
    today: date | None = None

    @property
    def breadth_ratio(self) -> float | None:
        if not self.breadth:
            return None
        tot = self.breadth.advancers + self.breadth.decliners
        return self.breadth.advancers / tot if tot else None

    def next_event(self, symbol: str, kind: str = "results") -> MarketEvent | None:
        today = self.today or date.today()
        ev = [e for e in self.events if e.symbol == symbol and e.kind == kind and e.date >= today]
        return min(ev, key=lambda e: e.date) if ev else None


def _quality(s: Snapshot) -> float:
    """Data-quality multiplier for confidence: shorter histories and tiny companies are less certain."""
    q = 1.0
    if (s.get("years_of_data") or 0) < 5:
        q *= 0.85
    if s.company.cap_tier in ("small", "micro"):
        q *= 0.92
    return q


# =================================================================== INTRADAY
def intraday(s: Snapshot, ctx: EngineContext) -> dict:
    p, vw = s.get("price"), s.get("vwap_i") or s.get("vwap")
    above_vwap = None if p is None or not vw else (p / vw - 1) * 100
    e9, e21 = s.get("ema9_i"), s.get("ema21_i")
    ema_spread = None if e9 is None or not e21 else (e9 / e21 - 1) * 100
    orb_h, orb_l = s.get("orb_high"), s.get("orb_low")
    orb_pos = None if p is None or orb_h is None else (p / orb_h - 1) * 100
    res = [r for r in (s.get("resistances") or []) if p and r > p]
    room = (res[0] / p - 1) * 100 if res and p else None
    comps = [
        Component("trend", "Trend vs VWAP and EMA 9/21", 25, [
            metric("above_vwap", "Price vs VWAP", above_vwap, lambda x: scale(x, -1.0, 1.0),
                   "Trading {v:+.2f}% above VWAP: buyers have paid up through the session.",
                   "Trading {v:+.2f}% versus VWAP: the average buyer today is under water.", fmt(above_vwap, "%", 2), "vwap"),
            metric("ema9_21", "EMA 9 vs EMA 21 (5-min)", ema_spread, lambda x: scale(x, -0.3, 0.3),
                   "Fast EMA above slow EMA ({v:+.2f}%): short-term uptrend.",
                   "Fast EMA below slow EMA ({v:+.2f}%): short-term downtrend.", fmt(ema_spread, "%", 2), "ema"),
        ]),
        Component("momentum", "Momentum (RSI, MACD on 5-min)", 15, [
            metric("rsi_i", "RSI (14, 5-min)", s.get("rsi_i"), lambda x: band(x, 55, 70, 20),
                   "RSI {v:.0f}: positive momentum.", "RSI {v:.0f}: momentum is weak or stretched.", fmt(s.get("rsi_i"), "", 0), "rsi"),
            metric("macd_i", "MACD histogram (5-min)", s.get("macd_hist_i"), lambda x: 75.0 if x > 0 else 25.0,
                   "MACD is above its signal line.", "MACD is below its signal line.", fmt(s.get("macd_hist_i"), "", 3), "macd"),
        ]),
        Component("volume", "Volume", 20, [
            metric("rvol", "Relative volume (today vs 20d avg)", s.get("rvol"), lambda x: scale(x, 0.7, 3.0),
                   "Volume is {v:.1f}x normal: unusual participation.", "Volume is {v:.1f}x normal: little conviction.",
                   fmt(s.get("rvol"), "x", 2), "relative_volume"),
        ]),
        Component("orderflow", "Order flow and spread", 15, [
            metric("obi", "Order book imbalance", s.get("obi"), lambda x: scale(x, -0.2, 0.45),
                   "Pending buy quantity exceeds sell quantity (OBI {v:+.2f}).",
                   "Pending sell quantity dominates (OBI {v:+.2f}).", fmt(s.get("obi"), "", 2), "obi"),
            metric("spread_bps", "Bid-ask spread", s.get("spread_bps"), lambda x: scale(x, 30, 3),
                   "Spread of {v:.1f} bps keeps trading costs low.", "Spread of {v:.1f} bps adds meaningful cost.",
                   fmt(s.get("spread_bps"), " bps"), "spread"),
        ]),
        Component("levels", "Opening range and levels", 10, [
            metric("orb", "Price vs 15-min opening range high", orb_pos, lambda x: band(x, 0, 1.5, 2.0),
                   "Holding {v:+.2f}% around the opening-range high: breakout in play.",
                   "{v:+.2f}% from the opening-range high.", fmt(orb_pos, "%", 2), "opening_range"),
            metric("room", "Room to nearest resistance", room, lambda x: scale(x, 0.3, 3.0),
                   "{v:.1f}% of room before the next resistance.", "Only {v:.1f}% to the next resistance.",
                   fmt(room, "%"), "support_resistance", "No resistance identified above the price"),
        ]),
        Component("market", "Market breadth and sector", 10, [
            metric("breadth", "Advancers share (universe)", ctx.breadth_ratio, lambda x: scale(x, 0.35, 0.7),
                   "{v:.0%} of stocks are advancing: supportive tape.", "Only {v:.0%} of stocks are advancing.",
                   fmt(None if ctx.breadth_ratio is None else ctx.breadth_ratio * 100, "%", 0), "breadth"),
            metric("sector_today", "Sector change today", s.get("sector_change_pct"), lambda x: scale(x, -1, 1.5),
                   "The sector is up {v:+.2f}% today.", "The sector is {v:+.2f}% today.", fmt(s.get("sector_change_pct"), "%", 2), "sector_momentum"),
        ]),
        Component("volatility", "Volatility suitability", 5, [
            metric("atr_pct", "Daily ATR %", s.get("atr_pct"), lambda x: band(x, 1.2, 4.0, 3.0),
                   "ATR {v:.1f}%: enough range for intraday moves.", "ATR {v:.1f}%: range is too small or too wild for clean intraday risk.",
                   fmt(s.get("atr_pct"), "%"), "atr"),
        ]),
    ]
    result = combine("intraday", comps, _quality(s))
    plan = _intraday_plan(s, ctx)
    return {"score": result, "plan": plan}


def _intraday_plan(s: Snapshot, ctx: EngineContext) -> dict:
    p, vw, atr_i = s.get("price"), s.get("vwap_i") or s.get("vwap"), s.get("atr_i")
    fresh, why = s.quote_meta.is_fresh_for_intraday(settings.intraday_max_staleness_s)
    blockers = [] if fresh else [why]
    if p is None or vw is None or not atr_i:
        return {"available": False, "actionable": False, "blockers": ["Intraday data unavailable"] + blockers}
    if (s.get("spread_bps") or 0) > 25:
        blockers.append(f"Spread is {s.get('spread_bps'):.0f} bps: too wide for intraday risk control.")
    if (s.get("rvol") or 0) < 0.5:
        blockers.append("Relative volume below 0.5x: too little participation.")
    bias_long = p > vw and (s.get("ema9_i") or 0) >= (s.get("ema21_i") or 0)
    if not bias_long:
        return {
            "available": True, "actionable": False, "bias": "bearish/neutral",
            "blockers": blockers + ["Price is below VWAP or EMA 9 < EMA 21: no long setup. StockMind does not generate short setups."],
            "current_price": round(p, 2),
        }
    orb_h, orb_l = s.get("orb_high"), s.get("orb_low")
    if orb_h and p > orb_h:
        lo_z, hi_z = max(vw, orb_h), p
        setup = "Opening range breakout holding above VWAP"
    else:
        lo_z, hi_z = vw * 0.999, vw * 1.003
        setup = "Pullback to VWAP in an intraday uptrend"
    if lo_z > hi_z:
        lo_z, hi_z = hi_z, lo_z
    entry = (lo_z + hi_z) / 2
    stop = entry - 1.5 * atr_i
    if orb_l and entry - 3 * atr_i < orb_l < entry:
        stop = min(stop, orb_l - 0.1 * atr_i)
    stop = min(stop, entry * 0.997)
    risk = entry - stop
    ih = s.get("intraday_high")
    t1 = ih if ih and ih > entry + risk else entry + 1.5 * risk
    t2 = max(t1 + risk, entry + 2.5 * risk)
    rr1 = F.risk_reward(entry, stop, t1)
    rr2 = F.risk_reward(entry, stop, t2)
    return {
        "available": True,
        "actionable": not blockers,
        "illustrative_only": not fresh,
        "blockers": blockers,
        "bias": "long",
        "setup": setup,
        "current_price": round(p, 2),
        "entry_zone": [round(lo_z, 2), round(hi_z, 2)],
        "entry_reference": round(entry, 2),
        "stop_loss": round(stop, 2),
        "target_1": round(t1, 2),
        "target_2": round(t2, 2),
        "risk_per_share": round(risk, 2),
        "risk_pct": round(risk / entry * 100, 2),
        "risk_reward_t1": rr1.value,
        "risk_reward_t2": rr2.value,
        "rr_formula": rr1.to_dict(),
        "holding_period": "Intraday: close the position by 15:15 IST",
        "thesis": f"{setup}. Price {p:,.2f} vs VWAP {vw:,.2f}; relative volume {fmt(s.get('rvol'), 'x', 1)}; OBI {fmt(s.get('obi'), '', 2)}.",
        "invalidation": [
            f"A 5-minute close below the stop ({stop:,.2f}).",
            f"A 15-minute close back below VWAP ({vw:,.2f}).",
            "Market breadth turns negative (decliners outnumber advancers).",
            "Order book imbalance flips below -0.20 (sellers dominate).",
        ],
    }


# =================================================================== SWING
def swing(s: Snapshot, ctx: EngineContext) -> dict:
    ev = ctx.next_event(s.symbol)
    today = ctx.today or date.today()
    days = (ev.date - today).days if ev else None
    event_metric = metric(
        "event_risk", "Days to next results", days, lambda x: 30.0 if x <= 7 else 60.0 if x <= 14 else 90.0,
        "Next results in {v} days: no immediate binary event.",
        "Results in {v} days: earnings can gap the price either way.", f"{days} days" if days is not None else None,
        "earnings_event", "No scheduled results date in the calendar")
    comps = [
        Component("trend", "Trend (EMA 20/50/200)", 20, [M.trend_structure(s)]),
        Component("momentum", "Momentum (RSI, MACD)", 15, [M.rsi_daily(s), M.macd_daily(s)]),
        Component("pattern", "Breakout and pattern", 15, [M.breakout_proximity(s), M.volatility_squeeze(s)]),
        Component("accumulation", "Volume accumulation and delivery", 15, [M.volume_trend(s), M.delivery_trend(s), M.accumulation(s)]),
        Component("rs", "Relative strength vs NIFTY", 15, [M.rel_strength(s, 63), M.rel_strength(s, 21)]),
        Component("valuation", "Valuation sanity", 10, [M.pe_vs_sector(s), M.peg(s)]),
        Component("events", "Event risk", 5, [event_metric]),
        Component("sector", "Sector momentum", 5, [M.sector_momentum(s)]),
    ]
    result = combine("swing", comps, _quality(s))
    return {"score": result, "plan": _swing_plan(s, ev)}


def _swing_plan(s: Snapshot, ev: MarketEvent | None) -> dict:
    p, atr = s.get("price"), s.get("atr_d")
    if p is None or not atr:
        return {"available": False}
    sup = [x for x in (s.get("supports") or []) if x < p]
    res = [x for x in (s.get("resistances") or []) if x > p]
    hi40 = s.get("high_40d_prior")
    entry = p
    stop = (sup[0] - 0.3 * atr) if sup else p - 2 * atr
    stop = max(min(stop, p - 1.0 * atr), p - 3.0 * atr)
    risk = entry - stop
    t1 = res[0] if res and res[0] > entry + 1.5 * risk else entry + 2 * risk
    t2 = res[1] if len(res) > 1 and res[1] > t1 + risk else max(t1 + risk, entry + 3 * risk)
    rr = F.risk_reward(entry, stop, t1)
    setup = ("Breakout above the prior 40-session high" if hi40 and p > hi40 else
             "Uptrend continuation" if (s.get("ema20") or 0) < p else "Base building below resistance")
    return {
        "available": True,
        "illustrative_only": s.quote_meta.status.value == "sample",
        "setup": setup,
        "current_price": round(p, 2),
        "entry_zone": [round(max(stop + risk * 0.5, (s.get("ema20") or p) if (s.get("ema20") or 0) < p else p * 0.99), 2), round(p, 2)],
        "stop_loss": round(stop, 2),
        "target_1": round(t1, 2),
        "target_2": round(t2, 2),
        "risk_pct": round(risk / entry * 100, 2),
        "risk_reward_t1": rr.value,
        "rr_formula": rr.to_dict(),
        "holding_period": "1 week to 3 months; review weekly",
        "supports": [round(x, 2) for x in sup[:3]],
        "resistances": [round(x, 2) for x in res[:3]],
        "invalidation": [
            f"Daily close below {stop:,.2f} (support minus a volatility buffer).",
            f"Close below the 50-day EMA ({fmt(s.get('ema50'), '', 2)}) with rising volume.",
            "Relative strength vs NIFTY turns negative for two consecutive weeks.",
        ] + ([f"Results due on {ev.date.isoformat()}: consider position size before the event."] if ev else []),
    }


# =================================================================== MEDIUM
def medium(s: Snapshot, ctx: EngineContext) -> dict:
    comps = [
        Component("revenue", "Revenue growth", 15, [M.q_revenue_yoy(s), M.revenue_cagr_3y(s)]),
        Component("profit", "Profit growth", 15, [M.q_profit_yoy(s), M.profit_cagr_3y(s)]),
        Component("margins", "Operating margins", 10, [M.q_margin_trend(s), M.ebit_margin(s)]),
        Component("returns", "ROE and ROCE", 15, [M.roe(s), M.roce(s)]),
        Component("debt", "Debt and coverage", 10, [M.debt_to_equity(s), M.interest_coverage(s)]),
        Component("cash", "Cash flow", 10, [M.cash_conversion(s), M.fcf_margin(s)]),
        Component("valuation", "Valuation", 15, [M.pe_vs_sector(s), M.pe_vs_history(s), M.peg(s)]),
        Component("institutional", "Institutional ownership change", 5, [M.institutional_change(s)]),
        Component("outlook", "Industry outlook and estimate revisions", 5,
                  [M.qual_rating(s, "industry_outlook", "Industry outlook", "industry_outlook"), M.earnings_revision(s)],
                  note=s.qual.guidance_note),
    ]
    result = combine("medium", comps, _quality(s))
    return {"score": result, "scenarios": _medium_scenarios(s), "guidance": s.qual.guidance_note}


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _medium_scenarios(s: Snapshot) -> dict:
    pe, hist = s.get("pe"), s.get("pe_hist_avg")
    gq, g3 = s.get("q_profit_yoy"), s.get("profit_cagr_3y")
    gs = [g for g in (gq, g3) if g is not None]
    if pe is None or not gs:
        return {"available": False, "reason": "Needs a positive P/E and at least one profit growth figure."}
    base_g = _clip(sum(gs) / len(gs), -30, 50)
    ref = hist or pe
    cases = {
        "bull": (base_g + 10, min(pe * 1.10, max(pe, ref * 1.2))),
        "base": (base_g, pe if abs(pe / ref - 1) < 0.25 else (pe + ref) / 2),
        "bear": (min(base_g - 15, base_g * 0.3), min(pe * 0.8, ref * 0.85)),
    }
    out = {}
    for k, (g, m) in cases.items():
        implied = ((1 + g / 100) * (m / pe) - 1) * 100
        out[k] = {
            "earnings_growth_pct": round(g, 1),
            "exit_pe": round(m, 1),
            "implied_value_change_pct": round(implied, 1),
            "assumption": f"Earnings grow {g:.0f}% over 12 months and the market pays {m:.1f}x earnings.",
        }
    return {
        "available": True,
        "horizon": "12 months",
        "method": "Implied change = (1 + earnings growth) x (exit P/E / current P/E) - 1",
        "cases": out,
        "caveat": "Scenarios show what the assumptions imply. They are not price targets or forecasts.",
    }


# =================================================================== LONG
def long_term(s: Snapshot, ctx: EngineContext) -> dict:
    comps = [
        Component("growth", "Revenue and earnings growth", 20, [M.revenue_cagr_5y(s), M.profit_cagr_5y(s), M.growth_consistency(s)]),
        Component("health", "Financial health", 20, [M.debt_to_equity(s), M.interest_coverage(s), M.fcf_years(s), M.cash_conversion(s)]),
        Component("efficiency", "Profitability and capital efficiency", 15, [M.roce(s), M.roe(s), M.roce_trend(s)]),
        Component("moat", "Competitive advantage and industry outlook", 15, [
            M.qual_rating(s, "moat_rating", "Competitive advantage (moat)", "moat"),
            M.qual_rating(s, "industry_outlook", "Industry outlook", "industry_outlook"),
        ]),
        Component("valuation", "Valuation", 15, [M.pe_vs_history(s), M.pe_vs_sector(s), M.peg(s), M.fcf_yield(s)]),
        Component("governance", "Management and governance", 10, [
            M.qual_rating(s, "management_rating", "Management quality", "management"), M.governance_flags(s), M.pledge(s),
        ]),
        Component("institutional", "Institutional participation", 5, [M.institutional_level(s), M.institutional_change(s)]),
    ]
    result = combine("long", comps, _quality(s))
    return {"score": result, "scenarios": _long_scenarios(s)}


def _long_scenarios(s: Snapshot) -> dict:
    g5, g3 = s.get("revenue_cagr_5y"), s.get("revenue_cagr_3y")
    np_, mcap, rev = s.get("ttm_net_profit_cr"), s.get("market_cap_cr"), s.get("revenue_cr")
    pe, hist, sec = s.get("pe"), s.get("pe_hist_avg"), s.get("sector_median_pe")
    if None in (g3, np_, mcap, rev) or not pe or np_ <= 0:
        return {"available": False, "reason": "Needs positive earnings, a P/E and revenue history."}
    base_g = _clip(min(x for x in (g5, g3) if x is not None) * 0.8, -5, 30)
    margin = np_ / rev
    anchors = [x for x in (pe, hist, sec) if x]
    cases = {
        "bull": (base_g + 5, margin * 1.10, pe),
        "base": (base_g, margin, min(anchors)),
        "bear": (max(base_g - 8, -3), margin * 0.85, min(anchors) * 0.7),
    }
    out = {}
    for k, (g, m, exit_pe) in cases.items():
        rev5 = rev * (1 + g / 100) ** 5
        np5 = rev5 * m
        value5 = np5 * exit_pe
        cagr = ((value5 / mcap) ** (1 / 5) - 1) * 100 if value5 > 0 else None
        out[k] = {
            "revenue_cagr_pct": round(g, 1),
            "net_margin_pct": round(m * 100, 1),
            "exit_pe": round(exit_pe, 1),
            "year5_revenue_cr": round(rev5),
            "year5_net_profit_cr": round(np5),
            "implied_value_cagr_pct": None if cagr is None else round(cagr, 1),
            "assumption": f"Revenue compounds {g:.0f}%/yr, net margin {m * 100:.1f}%, valued at {exit_pe:.1f}x earnings in year 5.",
        }
    return {
        "available": True,
        "horizon": "5 years",
        "method": "Year-5 value = Revenue x (1+g)^5 x net margin x exit P/E; implied CAGR versus today's market cap. Dividends ignored.",
        "cases": out,
        "caveat": "Illustrative business-value scenarios, not share-price predictions. Dilution, buybacks and dividends are ignored.",
    }


# =================================================================== CARD SUB-SCORES
def technical_score(s: Snapshot) -> ScoreResult:
    return combine("technical", [
        Component("trend", "Trend", 35, [M.trend_structure(s)]),
        Component("momentum", "Momentum", 25, [M.rsi_daily(s), M.macd_daily(s)]),
        Component("rs", "Relative strength", 25, [M.rel_strength(s, 63)]),
        Component("volume", "Volume behaviour", 15, [M.accumulation(s), M.volume_trend(s)]),
    ], _quality(s))


def fundamental_score(s: Snapshot) -> ScoreResult:
    return combine("fundamental", [
        Component("growth", "Growth", 35, [M.revenue_cagr_3y(s), M.profit_cagr_3y(s), M.q_profit_yoy(s)]),
        Component("profitability", "Profitability", 35, [M.roe(s), M.roce(s), M.ebit_margin(s)]),
        Component("health", "Balance sheet and cash", 30, [M.debt_to_equity(s), M.cash_conversion(s), M.fcf_margin(s)]),
    ], _quality(s))


def valuation_score(s: Snapshot) -> ScoreResult:
    return combine("valuation", [
        Component("relative", "Relative valuation", 50, [M.pe_vs_sector(s), M.pe_vs_history(s), M.ev_ebit(s)]),
        Component("growth_adj", "Growth-adjusted and cash", 50, [M.peg(s), M.fcf_yield(s)]),
    ], _quality(s))


def risk_score(s: Snapshot) -> ScoreResult:
    """Higher = RISKIER (0-100). Each metric is scored as risk points."""
    tier_risk = {"large": 10.0, "mid": 35.0, "small": 65.0, "micro": 90.0}[s.company.cap_tier]
    flags = len(s.qual.governance_flags)
    comps = [
        Component("volatility", "Price volatility", 25, [
            metric("vol_ann", "Annualised volatility (3m)", s.get("vol_ann"), lambda x: scale(x, 15, 60),
                   "Annualised volatility of {v:.0f}% means large swings.", "Annualised volatility of {v:.0f}% is moderate.",
                   fmt(s.get("vol_ann"), "%", 0), "volatility"),
            metric("drawdown", "Distance from 52-week high", s.get("dist_from_52w_high"), lambda x: scale(x, -5, -50),
                   "{v:.0f}% below its 52-week high: a deep drawdown.", "{v:.0f}% from its 52-week high.",
                   fmt(s.get("dist_from_52w_high"), "%", 0), "drawdown"),
        ]),
        Component("leverage", "Balance-sheet risk", 25, [
            metric("de_risk", "Debt-to-equity", s.get("de"), lambda x: scale(x, 0.2, 2.0),
                   "Debt-to-equity of {v:.2f} raises financial risk.", "Debt-to-equity of {v:.2f} is manageable.",
                   fmt(s.get("de"), "x", 2), "de", s.missing.get("de")),
            metric("cash_quality", "Cash conversion", s.get("ocf_to_net_profit"), lambda x: scale(x, 1.0, 0.3),
                   "Profits are poorly backed by cash ({v:.2f}x).", "Profits are backed by cash ({v:.2f}x).",
                   fmt(s.get("ocf_to_net_profit"), "x", 2), "cash_conversion", "Loss-making: earnings quality cannot be assessed"),
        ]),
        Component("governance", "Governance risk", 25, [
            metric("pledge_risk", "Promoter pledge", s.get("pledge_pct"), lambda x: scale(x, 0, 40),
                   "{v:.0f}% of promoter shares pledged.", "{v:.0f}% of promoter shares pledged.", fmt(s.get("pledge_pct"), "%", 0), "pledge"),
            Metric("flags_risk", "Governance red flags", flags if s.qual.source else None,
                   str(flags) if s.qual.source else "Not available",
                   min(100.0, flags * 40.0) if s.qual.source else None,
                   ("Red flags: " + "; ".join(s.qual.governance_flags)) if flags else
                   ("No governance flags recorded." if s.qual.source else "No governance review available."), "governance"),
        ]),
        Component("liquidity", "Size and liquidity risk", 25, [
            Metric("size", "Market-cap tier", s.company.cap_tier, s.company.cap_tier, tier_risk,
                   f"{s.company.cap_tier.title()}-cap: " + ("smaller companies carry more business and liquidity risk."
                                                            if tier_risk >= 50 else "established, widely followed."), "market_cap"),
            metric("liq_risk", "Median traded value", s.get("median_traded_value_cr"), lambda x: scale(x, 50, 1),
                   "Thin trading (Rs {v:,.1f} cr a day) means exits can be costly.",
                   "Liquid (Rs {v:,.1f} cr a day).", fmt(s.get("median_traded_value_cr"), " cr", 1, "Rs "), "liquidity"),
        ]),
    ]
    r = combine("risk", comps, _quality(s))
    r.disclaimer = "Risk score: HIGHER means RISKIER. It summarises the measurable risks shown and is not a loss probability."
    # strengths/weaknesses are inverted for a risk score
    r.strengths, r.weaknesses = r.weaknesses, r.strengths
    return r


ENGINES = {"intraday": intraday, "swing": swing, "medium": medium, "long": long_term}
