"""A per-stock snapshot of every derived metric the engines and scanners use.

Values that cannot be computed are ``None`` and listed in ``missing`` with a reason, so that
scores never silently treat absent data as zero.
"""

from __future__ import annotations

import statistics
import threading
import time
from dataclasses import dataclass, field
from datetime import date

import numpy as np

from app.analytics import indicators as ind
from app.analytics.formulas import enterprise_value, market_cap
from app.core.datastatus import DataMeta
from app.core.models import (
    AnnualFinancials,
    Candle,
    Company,
    OrderBookSnapshot,
    QuarterlyFinancials,
    Qualitative,
    Quote,
    Shareholding,
)
from app.data.providers.base import MarketDataProvider

LENDER_SECTORS = {"Banking", "Financial Services"}


def _pct(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    if b < 0:  # growth off a negative base is not meaningful
        return None
    return (a / b - 1) * 100


def _cagr(begin: float, end: float, years: int) -> float | None:
    if begin <= 0 or end <= 0 or years <= 0:
        return None
    return ((end / begin) ** (1 / years) - 1) * 100


@dataclass
class Snapshot:
    company: Company
    quote: Quote | None
    quote_meta: DataMeta
    daily: list[Candle]
    daily_meta: DataMeta
    intraday: list[Candle]
    intraday_meta: DataMeta
    book: list[OrderBookSnapshot]
    book_meta: DataMeta
    annual: list[AnnualFinancials]
    quarterly: list[QuarterlyFinancials]
    fin_meta: DataMeta
    shareholding: list[Shareholding]
    qual: Qualitative
    index_closes: list[float]
    m: dict = field(default_factory=dict)  # metric name -> value (None if missing)
    missing: dict = field(default_factory=dict)  # metric name -> reason

    @property
    def symbol(self) -> str:
        return self.company.symbol

    @property
    def is_lender(self) -> bool:
        return self.company.sector in LENDER_SECTORS

    def get(self, key: str):
        return self.m.get(key)

    def set(self, key: str, value, reason_if_none: str | None = None) -> None:
        if isinstance(value, float) and (np.isnan(value) or np.isinf(value)):
            value = None
        self.m[key] = value
        if value is None and reason_if_none:
            self.missing[key] = reason_if_none


def build_snapshot(p: MarketDataProvider, company: Company, index_closes: list[float]) -> Snapshot:
    sym = company.symbol
    quote, qmeta = p.quote(sym)
    daily, dmeta = p.daily_candles(sym)
    intra, imeta = p.intraday_candles(sym)
    book, bmeta = p.order_book_history(sym)
    annual, fmeta = p.annual_financials(sym)
    quarterly, _ = p.quarterly_financials(sym)
    holding, _ = p.shareholding(sym)
    s = Snapshot(company, quote, qmeta, daily, dmeta, intra, imeta, book, bmeta, annual, quarterly, fmeta,
                 holding, p.qualitative(sym), index_closes)
    _fundamentals(s)
    _technicals(s)
    _flow(s)
    return s


def _fundamentals(s: Snapshot) -> None:
    a, q = s.annual, s.quarterly
    price = s.quote.ltp if s.quote else (s.daily[-1].c if s.daily else None)
    s.set("price", price, "No price available")
    shares = s.company.shares_outstanding
    s.set("shares_outstanding", shares, "Shares outstanding not supplied (add companies.csv reference data)")
    mcap = market_cap(price, shares) if price and shares else None
    s.set("market_cap_cr", mcap, "No price available" if not price else "Shares outstanding not supplied")
    ff_pct = s.company.free_float_pct
    s.set("free_float_mcap_cr", mcap * ff_pct / 100 if mcap and ff_pct is not None else None,
          "Market cap or free-float percentage not available")

    if not a:
        s.missing["financials"] = "No financial statements available"
        return
    last = a[-1]
    s.set("revenue_cr", last.revenue)
    s.set("net_profit_cr", last.net_profit)
    s.set("ebit_cr", last.ebit)
    s.set("total_debt_cr", last.total_debt)
    s.set("cash_cr", last.cash)
    s.set("equity_cr", last.equity)
    s.set("ev_cr", enterprise_value(mcap, last.total_debt, last.cash) if mcap and not s.is_lender else None,
          "Enterprise value is not meaningful for lenders (debt is their raw material)" if s.is_lender else "No price")

    ttm_eps = sum(x.eps for x in q[-4:]) if len(q) >= 4 else last.eps
    ttm_np = sum(x.net_profit for x in q[-4:]) if len(q) >= 4 else last.net_profit
    s.set("ttm_eps", ttm_eps)
    s.set("ttm_net_profit_cr", ttm_np)
    s.set("pe", price / ttm_eps if price and ttm_eps > 0 else None, "EPS is zero or negative")
    bvps = last.equity / (shares / 1e7) if shares else None
    s.set("pb", price / bvps if price and bvps and bvps > 0 else None, "Book value unavailable")
    ttm_ebit = sum(x.ebit for x in q[-4:]) if len(q) >= 4 else last.ebit
    ev = s.get("ev_cr")
    s.set("ev_ebit", ev / ttm_ebit if ev and ttm_ebit > 0 else None,
          "Not meaningful for lenders" if s.is_lender else "EBIT is zero or negative")

    n = len(a)
    s.set("revenue_cagr_3y", _cagr(a[-4].revenue, last.revenue, 3) if n >= 4 else None, "Fewer than 4 years of revenue")
    s.set("revenue_cagr_5y", _cagr(a[-6].revenue, last.revenue, 5) if n >= 6 else None, "Fewer than 6 years of revenue")
    s.set("profit_cagr_3y", _cagr(a[-4].net_profit, last.net_profit, 3) if n >= 4 else None,
          "Profit CAGR needs positive profits at both ends")
    s.set("profit_cagr_5y", _cagr(a[-6].net_profit, last.net_profit, 5) if n >= 6 else None,
          "Profit CAGR needs positive profits at both ends")
    growth_years = sum(1 for i in range(1, n) if a[i].revenue > a[i - 1].revenue)
    s.set("revenue_growth_consistency", growth_years / (n - 1) if n > 1 else None, "Single year of data")
    profit_years = sum(1 for x in a if x.net_profit > 0)
    s.set("profitable_years", profit_years)
    s.set("years_of_data", n)

    def _roe(i: int) -> float | None:
        avg = (a[i - 1].equity + a[i].equity) / 2
        return a[i].net_profit / avg * 100 if avg > 0 else None

    def _roce(i: int) -> float | None:
        avg = (a[i - 1].capital_employed + a[i].capital_employed) / 2
        return a[i].ebit / avg * 100 if avg > 0 else None

    s.set("roe", _roe(n - 1) if n >= 2 else None, "Needs two years of balance sheets")
    s.set("roe_3y_ago", _roe(n - 4) if n >= 5 else None, "Needs five years of balance sheets")
    if s.is_lender:
        s.set("roce", None, "ROCE is not meaningful for banks and NBFCs; use ROE/ROA instead")
        s.set("roce_3y_ago", None)
        s.set("de", None, "Debt-to-equity is not meaningful for lenders: borrowing is their business model")
    else:
        s.set("roce", _roce(n - 1) if n >= 2 else None, "Needs two years of balance sheets")
        s.set("roce_3y_ago", _roce(n - 4) if n >= 5 else None, "Needs five years of balance sheets")
        s.set("de", last.total_debt / last.equity if last.equity > 0 else None, "Negative equity")
    s.set("interest_coverage", None if s.is_lender else (last.ebit / (last.total_debt * 0.085) if last.total_debt > 0 else 99.0))
    s.set("ebit_margin", last.ebit / last.revenue * 100 if last.revenue else None)
    s.set("ebit_margin_3y_ago", a[-4].ebit / a[-4].revenue * 100 if n >= 4 and a[-4].revenue else None)

    fcf = last.operating_cash_flow - last.capex
    s.set("fcf_cr", fcf)
    s.set("fcf_margin", fcf / last.revenue * 100 if last.revenue else None)
    s.set("fcf_positive_years", sum(1 for x in a if x.operating_cash_flow - x.capex > 0))
    s.set("cumulative_fcf_5y_cr", sum(x.operating_cash_flow - x.capex for x in a[-5:]))
    s.set("ocf_to_net_profit", last.operating_cash_flow / last.net_profit if last.net_profit > 0 else None,
          "Net profit is zero or negative")
    s.set("fcf_yield", fcf / mcap * 100 if mcap else None, "No market cap")

    if len(q) >= 5:
        cur, yago = q[-1], q[-5]
        s.set("q_revenue_yoy", _pct(cur.revenue, yago.revenue), "Year-ago quarter missing")
        s.set("q_profit_yoy", _pct(cur.net_profit, yago.net_profit), "Year-ago profit was zero or negative")
        s.set("q_ebit_margin", cur.ebit / cur.revenue * 100 if cur.revenue else None)
        s.set("q_ebit_margin_yago", yago.ebit / yago.revenue * 100 if yago.revenue else None)
        prev = q[-2]
        s.set("q_revenue_qoq", _pct(cur.revenue, prev.revenue))
        s.set("latest_quarter", cur.quarter)
    else:
        for k in ("q_revenue_yoy", "q_profit_yoy", "q_ebit_margin"):
            s.set(k, None, "Fewer than five quarters reported")

    # P/E history: fiscal-year-end prices divided by that year's EPS
    hist_pe: list[float] = []
    for fy in a:
        target = date(2000 + fy.fiscal_year % 100 if fy.fiscal_year < 100 else fy.fiscal_year, 3, 31)
        px = _close_on_or_before(s.daily, target)
        if px and fy.eps > 0 and px / fy.eps <= 150:  # ignore near-zero-earnings years
            hist_pe.append(px / fy.eps)
    s.set("pe_hist_avg", statistics.mean(hist_pe) if hist_pe else None, "Not enough price history at fiscal year ends")
    s.set("pe_hist_points", len(hist_pe))

    # PEG uses trailing 3y profit CAGR as a proxy for expected growth (clearly labelled)
    pe, g = s.get("pe"), s.get("profit_cagr_3y")
    s.set("peg", pe / g if pe and g and g > 0 else None, "Needs positive P/E and positive profit growth")
    s.set("dividend_yield", last.dividend_per_share / price * 100 if price else None)


def _close_on_or_before(daily: list[Candle], d: date) -> float | None:
    best = None
    for c in daily:
        if c.t.date() <= d:
            best = c.c
        else:
            break
    if best is None or (daily and daily[0].t.date() > d):
        return None
    return best


def _technicals(s: Snapshot) -> None:
    d = s.daily
    if len(d) < 30:
        s.missing["technicals"] = "Fewer than 30 daily candles"
        return
    c = [x.c for x in d]
    h = [x.h for x in d]
    lo = [x.l for x in d]
    v = [x.v for x in d]
    s.set("ema20", ind.last(ind.ema(c, 20)))
    s.set("ema50", ind.last(ind.ema(c, 50)))
    s.set("ema200", ind.last(ind.ema(c, 200)) if len(c) >= 200 else None, "Fewer than 200 sessions of history")
    s.set("rsi_d", ind.last(ind.rsi(c, 14)))
    line, sig, hist = ind.macd(c)
    s.set("macd_d", ind.last(line))
    s.set("macd_signal_d", ind.last(sig))
    s.set("macd_hist_d", ind.last(hist))
    s.set("macd_hist_d_prev", float(hist[-2]) if hist.size > 1 and not np.isnan(hist[-2]) else None)
    a = ind.last(ind.atr(h, lo, c, 14))
    s.set("atr_d", a)
    s.set("atr_pct", a / c[-1] * 100 if a else None)
    s.set("vol_ann", float(np.std(np.diff(np.log(c[-63:]))) * np.sqrt(252) * 100) if len(c) > 63 else None)
    s.set("ewma_vol_d", ind.ewma_volatility(c))
    s.set("return_21d", (c[-1] / c[-22] - 1) * 100 if len(c) > 22 else None)
    s.set("return_63d", (c[-1] / c[-64] - 1) * 100 if len(c) > 64 else None)
    s.set("return_252d", (c[-1] / c[-253] - 1) * 100 if len(c) > 253 else None, "Less than one year of history")
    s.set("high_252d", max(h[-252:]))
    s.set("low_252d", min(lo[-252:]))
    s.set("dist_from_52w_high", (c[-1] / max(h[-252:]) - 1) * 100)
    s.set("high_40d_prior", max(h[-41:-1]))
    s.set("low_20d_prior", min(lo[-21:-1]))
    s.set("bb_width", ind.last(ind.bollinger_width(c, 20)))
    bbw = ind.bollinger_width(c, 20)
    valid = bbw[~np.isnan(bbw)][-126:]
    s.set("bb_width_pctile", float((valid < valid[-1]).mean() * 100) if valid.size > 20 else None)
    s.set("ad_slope_20", ind.slope(ind.accumulation_distribution(h, lo, c, v), 20))
    s.set("obv_slope_20", ind.slope(ind.obv(c, v), 20))
    sup, res = ind.support_resistance(h, lo, c)
    s.set("supports", sup[:3])
    s.set("resistances", res[:3])
    s.set("rs_nifty_63", ind.relative_strength(c, s.index_closes, 63), "Index history missing")
    s.set("rs_nifty_21", ind.relative_strength(c, s.index_closes, 21), "Index history missing")
    s.set("avg_volume_20", float(np.mean(v[-21:-1])))
    tv = [x.c * x.v for x in d[-21:-1]]
    s.set("median_traded_value_cr", float(np.median(tv)) / 1e7)
    s.set("avg_volume_20_prior", float(np.mean(v[-41:-21])) if len(v) > 41 else None)
    deliv = [(x.delivery_qty / x.v * 100) if x.delivery_qty and x.v else None for x in d[-21:]]
    dv = [x for x in deliv if x is not None]
    if len(dv) >= 10:
        s.set("delivery_pct", dv[-1])
        s.set("delivery_pct_5d", float(np.mean(dv[-5:])))
        s.set("delivery_pct_avg20", float(np.mean(dv[:-5])) if len(dv) > 5 else None)
    else:
        s.set("delivery_pct", None, "Delivery data not supplied by the provider")
    # range compression over the last 10 sessions vs ATR
    rng10 = (max(h[-10:]) - min(lo[-10:])) / c[-1] * 100
    s.set("range_10d_pct", rng10)


def _flow(s: Snapshot) -> None:
    q = s.quote
    if q:
        s.set("change_pct", q.change_pct)
        tot = q.buy_qty + q.sell_qty
        s.set("obi", (q.buy_qty - q.sell_qty) / tot if tot > 0 else None, "Order book empty")
        s.set("buy_qty", q.buy_qty)
        s.set("sell_qty", q.sell_qty)
        s.set("buy_orders", q.buy_orders)
        s.set("sell_orders", q.sell_orders)
        s.set("avg_buy_order_size", q.buy_qty / q.buy_orders if q.buy_orders else None)
        s.set("avg_sell_order_size", q.sell_qty / q.sell_orders if q.sell_orders else None)
        s.set("volume", q.volume)
        s.set("traded_value_cr", q.traded_value / 1e7)
        s.set("buy_qty_to_traded_qty", q.buy_qty / q.volume if q.volume else None)
        s.set("buy_value_to_traded_value", q.buy_qty * q.ltp / q.traded_value if q.traded_value else None)
        avg = s.get("avg_volume_20") or q.avg_volume_20
        s.set("rvol", q.volume / avg if avg else None, "No average volume")
        s.set("spread_bps", (q.ask - q.bid) / q.ltp * 1e4 if q.ltp else None)
        s.set("vwap", q.vwap)
    else:
        s.missing["quote"] = s.quote_meta.note or "No live quote"
    if s.intraday:
        c = [x.c for x in s.intraday]
        h = [x.h for x in s.intraday]
        lo = [x.l for x in s.intraday]
        v = [x.v for x in s.intraday]
        s.set("ema9_i", ind.last(ind.ema(c, 9)))
        s.set("ema21_i", ind.last(ind.ema(c, 21)))
        s.set("rsi_i", ind.last(ind.rsi(c, 14)))
        _, _, hist = ind.macd(c)
        s.set("macd_hist_i", ind.last(hist))
        s.set("vwap_i", ind.last(ind.vwap(h, lo, c, v)))
        orb = ind.opening_range(h, lo, 3)
        s.set("orb_high", orb[0] if orb else None)
        s.set("orb_low", orb[1] if orb else None)
        s.set("atr_i", ind.last(ind.atr(h, lo, c, 14)))
        s.set("intraday_high", max(h))
        s.set("intraday_low", min(lo))
    if len(s.shareholding) >= 5:
        cur, prev = s.shareholding[-1], s.shareholding[-5]
        s.set("promoter_pct", cur.promoter_pct)
        s.set("promoter_change_4q", cur.promoter_pct - prev.promoter_pct)
        s.set("pledge_pct", cur.promoter_pledged_pct)
        s.set("pledge_change_4q", cur.promoter_pledged_pct - prev.promoter_pledged_pct)
        s.set("fii_pct", cur.fii_pct)
        s.set("dii_pct", cur.dii_pct)
        s.set("institutional_pct", cur.fii_pct + cur.dii_pct)
        s.set("institutional_change_4q", (cur.fii_pct + cur.dii_pct) - (prev.fii_pct + prev.dii_pct))
    else:
        s.set("institutional_change_4q", None, "Fewer than five quarters of shareholding data")


class SnapshotService:
    """Builds and caches snapshots for the whole universe (TTL cache, thread-safe)."""

    def __init__(self, provider: MarketDataProvider, ttl_s: float = 60.0, benchmark: str = "NIFTY 50"):
        self.provider = provider
        self.ttl_s = ttl_s
        self.benchmark = benchmark
        self._lock = threading.Lock()
        self._cache: dict[str, Snapshot] = {}
        self._built_at = 0.0
        self.sector_stats: dict[str, dict] = {}

    def _refresh(self) -> None:
        idx, _ = self.provider.index_daily(self.benchmark)
        closes = [c.c for c in idx]
        cache = {}
        for c in self.provider.universe():
            cache[c.symbol] = build_snapshot(self.provider, c, closes)
        stats: dict[str, dict] = {}
        for s in cache.values():
            st = stats.setdefault(s.company.sector, {"pe": [], "roe": [], "return_21d": [], "change_pct": [], "count": 0})
            st["count"] += 1
            for k in ("pe", "roe", "return_21d", "change_pct"):
                if s.get(k) is not None:
                    st[k].append(s.get(k))
        self.sector_stats = {
            sec: {
                "count": st["count"],
                "median_pe": statistics.median(st["pe"]) if st["pe"] else None,
                "median_roe": statistics.median(st["roe"]) if st["roe"] else None,
                "avg_return_21d": statistics.mean(st["return_21d"]) if st["return_21d"] else None,
                "avg_change_pct": statistics.mean(st["change_pct"]) if st["change_pct"] else None,
            }
            for sec, st in stats.items()
        }
        for s in cache.values():
            sec = self.sector_stats.get(s.company.sector, {})
            s.set("sector_median_pe", sec.get("median_pe"))
            s.set("sector_return_21d", sec.get("avg_return_21d"))
            s.set("sector_change_pct", sec.get("avg_change_pct"))
        self._cache = cache
        self._built_at = time.monotonic()

    def all(self) -> list[Snapshot]:
        with self._lock:
            if not self._cache or time.monotonic() - self._built_at > self.ttl_s:
                self._refresh()
            return list(self._cache.values())

    def get(self, symbol: str) -> Snapshot | None:
        symbol = symbol.upper()
        for s in self.all():
            if s.symbol == symbol:
                return s
        return None
