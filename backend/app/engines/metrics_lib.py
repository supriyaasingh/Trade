"""Library of scored metrics shared by the engines. Each function takes a Snapshot and returns
a :class:`Metric` holding the value, a 0-100 sub-score and a plain-English explanation.

Thresholds are deliberately simple and documented in the code, so a user can see exactly why
a number scores high or low."""

from __future__ import annotations

from app.analytics.snapshot import Snapshot
from app.engines.scoring import Metric, band, fmt, metric, scale


def _mr(s: Snapshot, key: str) -> str | None:
    return s.missing.get(key)


# ---------------------------------------------------------------- growth
def revenue_cagr_3y(s: Snapshot) -> Metric:
    v = s.get("revenue_cagr_3y")
    return metric("revenue_cagr_3y", "Revenue CAGR (3y)", v, lambda x: scale(x, 0, 25),
                  "Revenue compounded at {v:.1f}% a year over 3 years.",
                  "Revenue grew only {v:.1f}% a year over 3 years.", fmt(v, "%"), "cagr", _mr(s, "revenue_cagr_3y"))


def revenue_cagr_5y(s: Snapshot) -> Metric:
    v = s.get("revenue_cagr_5y")
    return metric("revenue_cagr_5y", "Revenue CAGR (5y)", v, lambda x: scale(x, 0, 22),
                  "Five-year revenue CAGR of {v:.1f}% shows durable growth.",
                  "Five-year revenue CAGR of {v:.1f}% is slow.", fmt(v, "%"), "cagr", _mr(s, "revenue_cagr_5y"))


def profit_cagr_3y(s: Snapshot) -> Metric:
    v = s.get("profit_cagr_3y")
    return metric("profit_cagr_3y", "Profit CAGR (3y)", v, lambda x: scale(x, 0, 30),
                  "Net profit compounded at {v:.1f}% a year.",
                  "Net profit grew just {v:.1f}% a year.", fmt(v, "%"), "cagr", _mr(s, "profit_cagr_3y"))


def profit_cagr_5y(s: Snapshot) -> Metric:
    v = s.get("profit_cagr_5y")
    return metric("profit_cagr_5y", "Profit CAGR (5y)", v, lambda x: scale(x, 0, 25),
                  "Five-year profit CAGR of {v:.1f}%.", "Five-year profit CAGR of {v:.1f}% is weak.",
                  fmt(v, "%"), "cagr", _mr(s, "profit_cagr_5y"))


def growth_consistency(s: Snapshot) -> Metric:
    v = s.get("revenue_growth_consistency")
    return metric("revenue_growth_consistency", "Years with revenue growth", v, lambda x: scale(x, 0.4, 1.0),
                  "Revenue grew in {v:.0%} of years: consistent execution.",
                  "Revenue grew in only {v:.0%} of years: uneven track record.",
                  fmt(None if v is None else v * 100, "%", 0), "consistency")


def q_revenue_yoy(s: Snapshot) -> Metric:
    v = s.get("q_revenue_yoy")
    return metric("q_revenue_yoy", f"Quarterly revenue YoY ({s.get('latest_quarter') or 'latest'})", v,
                  lambda x: scale(x, -5, 25), "Latest quarter revenue up {v:.1f}% year on year.",
                  "Latest quarter revenue changed {v:.1f}% year on year.", fmt(v, "%"), "yoy", _mr(s, "q_revenue_yoy"))


def q_profit_yoy(s: Snapshot) -> Metric:
    v = s.get("q_profit_yoy")
    return metric("q_profit_yoy", "Quarterly profit YoY", v, lambda x: scale(x, -10, 30),
                  "Latest quarter profit up {v:.1f}% year on year.",
                  "Latest quarter profit changed {v:.1f}% year on year.", fmt(v, "%"), "yoy", _mr(s, "q_profit_yoy"))


def q_margin_trend(s: Snapshot) -> Metric:
    a, b = s.get("q_ebit_margin"), s.get("q_ebit_margin_yago")
    v = None if a is None or b is None else a - b
    return metric("q_margin_change", "Operating margin change (YoY, pp)", v, lambda x: scale(x, -3, 3),
                  "Operating margin expanded by {v:+.1f} percentage points.",
                  "Operating margin moved {v:+.1f} percentage points: watch cost pressure.",
                  fmt(v, " pp", 1), "operating_margin")


def margin_trend_3y(s: Snapshot) -> Metric:
    a, b = s.get("ebit_margin"), s.get("ebit_margin_3y_ago")
    v = None if a is None or b is None else a - b
    return metric("margin_change_3y", "EBIT margin change (3y, pp)", v, lambda x: scale(x, -4, 4),
                  "EBIT margin improved {v:+.1f} pp over 3 years.", "EBIT margin changed {v:+.1f} pp over 3 years.",
                  fmt(v, " pp"), "operating_margin")


# ---------------------------------------------------------------- profitability
def roe(s: Snapshot) -> Metric:
    v = s.get("roe")
    return metric("roe", "Return on equity", v, lambda x: scale(x, 5, 25),
                  "ROE of {v:.1f}%: profitable use of shareholders' money.",
                  "ROE of {v:.1f}% is below the ~15% generally considered good.", fmt(v, "%"), "roe", _mr(s, "roe"))


def roce(s: Snapshot) -> Metric:
    v = s.get("roce")
    return metric("roce", "Return on capital employed", v, lambda x: scale(x, 8, 30),
                  "ROCE of {v:.1f}% comfortably exceeds typical borrowing costs.",
                  "ROCE of {v:.1f}% is close to or below the cost of capital.", fmt(v, "%"), "roce", _mr(s, "roce"))


def roce_trend(s: Snapshot) -> Metric:
    a = s.get("roce") if s.get("roce") is not None else s.get("roe")
    b = s.get("roce_3y_ago") if s.get("roce") is not None else s.get("roe_3y_ago")
    v = None if a is None or b is None else a - b
    label = "ROCE change (3y, pp)" if s.get("roce") is not None else "ROE change (3y, pp)"
    return metric("roce_trend", label, v, lambda x: scale(x, -5, 5),
                  "Capital efficiency improved {v:+.1f} pp.", "Capital efficiency changed {v:+.1f} pp.",
                  fmt(v, " pp"), "roce", "Needs five years of balance sheets")


def ebit_margin(s: Snapshot) -> Metric:
    v = s.get("ebit_margin")
    return metric("ebit_margin", "EBIT margin", v, lambda x: scale(x, 3, 25),
                  "EBIT margin of {v:.1f}%.", "Thin EBIT margin of {v:.1f}%.", fmt(v, "%"), "operating_margin")


# ---------------------------------------------------------------- financial health
def debt_to_equity(s: Snapshot) -> Metric:
    v = s.get("de")
    return metric("de", "Debt-to-equity", v, lambda x: scale(x, 1.5, 0.1),
                  "Debt-to-equity of {v:.2f}: a conservative balance sheet.",
                  "Debt-to-equity of {v:.2f}: leverage amplifies risk.", fmt(v, "x", 2), "de", _mr(s, "de"))


def interest_coverage(s: Snapshot) -> Metric:
    v = s.get("interest_coverage")
    return metric("interest_coverage", "Interest coverage (est.)", v, lambda x: scale(x, 1.5, 8),
                  "EBIT covers estimated interest {v:.1f}x.", "EBIT covers estimated interest only {v:.1f}x.",
                  fmt(min(v, 99) if v else None, "x"), "interest_coverage",
                  "Not meaningful for lenders" if s.is_lender else None)


def fcf_margin(s: Snapshot) -> Metric:
    v = s.get("fcf_margin")
    return metric("fcf_margin", "Free cash flow margin", v, lambda x: scale(x, -5, 15),
                  "Free cash flow is {v:.1f}% of revenue.", "Free cash flow is {v:.1f}% of revenue: growth is cash-hungry.",
                  fmt(v, "%"), "fcf")


def cash_conversion(s: Snapshot) -> Metric:
    v = s.get("ocf_to_net_profit")
    return metric("ocf_to_net_profit", "Cash conversion (OCF / net profit)", v, lambda x: band(x, 0.9, 3.0, 0.6),
                  "Operating cash flow is {v:.2f}x reported profit: earnings are backed by cash.",
                  "Operating cash flow is only {v:.2f}x reported profit: check receivables and quality of earnings.",
                  fmt(v, "x", 2), "cash_conversion", _mr(s, "ocf_to_net_profit"))


def fcf_years(s: Snapshot) -> Metric:
    v = s.get("fcf_positive_years")
    n = s.get("years_of_data") or 6
    return metric("fcf_positive_years", "Years of positive FCF", v, lambda x: scale(x, 0, n),
                  f"Free cash flow was positive in {{v}} of {n} years.",
                  f"Free cash flow was positive in only {{v}} of {n} years.", f"{v}/{n}" if v is not None else None, "fcf")


# ---------------------------------------------------------------- valuation
def pe_vs_sector(s: Snapshot) -> Metric:
    pe, med = s.get("pe"), s.get("sector_median_pe")
    v = None if pe is None or not med else pe / med
    return metric("pe_vs_sector", "P/E vs sector median", v, lambda x: scale(x, 1.8, 0.6),
                  f"P/E {fmt(pe, 'x')} vs sector median {fmt(med, 'x')}: cheaper than peers ({{v:.2f}}x).",
                  f"P/E {fmt(pe, 'x')} vs sector median {fmt(med, 'x')}: a premium to peers ({{v:.2f}}x).",
                  fmt(v, "x", 2), "pe", "P/E not meaningful (loss-making) or no sector peers")


def pe_vs_history(s: Snapshot) -> Metric:
    pe, h = s.get("pe"), s.get("pe_hist_avg")
    v = None if pe is None or not h else pe / h
    return metric("pe_vs_history", "P/E vs own history", v, lambda x: scale(x, 1.6, 0.7),
                  f"P/E {fmt(pe, 'x')} vs its fiscal-year-end average {fmt(h, 'x')}: below its own history.",
                  f"P/E {fmt(pe, 'x')} vs its fiscal-year-end average {fmt(h, 'x')}: above its own history.",
                  fmt(v, "x", 2), "pe", "Not enough history")


def peg(s: Snapshot) -> Metric:
    v = s.get("peg")
    return metric("peg", "PEG (trailing growth proxy)", v, lambda x: scale(x, 3.0, 0.7),
                  "PEG of {v:.2f}: price looks reasonable for the growth delivered.",
                  "PEG of {v:.2f}: a lot of growth is already priced in.", fmt(v, "x", 2), "peg", _mr(s, "peg"))


def fcf_yield(s: Snapshot) -> Metric:
    v = s.get("fcf_yield")
    return metric("fcf_yield", "FCF yield", v, lambda x: scale(x, -1, 6),
                  "Free cash flow yield of {v:.1f}% on market value.", "FCF yield of {v:.1f}% is low.",
                  fmt(v, "%"), "fcf_yield")


def ev_ebit(s: Snapshot) -> Metric:
    v = s.get("ev_ebit")
    return metric("ev_ebit", "EV / EBIT", v, lambda x: scale(x, 45, 10),
                  "EV/EBIT of {v:.1f}x.", "EV/EBIT of {v:.1f}x is expensive.", fmt(v, "x"), "ev_ebit", _mr(s, "ev_ebit"))


# ---------------------------------------------------------------- ownership & governance
def institutional_change(s: Snapshot) -> Metric:
    v = s.get("institutional_change_4q")
    return metric("institutional_change_4q", "FII + DII holding change (4 quarters)", v, lambda x: scale(x, -2, 3),
                  "Institutions increased holdings by {v:+.2f} pp over four quarters.",
                  "Institutional holding changed {v:+.2f} pp over four quarters.", fmt(v, " pp", 2), "institutional",
                  _mr(s, "institutional_change_4q"))


def institutional_level(s: Snapshot) -> Metric:
    v = s.get("institutional_pct")
    return metric("institutional_pct", "FII + DII holding", v, lambda x: scale(x, 2, 35),
                  "Institutions own {v:.1f}% of the company.", "Institutions own only {v:.1f}%: limited professional coverage.",
                  fmt(v, "%"), "institutional")


def pledge(s: Snapshot) -> Metric:
    v = s.get("pledge_pct")
    return metric("pledge_pct", "Promoter shares pledged", v, lambda x: scale(x, 30, 0),
                  "{v:.1f}% of promoter shares pledged.", "{v:.1f}% of promoter shares are pledged: forced-selling risk.",
                  fmt(v, "%"), "pledge")


def governance_flags(s: Snapshot) -> Metric:
    flags = s.qual.governance_flags
    if s.qual.source is None:
        return Metric("governance_flags", "Governance red flags", None, "Not available", None,
                      "No governance review is available for this company.", "governance")
    n = len(flags)
    sc = max(0.0, 100 - 40 * n)
    text = "No governance red flags recorded." if n == 0 else "Red flags: " + "; ".join(flags)
    return Metric("governance_flags", "Governance red flags", n, str(n), sc, text, "governance")


def qual_rating(s: Snapshot, field: str, label: str, learn: str) -> Metric:
    v = getattr(s.qual, field)
    return metric(field, label, v, lambda x: scale(x, 2, 9), f"{label} rated {{v:.0f}}/10 (analyst input).",
                  f"{label} rated only {{v:.0f}}/10 (analyst input).", fmt(v, "/10", 0), learn,
                  "No analyst assessment available: this is not computed from data, so it is left out rather than guessed.")


def earnings_revision(s: Snapshot) -> Metric:
    v = s.qual.earnings_revision_pct
    return metric("earnings_revision_pct", "Consensus EPS revision (90d)", v, lambda x: scale(x, -5, 5),
                  "Earnings estimates revised {v:+.1f}%.", "Earnings estimates revised {v:+.1f}%.", fmt(v, "%"),
                  "earnings_revision", "No consensus estimate data from the provider.")


# ---------------------------------------------------------------- technicals (daily)
def trend_structure(s: Snapshot) -> Metric:
    p, e20, e50, e200 = s.get("price"), s.get("ema20"), s.get("ema50"), s.get("ema200")
    if p is None or e20 is None or e50 is None:
        return Metric("trend", "Trend structure (EMA 20/50/200)", None, "Not available", None, "Not enough history.", "ema")
    checks = [p > e20, e20 > e50, p > e50] + ([e50 > e200, p > e200] if e200 else [])
    v = sum(checks) / len(checks) * 100
    desc = f"Price {p:,.2f}; EMA20 {e20:,.2f}; EMA50 {e50:,.2f}" + (f"; EMA200 {e200:,.2f}" if e200 else "")
    text = ("Uptrend: price is above its rising moving averages. " if v >= 70 else
            "Mixed trend. " if v >= 40 else "Downtrend: price is below key moving averages. ") + desc
    return Metric("trend", "Trend structure (EMA 20/50/200)", round(v), f"{sum(checks)}/{len(checks)} bullish", v, text, "ema")


def rsi_daily(s: Snapshot) -> Metric:
    v = s.get("rsi_d")
    return metric("rsi_d", "RSI (14, daily)", v, lambda x: band(x, 52, 68, 22),
                  "RSI {v:.0f}: healthy momentum without being overbought.",
                  "RSI {v:.0f}: " + ("overbought, so pullback risk is higher." if (v or 0) > 68 else "weak momentum."),
                  fmt(v, "", 0), "rsi")


def macd_daily(s: Snapshot) -> Metric:
    h, hp = s.get("macd_hist_d"), s.get("macd_hist_d_prev")
    if h is None:
        return Metric("macd_d", "MACD histogram (daily)", None, "Not available", None, "Not enough history.", "macd")
    sc = 75 if h > 0 else 25
    if hp is not None:
        sc += 15 if h > hp else -15
    text = ("MACD above signal" if h > 0 else "MACD below signal") + (
        ", momentum improving." if hp is not None and h > hp else ", momentum fading.")
    return Metric("macd_d", "MACD histogram (daily)", round(h, 3), f"{h:+.2f}", max(0, min(100, sc)), text, "macd")


def rel_strength(s: Snapshot, n: int = 63) -> Metric:
    key = f"rs_nifty_{n}"
    v = s.get(key)
    return metric(key, f"Relative strength vs NIFTY ({n}d)", v, lambda x: scale(x, -10, 15),
                  "Outperformed the NIFTY 50 by {v:+.1f} pp.", "Underperformed the NIFTY 50 by {v:+.1f} pp.",
                  fmt(v, " pp"), "relative_strength", _mr(s, key))


def breakout_proximity(s: Snapshot) -> Metric:
    p, hi = s.get("price"), s.get("high_40d_prior")
    v = None if p is None or not hi else (p / hi - 1) * 100
    return metric("breakout", "Distance from 40-day high", v, lambda x: band(x, -1.5, 4, 8),
                  "Price is {v:+.1f}% from its prior 40-session high: at or near a breakout zone.",
                  "Price is {v:+.1f}% from its prior 40-session high.", fmt(v, "%"), "breakout")


def volatility_squeeze(s: Snapshot) -> Metric:
    v = s.get("bb_width_pctile")
    return metric("bb_width_pctile", "Volatility squeeze (Bollinger width percentile)", v, lambda x: scale(x, 80, 10),
                  "Bollinger width ranks at the {v:.0f}/100 percentile of the last 6 months: range is compressed.",
                  "Bollinger width ranks at the {v:.0f}/100 percentile: no squeeze.", fmt(v, "", 0), "bollinger")


def accumulation(s: Snapshot) -> Metric:
    v = s.get("ad_slope_20")
    return metric("ad_slope", "Accumulation/Distribution slope (20d)", v, lambda x: scale(x, -0.01, 0.02),
                  "The A/D line is rising: closes tend to be near the day's high on volume.",
                  "The A/D line is falling: closes tend to be near the day's low on volume.",
                  fmt(None if v is None else v * 100, "%/day", 2), "accumulation")


def delivery_trend(s: Snapshot) -> Metric:
    a, b = s.get("delivery_pct_5d"), s.get("delivery_pct_avg20")
    v = None if a is None or b is None else a - b
    return metric("delivery_change", "Delivery % (5d vs prior)", v, lambda x: scale(x, -8, 15),
                  f"Delivery {fmt(a, '%')} vs {fmt(b, '%')} earlier: more buyers are taking delivery ({{v:+.1f}} pp).",
                  f"Delivery {fmt(a, '%')} vs {fmt(b, '%')} earlier ({{v:+.1f}} pp).", fmt(v, " pp"), "delivery",
                  _mr(s, "delivery_pct"))


def volume_trend(s: Snapshot) -> Metric:
    a, b = s.get("avg_volume_20"), s.get("avg_volume_20_prior")
    v = None if not a or not b else a / b
    return metric("volume_trend", "20d volume vs prior 20d", v, lambda x: scale(x, 0.8, 1.8),
                  "Average volume is {v:.2f}x the prior month.", "Average volume is {v:.2f}x the prior month.",
                  fmt(v, "x", 2), "volume")


def sector_momentum(s: Snapshot) -> Metric:
    v = s.get("sector_return_21d")
    return metric("sector_momentum", f"{s.company.sector} sector return (21d, sample universe)", v,
                  lambda x: scale(x, -6, 8), "The sector averaged {v:+.1f}% over the last month.",
                  "The sector averaged {v:+.1f}% over the last month.", fmt(v, "%"), "sector_momentum")


# ---------------------------------------------------------------- liquidity
def liquidity(s: Snapshot, good_cr: float = 50.0) -> Metric:
    v = s.get("median_traded_value_cr")
    return metric("liquidity", "Median daily traded value", v, lambda x: scale(x, 1, good_cr),
                  "Median daily traded value of Rs {v:,.1f} cr: liquid.",
                  "Median daily traded value of Rs {v:,.1f} cr: thin liquidity, larger slippage.", fmt(v, " cr", 1, "Rs "),
                  "liquidity")
