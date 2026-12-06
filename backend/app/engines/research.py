"""Research card: the explanation-first summary of one stock for one horizon.

Statuses are research labels (Strong research candidate / Watchlist / Avoid - high risk).
They are deliberately NOT buy or sell instructions.
"""

from __future__ import annotations

import numpy as np

from app.analytics.snapshot import Snapshot
from app.core.datastatus import DataStatus
from app.engines.horizons import (
    ENGINES,
    HORIZONS,
    EngineContext,
    fundamental_score,
    risk_score,
    technical_score,
    valuation_score,
)
from app.engines.scoring import ScoreResult, fmt

HORIZON_DAYS = {"intraday": 1, "swing": 20, "medium": 126, "long": 252}

CARD_DISCLAIMER = (
    "StockMind is a research and education tool. Nothing here is investment advice or a recommendation "
    "to buy or sell. Scores are rankings, scenarios are illustrations, and markets can move against any analysis. "
    "Consult a SEBI-registered investment adviser before investing."
)


def status_for(overall: ScoreResult, risk: ScoreResult, s: Snapshot) -> dict:
    reasons: list[str] = []
    sc = overall.score or 0
    rk = risk.score or 0
    flags = len(s.qual.governance_flags)
    if rk >= 68 or flags >= 2 or sc < 40:
        if rk >= 68:
            reasons.append(f"Risk score {rk:.0f}/100 is high.")
        if flags >= 2:
            reasons.append(f"{flags} governance red flags: " + "; ".join(s.qual.governance_flags))
        if sc < 40:
            reasons.append(f"Horizon score {sc:.0f}/100 is weak.")
        return {"code": "avoid", "label": "Avoid / high risk", "reasons": reasons}
    if sc >= 75 and rk < 50 and overall.confidence != "low":
        reasons.append(f"Horizon score {sc:.0f}/100 with {overall.confidence} confidence.")
        reasons.append(f"Risk score {rk:.0f}/100 is moderate or low.")
        return {"code": "strong", "label": "Strong research candidate", "reasons": reasons}
    reasons.append(f"Horizon score {sc:.0f}/100, risk {rk:.0f}/100, confidence {overall.confidence}.")
    if sc >= 75 and rk >= 50:
        reasons.append("Attractive score, but risk is elevated: needs closer monitoring.")
    elif overall.confidence == "low":
        reasons.append("Too much data is missing for a stronger label.")
    else:
        reasons.append("Some evidence is supportive but not yet compelling.")
    return {"code": "watchlist", "label": "Watchlist", "reasons": reasons}


def downside_risk(s: Snapshot, horizon: str) -> dict:
    closes = np.array([c.c for c in s.daily], dtype=float)
    n = HORIZON_DAYS[horizon]
    if closes.size < n + 60:
        return {"available": False, "reason": "Not enough price history for this horizon."}
    rets = closes[n:] / closes[:-n] - 1
    var95 = float(np.percentile(rets, 5)) * 100
    tail = rets[rets <= np.percentile(rets, 5)]
    cvar = float(tail.mean()) * 100 if tail.size else var95
    worst = float(rets.min()) * 100
    return {
        "available": True,
        "horizon_days": n,
        "historical_var95_pct": round(var95, 1),
        "expected_shortfall_pct": round(cvar, 1),
        "worst_period_pct": round(worst, 1),
        "explanation": (
            f"In 5% of past {n}-session windows the stock fell {abs(var95):.1f}% or more; in those bad windows the "
            f"average loss was {abs(cvar):.1f}%. The worst window lost {abs(worst):.1f}%. "
            "History understates risk when conditions change."
        ),
        "method": "Empirical percentile of overlapping historical returns (historical VaR / expected shortfall).",
    }


def historical_performance(s: Snapshot) -> dict:
    c = [x.c for x in s.daily]
    idx = s.index_closes

    def ret(arr, n):
        return None if len(arr) <= n else round((arr[-1] / arr[-1 - n] - 1) * 100, 1)

    from app.analytics.indicators import max_drawdown

    return {
        "return_1m": ret(c, 21), "return_3m": ret(c, 63), "return_1y": ret(c, 252),
        "nifty_1m": ret(idx, 21), "nifty_3m": ret(idx, 63), "nifty_1y": ret(idx, 252),
        "max_drawdown_1y": round(max_drawdown(c[-252:]) * 100, 1),
        "week52_high": s.get("high_252d"), "week52_low": s.get("low_252d"),
    }


def _key_metrics(s: Snapshot) -> list[dict]:
    rows = [
        ("market_cap_cr", "Market cap", lambda v: f"Rs {v:,.0f} cr", "market_cap"),
        ("ev_cr", "Enterprise value", lambda v: f"Rs {v:,.0f} cr", "enterprise_value"),
        ("shares_outstanding", "Shares outstanding", lambda v: f"{v / 1e7:,.2f} cr", "shares_outstanding"),
        ("pe", "P/E (TTM)", lambda v: f"{v:.1f}x", "pe"),
        ("pe_hist_avg", "P/E (own FY-end avg)", lambda v: f"{v:.1f}x", "pe"),
        ("sector_median_pe", "Sector median P/E", lambda v: f"{v:.1f}x", "pe"),
        ("peg", "PEG", lambda v: f"{v:.2f}", "peg"),
        ("pb", "Price / book", lambda v: f"{v:.1f}x", "pb"),
        ("roe", "ROE", lambda v: f"{v:.1f}%", "roe"),
        ("roce", "ROCE", lambda v: f"{v:.1f}%", "roce"),
        ("de", "Debt / equity", lambda v: f"{v:.2f}", "de"),
        ("revenue_cagr_3y", "Revenue CAGR 3y", lambda v: f"{v:.1f}%", "cagr"),
        ("profit_cagr_3y", "Profit CAGR 3y", lambda v: f"{v:.1f}%", "cagr"),
        ("q_revenue_yoy", "Qtr revenue YoY", lambda v: f"{v:+.1f}%", "yoy"),
        ("q_profit_yoy", "Qtr profit YoY", lambda v: f"{v:+.1f}%", "yoy"),
        ("fcf_cr", "Free cash flow (FY)", lambda v: f"Rs {v:,.0f} cr", "fcf"),
        ("dividend_yield", "Dividend yield", lambda v: f"{v:.2f}%", "dividend_yield"),
        ("promoter_pct", "Promoter holding", lambda v: f"{v:.1f}%", "promoter"),
        ("pledge_pct", "Promoter pledge", lambda v: f"{v:.1f}%", "pledge"),
        ("institutional_pct", "FII + DII", lambda v: f"{v:.1f}%", "institutional"),
        ("rsi_d", "RSI (daily)", lambda v: f"{v:.0f}", "rsi"),
        ("rvol", "Relative volume", lambda v: f"{v:.2f}x", "relative_volume"),
        ("delivery_pct", "Delivery %", lambda v: f"{v:.1f}%", "delivery"),
        ("obi", "Order book imbalance", lambda v: f"{v:+.2f}", "obi"),
        ("vol_ann", "Volatility (ann.)", lambda v: f"{v:.0f}%", "volatility"),
    ]
    out = []
    for key, label, f, learn in rows:
        v = s.get(key)
        out.append({
            "key": key, "label": label, "value": v,
            "display": f(v) if v is not None else "Not available",
            "missing_reason": s.missing.get(key) if v is None else None, "learn_key": learn,
        })
    return out


def _explanation(s: Snapshot, horizon: str, overall: ScoreResult, scores: dict, plan: dict | None,
                 scenarios: dict | None, risk: dict, all_scores: dict) -> dict:
    p = s.get("price")
    chg = s.get("change_pct")
    happening = []
    if chg is not None:
        happening.append(f"{s.company.name} is at Rs {p:,.2f}, {chg:+.2f}% on the session.")
    if s.get("rvol") and s.get("rvol") >= 1.5:
        happening.append(f"Volume is {s.get('rvol'):.1f}x its 20-day average.")
    if s.get("obi") is not None and abs(s.get("obi")) >= 0.2:
        side = "buy" if s.get("obi") > 0 else "sell"
        happening.append(f"Pending {side} quantity dominates the order book (OBI {s.get('obi'):+.2f}).")
    if s.get("q_profit_yoy") is not None:
        happening.append(f"Latest quarter ({s.get('latest_quarter')}): revenue {fmt(s.get('q_revenue_yoy'), '%')} and profit "
                         f"{fmt(s.get('q_profit_yoy'), '%')} year on year.")

    comps = sorted([c for c in overall.components if c.score is not None], key=lambda c: c.weight * c.score, reverse=True)
    why = [f"{c.name} scores {c.score:.0f}/100 (weight {c.weight:g}%)." for c in comps[:3]]
    supporting = [m.explanation for c in comps[:4] for m in c.metrics if m.score is not None and m.score >= 60][:6]

    rise, fall = [], []
    fs = scores["fundamental"].score or 0
    if (s.get("profit_cagr_3y") or 0) > 15:
        rise.append(f"Sustained profit growth ({fmt(s.get('profit_cagr_3y'), '%')} a year over 3 years) continuing.")
    if s.get("institutional_change_4q") and s.get("institutional_change_4q") > 0.5:
        rise.append(f"Continued institutional buying (+{s.get('institutional_change_4q'):.1f} pp in 4 quarters).")
    if s.get("pe") and s.get("pe_hist_avg") and s.get("pe") < s.get("pe_hist_avg") * 0.9:
        rise.append("Valuation re-rating towards its own historical average if earnings hold up.")
    if (s.get("rs_nifty_63") or 0) > 5:
        rise.append("Positive momentum versus the market persisting.")
    if s.qual.guidance_note:
        rise.append(f"Delivery on management guidance: '{s.qual.guidance_note}'.")
    if not rise:
        rise.append("A clear improvement in growth or margins would be needed; the current data shows no strong catalyst.")

    if s.get("pe") and s.get("sector_median_pe") and s.get("pe") > s.get("sector_median_pe") * 1.3:
        fall.append(f"High expectations: P/E {s.get('pe'):.0f}x vs sector {s.get('sector_median_pe'):.0f}x. Any growth miss could de-rate it.")
    if s.get("pe") and s.get("pe_hist_avg") and s.get("pe") > s.get("pe_hist_avg") * 1.1:
        fall.append(f"Trades above its own historical P/E ({s.get('pe'):.0f}x vs {s.get('pe_hist_avg'):.0f}x): less margin of safety.")
    qy, g3 = s.get("q_revenue_yoy"), s.get("revenue_cagr_3y")
    if qy is not None and g3 is not None and qy < g3 - 5:
        fall.append(f"Growth is slowing: latest quarter revenue {qy:+.1f}% vs a {g3:.1f}% 3-year average.")
    if (s.get("de") or 0) > 1:
        fall.append(f"Leverage (D/E {s.get('de'):.2f}) magnifies any earnings slowdown.")
    if (s.get("pledge_pct") or 0) > 10:
        fall.append(f"{s.get('pledge_pct'):.0f}% promoter pledge creates forced-selling risk if the price falls.")
    for f in s.qual.governance_flags:
        fall.append(f"Governance concern: {f}.")
    if (s.get("q_profit_yoy") or 0) < 0:
        fall.append("Profits are already declining year on year.")
    if (s.get("rsi_d") or 50) > 72:
        fall.append(f"Short-term overbought (RSI {s.get('rsi_d'):.0f}): pullbacks are common from here.")
    if s.company.cap_tier in ("small", "micro"):
        fall.append("Small company: business setbacks and liquidity shocks hit harder.")
    fall.append("Broad market sell-offs pull down most stocks regardless of fundamentals.")

    suitability = {}
    for h, val in all_scores.items():
        v = val or 0
        suitability[h] = {
            "score": None if val is None else round(v, 1),
            "verdict": "Suitable for analysis" if v >= 65 else "Mixed" if v >= 45 else "Not suitable",
        }

    val_s = scores["valuation"]
    valuation = (f"Valuation score {fmt(val_s.score, '/100', 0)}. P/E {fmt(s.get('pe'), 'x')} versus sector median "
                 f"{fmt(s.get('sector_median_pe'), 'x')} and its own average {fmt(s.get('pe_hist_avg'), 'x')}; "
                 f"PEG {fmt(s.get('peg'), '', 2)}; FCF yield {fmt(s.get('fcf_yield'), '%')}.")

    down = risk.get("explanation", "Not enough history.")
    if plan and plan.get("stop_loss"):
        down = (f"Planned risk to the stop-loss is {plan.get('risk_pct')}% per share. " + down)

    invalid = list(plan.get("invalidation", [])) if plan else []
    if horizon in ("medium", "long"):
        invalid += [
            "Two consecutive quarters of revenue or profit decline.",
            "ROCE falling below the cost of capital (~12%) or debt rising sharply.",
            "New governance red flags (auditor exit, rising pledge, related-party issues).",
        ]

    monitor = []
    if horizon == "intraday":
        monitor = ["VWAP and the opening range", "Relative volume through the session", "Order book imbalance", "Market breadth"]
    elif horizon == "swing":
        monitor = ["Weekly close vs the 50-day EMA", "Delivery percentage trend", "Relative strength vs NIFTY", "Upcoming results date"]
    else:
        monitor = ["Next quarterly results (revenue, margins, cash flow)", "Institutional shareholding changes",
                   "Promoter pledge and governance disclosures", "Valuation vs history as the price moves"]

    interesting = (overall.strengths[:2] or ["No component stands out strongly; this is a balanced or weak profile."])
    return {
        "what_is_happening": " ".join(happening) or "No live market activity data.",
        "why_appearing": why,
        "supporting_data": supporting,
        "what_makes_it_interesting": interesting,
        "could_rise": rise,
        "could_fall": fall,
        "suitability": suitability,
        "valuation": valuation,
        "downside_risk": down,
        "invalidation": invalid,
        "monitor_next": monitor,
    }


def research_card(s: Snapshot, horizon: str, ctx: EngineContext) -> dict:
    if horizon not in ENGINES:
        raise ValueError(f"Unknown horizon {horizon}")
    results = {h: fn(s, ctx) for h, fn in ENGINES.items()}
    main = results[horizon]
    overall: ScoreResult = main["score"]
    subs = {
        "technical": technical_score(s),
        "fundamental": fundamental_score(s),
        "valuation": valuation_score(s),
        "risk": risk_score(s),
    }
    status = status_for(overall, subs["risk"], s)
    plan = main.get("plan")
    scenarios = main.get("scenarios")
    dr = downside_risk(s, horizon)
    all_scores = {h: r["score"].score for h, r in results.items()}
    expl = _explanation(s, horizon, overall, subs, plan, scenarios, dr, all_scores)

    limitations = []
    if s.quote_meta.status == DataStatus.SAMPLE:
        limitations.append("All data on this card is SYNTHETIC SAMPLE data for a fictional company.")
    limitations += [f"{k}: {v}" for k, v in list(s.missing.items())[:8]]
    if not s.qual.source:
        limitations.append("No analyst assessment of moat, management or industry: those components are excluded, not guessed.")
    limitations.append("Scores are rankings built from the listed metrics, not probabilities of profit.")

    bull = expl["could_rise"][:3]
    bear = expl["could_fall"][:4]
    if scenarios and scenarios.get("available"):
        bull.append("Bull scenario: " + scenarios["cases"]["bull"]["assumption"])
        bear.append("Bear scenario: " + scenarios["cases"]["bear"]["assumption"])

    return {
        "symbol": s.symbol,
        "name": s.company.name,
        "exchange": s.company.exchange,
        "sector": s.company.sector,
        "industry": s.company.industry,
        "cap_tier": s.company.cap_tier,
        "indices": s.company.indices,
        "description": s.company.description,
        "price": s.get("price"),
        "change_pct": s.get("change_pct"),
        "market_cap_cr": s.get("market_cap_cr"),
        "free_float_mcap_cr": s.get("free_float_mcap_cr"),
        "data": {
            "quote": s.quote_meta.model_dump(mode="json"),
            "daily": s.daily_meta.model_dump(mode="json"),
            "intraday": s.intraday_meta.model_dump(mode="json"),
            "financials": s.fin_meta.model_dump(mode="json"),
        },
        "horizon": horizon,
        "horizon_label": HORIZONS[horizon],
        "scores": {
            "overall": overall.to_dict(),
            **{k: v.to_dict() for k, v in subs.items()},
        },
        "horizon_scores": {h: (None if v is None else round(v, 1)) for h, v in all_scores.items()},
        "status": status,
        "explanation": expl,
        "bull_case": bull,
        "bear_case": bear,
        "plan": plan,
        "scenarios": scenarios,
        "guidance": main.get("guidance"),
        "downside_risk": dr,
        "key_metrics": _key_metrics(s),
        "historical_performance": historical_performance(s),
        "confidence": {
            "level": overall.confidence, "value": overall.confidence_value,
            "uncertainty": overall.uncertainty, "coverage": overall.coverage,
            "missing": overall.missing, "limitations": limitations,
        },
        "disclaimer": CARD_DISCLAIMER,
    }
