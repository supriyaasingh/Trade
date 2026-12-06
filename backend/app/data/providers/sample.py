"""Deterministic SYNTHETIC data provider.

It exists so the platform can be developed, tested and demonstrated without a licensed market
data subscription. Every company is fictional, every price is generated, and every response is
labelled ``DataStatus.SAMPLE``. It must never be presented as real market data.
"""

from __future__ import annotations

import zlib
from datetime import date, datetime, time, timedelta, timezone
from functools import cached_property

import numpy as np

from app.core.datastatus import SAMPLE_NOTE, DataKind, DataMeta, DataStatus
from app.core.models import (
    AnnualFinancials,
    Announcement,
    Breadth,
    Candle,
    Company,
    IndexQuote,
    MarketEvent,
    OrderBookSnapshot,
    QuarterlyFinancials,
    Qualitative,
    Quote,
    Shareholding,
)
from app.data.providers.base import MarketDataProvider
from app.data.providers.sample_profiles import (
    BANK_INDEX,
    MIDCAP,
    NEXT50,
    NIFTY50,
    PROFILES,
    SENSEX,
    SMALLCAP,
    Profile,
    index_membership,
)

IST = timezone(timedelta(hours=5, minutes=30))
END_DATE = date(2026, 12, 4)  # last generated trading session (a Friday)
N_DAYS = 760
LENDER_SECTORS = {"Banking", "Financial Services"}
SPREAD_BPS = {"large": 2.0, "mid": 5.0, "small": 14.0, "micro": 40.0}
SOURCE = "StockMind synthetic sample (not market data)"


def _seed(*parts: str) -> int:
    return zlib.crc32("|".join(parts).encode())


def _business_days(end: date, n: int) -> list[date]:
    out: list[date] = []
    d = end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


def _at(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), tzinfo=IST)


class _StockData:
    __slots__ = (
        "profile", "company", "daily", "intraday", "annual", "quarterly", "shareholding",
        "quote", "book", "qual",
    )


class SampleProvider(MarketDataProvider):
    name = SOURCE

    def __init__(self) -> None:
        self.dates = _business_days(END_DATE, N_DAYS)
        rng = np.random.default_rng(_seed("MARKET"))
        sd = 0.14 / np.sqrt(252)
        self.market_r = rng.normal(0.12 / 252 - 0.5 * sd**2, sd, N_DAYS)
        self._stocks: dict[str, _StockData] = {}
        for p in PROFILES:
            self._stocks[p.symbol] = self._build_stock(p)

    # ------------------------------------------------------------------ meta
    def _meta(self, kind: DataKind, as_of: datetime | None = None, missing: list[str] | None = None) -> DataMeta:
        return DataMeta(
            source=SOURCE,
            status=DataStatus.SAMPLE,
            kind=kind,
            as_of=as_of or _at(END_DATE, 15, 30),
            delay_seconds=None,
            missing=missing or [],
            note=SAMPLE_NOTE,
        )

    def describe(self) -> dict:
        return {
            "name": SOURCE,
            "status": DataStatus.SAMPLE.value,
            "note": SAMPLE_NOTE,
            "last_session": END_DATE.isoformat(),
            "companies": len(PROFILES),
        }

    # ------------------------------------------------------------- building
    def _build_stock(self, p: Profile) -> _StockData:
        s = _StockData()
        s.profile = p
        s.annual, s.quarterly = self._gen_financials(p)
        ttm_eps = sum(q.eps for q in s.quarterly[-4:])
        if ttm_eps > 0:
            target_price = ttm_eps * p.pe
        else:  # loss-making: anchor on sales per share
            target_price = max(10.0, s.annual[-1].revenue / p.shares_cr * 3)
        s.company = Company(
            symbol=p.symbol,
            name=p.name,
            sector=p.sector,
            industry=p.industry,
            cap_tier=p.tier,
            indices=index_membership(p.symbol),
            shares_outstanding=p.shares_cr * 1e7,
            free_float_pct=p.ff,
            listing_date=p.listing_date,
            delisted_on=p.delisted_on,
            description="Fictional company used for synthetic sample data.",
        )
        s.daily, s.intraday = self._gen_prices(p, target_price, s.annual, ttm_eps)
        s.shareholding = self._gen_shareholding(p)
        s.qual = Qualitative(**p.qual) if p.qual else Qualitative()
        if p.delisted_on is None:
            s.quote, s.book = self._gen_quote_and_book(p, s.daily, s.intraday)
        else:
            s.quote, s.book = None, []
        return s

    def _gen_financials(self, p: Profile) -> tuple[list[AnnualFinancials], list[QuarterlyFinancials]]:
        rng = np.random.default_rng(_seed(p.symbol, "fin"))
        lender = p.sector in LENDER_SECTORS
        years = list(range(2021, 2027))
        rev = p.rev0
        equity = p.rev0 * p.equity_ratio
        annual: list[AnnualFinancials] = []
        margins: list[float] = []
        for i, fy in enumerate(years):
            if i > 0:
                rev *= 1 + p.rev_cagr + rng.normal(0, 0.03)
            margin = p.margin0 + p.margin_drift * i + rng.normal(0, 0.005)
            margins.append(margin)
            ebit = rev * margin
            debt = p.de * equity
            interest = 0.0 if lender else debt * 0.085
            pbt = ebit - interest
            np_ = pbt * 0.75 if pbt > 0 else pbt
            equity = equity + (np_ * (1 - p.payout) if np_ > 0 else np_)
            ocf = np_ * p.ocf_conv + rev * 0.02 if np_ > 0 else np_ * 0.5 + rev * 0.03
            eps = np_ / p.shares_cr
            annual.append(
                AnnualFinancials(
                    fiscal_year=fy,
                    revenue=round(rev, 2),
                    ebit=round(ebit, 2),
                    net_profit=round(np_, 2),
                    equity=round(equity, 2),
                    total_debt=round(debt, 2),
                    cash=round(rev * 0.08, 2),
                    capital_employed=round(equity + debt, 2),
                    operating_cash_flow=round(ocf, 2),
                    capex=round(rev * p.capex_pct, 2),
                    eps=round(eps, 2),
                    dividend_per_share=round(max(0.0, eps * p.payout), 2),
                )
            )
        # quarterly: Q3FY25 .. Q2FY27
        w = [0.235, 0.245, 0.255, 0.265]
        ends = {1: (6, 30), 2: (9, 30), 3: (12, 31), 4: (3, 31)}
        quarters: list[QuarterlyFinancials] = []

        def mkq(fy: int, q: int, revenue: float, margin: float, debt: float) -> QuarterlyFinancials:
            ebit = revenue * margin
            interest = 0.0 if lender else debt * 0.085 / 4
            pbt = ebit - interest
            np_ = pbt * 0.75 if pbt > 0 else pbt
            m, d = ends[q]
            yr = 2000 + fy - 1 if q in (1, 2, 3) else 2000 + fy
            return QuarterlyFinancials(
                quarter=f"Q{q}FY{fy}", period_end=date(yr, m, d), revenue=round(revenue, 2),
                ebit=round(ebit, 2), net_profit=round(np_, 2), eps=round(np_ / p.shares_cr, 2),
            )

        fy25, fy26 = annual[4], annual[5]
        for q in (3, 4):
            quarters.append(mkq(25, q, fy25.revenue * w[q - 1] * (1 + rng.normal(0, 0.01)), margins[4], fy25.total_debt))
        fy26_q = []
        for q in (1, 2, 3, 4):
            qq = mkq(26, q, fy26.revenue * w[q - 1] * (1 + rng.normal(0, 0.01)), margins[5], fy26.total_debt)
            fy26_q.append(qq)
            quarters.append(qq)
        for q in (1, 2):
            g = p.rev_cagr + p.recent_shift + rng.normal(0, 0.015)
            m27 = margins[5] + p.margin_drift + p.recent_shift * 0.25
            quarters.append(mkq(27, q, fy26_q[q - 1].revenue * (1 + g), m27, fy26.total_debt))
        return annual, quarters

    def _earnings_anchor(self, p: Profile, annual: list[AnnualFinancials], ttm_eps: float) -> np.ndarray:
        """Daily log 'earnings power' interpolated between fiscal-year-end EPS points, so that
        prices follow fundamentals and historical P/E ratios stay coherent."""
        floor = lambda eps, rev: max(eps, rev / p.shares_cr * 0.02)  # noqa: E731
        pts = [(date(a.fiscal_year, 3, 31), floor(a.eps, a.revenue)) for a in annual]
        pts.append((END_DATE, floor(ttm_eps, annual[-1].revenue)))
        xs = np.array([d.toordinal() for d, _ in pts], dtype=float)
        ys = np.log([v for _, v in pts])
        t = np.array([d.toordinal() for d in self.dates], dtype=float)
        return np.interp(t, xs, ys)

    def _gen_prices(self, p: Profile, target: float, annual: list[AnnualFinancials], ttm_eps: float) -> tuple[list[Candle], list[Candle]]:
        rng = np.random.default_rng(_seed(p.symbol, "px"))
        n = N_DAYS
        sd = p.vol / np.sqrt(252)
        anchor = self._earnings_anchor(p, annual, ttm_eps)
        pats = set(p.patterns)
        if pats & {"value", "value_trap", "downtrend", "distribution"}:
            rerate = -np.log(1.5)  # multiple has compressed: cheaper than its own history
        else:
            rerate = float(rng.normal(0.0, 0.2))
        mkt = self.market_r - self.market_r.mean() + 0.02 / 252
        idio = rng.normal(0.0, sd, n)
        idio -= idio.mean()
        r = p.beta * mkt + idio + np.diff(anchor, prepend=anchor[0]) + rerate / n
        vol_mult = np.ones(n)
        deliv = np.clip(rng.normal(0.46, 0.06, n), 0.15, 0.85)

        if "accumulation" in pats:
            k = 20
            r[-k:] = rng.normal(0.0006, sd * 0.3, k) + 0.3 * self.market_r[-k:]
            vol_mult[-k:] = np.linspace(1.3, 2.6, k)
            deliv[-k:] = np.linspace(0.52, 0.71, k) + rng.normal(0, 0.015, k)
        if "breakout" in pats:
            seg = r[-45:-2]
            seg = rng.normal(0, sd * 0.3, seg.size)
            r[-45:-2] = seg - seg.mean()
            r[-60:-45] = np.abs(r[-60:-45]) * 0.6
            r[-2], r[-1] = 0.034, 0.024
            vol_mult[-2], vol_mult[-1] = 2.9, 2.3
            deliv[-2:] = [0.58, 0.61]
        if "distribution" in pats:
            k = 25
            r[-k:] = rng.normal(-0.004, sd * 0.8, k)
            vol_mult[-k:] = np.where(r[-k:] < 0, 1.9, 1.1)
            deliv[-k:] = np.linspace(0.40, 0.24, k)
        if "downtrend" in pats:
            r[-120:] += -0.0025
        if "turnaround" in pats:
            r[-120:] += 0.002
        if "value_trap" in pats:
            r[-200:] += -0.0012
        if "retail_frenzy" in pats:
            r[-1] = 0.081
            vol_mult[-1] = 4.5
            deliv[-1] = 0.16
        if "spoof" in pats:
            vol_mult[-1] = 1.6

        start = 0
        if p.listing_date:
            start = next((i for i, d in enumerate(self.dates) if d >= p.listing_date), 0)
        end = n
        if p.delisted_on:
            end = next((i for i, d in enumerate(self.dates) if d >= p.delisted_on), n)
            if p.symbol == "DELTX":
                r[end - 60:end] = rng.normal(-0.02, sd, 60)

        logp = np.cumsum(r[start:end])
        if "breakout" in pats:  # guarantee the final close clears the prior 40-session high
            prior_max = logp[-42:-2].max()
            if logp[-1] < prior_max + 0.02:
                logp[-1] = prior_max + 0.02 + 0.001
        if p.delisted_on:
            scale = target / np.exp(logp[-1]) * (0.3 if p.symbol == "DELTX" else 1.0)
        else:
            scale = target / np.exp(logp[-1])
        closes = np.exp(logp) * scale
        m = closes.size
        dates = self.dates[start:end]

        avg_shares = (target * p.shares_cr * 1e7 * p.turnover) / target
        base_vol = avg_shares * np.exp(rng.normal(0, 0.3, m))
        rr = np.diff(np.log(closes), prepend=np.log(closes[0]))
        base_vol *= 1 + 0.8 * np.abs(rr) / sd
        base_vol *= vol_mult[start:end]
        dv = deliv[start:end]

        daily: list[Candle] = []
        prev = closes[0] * np.exp(-rr[0])
        for i in range(m):
            c = closes[i]
            o = prev * np.exp(rng.normal(0, sd * 0.25))
            hi = max(o, c) * np.exp(abs(rng.normal(0, sd * 0.45)))
            lo = min(o, c) * np.exp(-abs(rng.normal(0, sd * 0.45)))
            v = float(base_vol[i])
            daily.append(Candle(t=_at(dates[i], 15, 30), o=o, h=hi, l=lo, c=c, v=round(v), delivery_qty=round(v * dv[i])))
            prev = c

        intraday: list[Candle] = []
        if p.delisted_on is None:
            last = daily[-1]
            intraday = self._gen_intraday(p, last, sd, rng)
            daily[-1] = Candle(
                t=last.t, o=intraday[0].o, h=max(b.h for b in intraday), l=min(b.l for b in intraday),
                c=intraday[-1].c, v=sum(b.v for b in intraday), delivery_qty=last.delivery_qty,
            )
        return daily, intraday

    def _gen_intraday(self, p: Profile, day: Candle, sd: float, rng: np.random.Generator) -> list[Candle]:
        k = 75
        lo_, lc = np.log(day.o), np.log(day.c)
        steps = rng.normal(0, sd / np.sqrt(k) * 1.1, k)
        walk = np.cumsum(steps)
        bridge = walk - np.linspace(0, 1, k) * walk[-1]
        path = lo_ + (lc - lo_) * np.linspace(1 / k, 1, k) + bridge
        if "retail_frenzy" in p.patterns:
            path = lo_ + (lc - lo_) * np.sqrt(np.linspace(1 / k, 1, k)) + bridge * 0.5
        path[-1] = lc
        t = np.arange(k)
        shape = 1 + 1.6 * np.exp(-t / 7) + 1.1 * np.exp(-(k - 1 - t) / 6)
        if "accumulation" in p.patterns:
            shape *= np.linspace(0.8, 1.4, k)
        vols = day.v * shape / shape.sum()
        bars: list[Candle] = []
        prev = day.o
        session = day.t.date()
        for i in range(k):
            c = float(np.exp(path[i]))
            hi = max(prev, c) * np.exp(abs(rng.normal(0, sd / np.sqrt(k) * 0.5)))
            lo = min(prev, c) * np.exp(-abs(rng.normal(0, sd / np.sqrt(k) * 0.5)))
            ts = _at(session, 9, 15) + timedelta(minutes=5 * i)
            bars.append(Candle(t=ts, o=prev, h=hi, l=lo, c=c, v=round(float(vols[i]))))
            prev = c
        return bars

    def _gen_shareholding(self, p: Profile) -> list[Shareholding]:
        qs = ["Q3FY25", "Q4FY25", "Q1FY26", "Q2FY26", "Q3FY26", "Q4FY26", "Q1FY27", "Q2FY27"]
        out = []
        for i, q in enumerate(qs):
            back = len(qs) - 1 - i
            pr = max(0.0, p.promoter - p.promoter_trend * back)
            fii = max(0.0, p.fii - p.fii_trend * back)
            dii = max(0.0, p.dii - p.dii_trend * back)
            pledge = max(0.0, p.pledge - (2.0 * back if "Promoter pledge rising" in (p.qual or {}).get("governance_flags", []) else 0))
            out.append(
                Shareholding(
                    quarter=q, promoter_pct=round(pr, 2), promoter_pledged_pct=round(pledge, 2),
                    fii_pct=round(fii, 2), dii_pct=round(dii, 2),
                    public_pct=round(max(0.0, 100 - pr - fii - dii), 2),
                )
            )
        return out

    def _gen_quote_and_book(self, p: Profile, daily: list[Candle], intraday: list[Candle]) -> tuple[Quote, list[OrderBookSnapshot]]:
        rng = np.random.default_rng(_seed(p.symbol, "book"))
        last, prev = daily[-1], daily[-2]
        tv = sum(b.v * (b.h + b.l + b.c) / 3 for b in intraday)
        vwap = tv / last.v
        pats = set(p.patterns)
        depth = last.v * 0.18
        ratio = float(np.exp(rng.normal(0, 0.25)))
        jitter = float(np.exp(rng.normal(0, 0.12)))
        if "accumulation" in pats:
            ratio = 2.4 * jitter
        elif "breakout" in pats:
            ratio = 1.7 * jitter
        elif "distribution" in pats or "downtrend" in pats:
            ratio = 0.45 * jitter
        elif "retail_frenzy" in pats:
            ratio = 1.5 * jitter
        buy_qty = depth * ratio / (1 + ratio) * 2
        sell_qty = depth * 2 - buy_qty
        avg_order = {"large": 180, "mid": 120, "small": 90, "micro": 60}[p.tier]
        if "retail_frenzy" in pats:
            buy_orders = int(buy_qty / 12)  # thousands of tiny orders
        elif "accumulation" in pats:
            buy_orders = int(buy_qty / (avg_order * 3))  # fewer, larger orders
        else:
            buy_orders = int(buy_qty / avg_order * float(np.exp(rng.normal(0, 0.2))))
        sell_orders = int(sell_qty / avg_order * float(np.exp(rng.normal(0, 0.2))))
        spread = last.c * SPREAD_BPS[p.tier] / 1e4
        closes = [c.c for c in daily]
        hist = daily[-251:-1]
        quote = Quote(
            symbol=p.symbol,
            timestamp=last.t,
            ltp=round(last.c, 2),
            prev_close=round(prev.c, 2),
            open=round(last.o, 2),
            high=round(last.h, 2),
            low=round(last.l, 2),
            volume=last.v,
            traded_value=round(tv, 2),
            vwap=round(vwap, 2),
            buy_qty=round(buy_qty),
            sell_qty=round(sell_qty),
            buy_orders=max(1, buy_orders),
            sell_orders=max(1, sell_orders),
            bid=round(last.c - spread / 2, 2),
            ask=round(last.c + spread / 2, 2),
            delivery_qty=prev.delivery_qty,
            avg_volume_20=float(np.mean([c.v for c in daily[-21:-1]])),
            week52_high=round(max(c.h for c in hist) if hist else max(closes), 2),
            week52_low=round(min(c.l for c in hist) if hist else min(closes), 2),
        )
        book: list[OrderBookSnapshot] = []
        session = last.t.date()
        level = 1.0
        for i in range(25):
            level *= float(np.exp(rng.normal(0, 0.06)))
            tb = buy_qty * level * (0.75 + 0.25 * i / 24)
            ts = sell_qty * level * (0.75 + 0.25 * i / 24) * float(np.exp(rng.normal(0, 0.05)))
            bid5, ask5 = tb * 0.09, ts * 0.09
            traded = last.v / 25 * float(np.exp(rng.normal(0, 0.25)))
            if "spoof" in pats and i in (11, 12, 18):
                bid5 *= 9.0
                tb *= 2.6
            if "spoof" in pats and i in (13, 19):
                traded *= 0.3
            px = intraday[min(74, i * 3)].c
            book.append(
                OrderBookSnapshot(
                    t=_at(session, 9, 15) + timedelta(minutes=15 * i),
                    best_bid=round(px - spread / 2, 2), best_ask=round(px + spread / 2, 2),
                    bid_qty_top5=round(bid5), ask_qty_top5=round(ask5),
                    total_buy_qty=round(tb), total_sell_qty=round(ts), traded_qty_since_last=round(traded),
                )
            )
        return quote, book

    # ------------------------------------------------------------ interface
    def all_companies(self) -> list[Company]:
        return [s.company for s in self._stocks.values()]

    def universe(self, as_of: date | None = None) -> list[Company]:
        as_of = as_of or END_DATE
        out = []
        for s in self._stocks.values():
            c = s.company
            if c.listing_date and c.listing_date > as_of:
                continue
            if c.delisted_on and c.delisted_on <= as_of:
                continue
            out.append(c)
        return out

    def _get(self, symbol: str) -> _StockData | None:
        return self._stocks.get(symbol.upper())

    def quote(self, symbol: str):
        s = self._get(symbol)
        if s is None:
            return None, self.unavailable(DataKind.QUOTE, f"Unknown symbol {symbol}")
        if s.quote is None:
            return None, self.unavailable(DataKind.QUOTE, f"{symbol} was delisted on {s.company.delisted_on}")
        return s.quote, self._meta(DataKind.QUOTE, s.quote.timestamp)

    def daily_candles(self, symbol: str):
        s = self._get(symbol)
        if s is None:
            return [], self.unavailable(DataKind.DAILY, f"Unknown symbol {symbol}")
        return s.daily, self._meta(DataKind.DAILY, s.daily[-1].t)

    def intraday_candles(self, symbol: str):
        s = self._get(symbol)
        if s is None or not s.intraday:
            return [], self.unavailable(DataKind.INTRADAY, "No intraday data")
        return s.intraday, self._meta(DataKind.INTRADAY, s.intraday[-1].t + timedelta(minutes=5))

    def order_book_history(self, symbol: str):
        s = self._get(symbol)
        if s is None or not s.book:
            return [], self.unavailable(DataKind.ORDER_BOOK, "No order book data")
        return s.book, self._meta(DataKind.ORDER_BOOK, s.book[-1].t)

    def annual_financials(self, symbol: str):
        s = self._get(symbol)
        if s is None:
            return [], self.unavailable(DataKind.FINANCIALS, f"Unknown symbol {symbol}")
        return s.annual, self._meta(DataKind.FINANCIALS, _at(date(2026, 5, 30), 18, 0))

    def quarterly_financials(self, symbol: str):
        s = self._get(symbol)
        if s is None:
            return [], self.unavailable(DataKind.FINANCIALS, f"Unknown symbol {symbol}")
        return s.quarterly, self._meta(DataKind.FINANCIALS, _at(date(2026, 11, 14), 18, 0))

    def shareholding(self, symbol: str):
        s = self._get(symbol)
        if s is None:
            return [], self.unavailable(DataKind.SHAREHOLDING, f"Unknown symbol {symbol}")
        return s.shareholding, self._meta(DataKind.SHAREHOLDING, _at(date(2026, 10, 21), 18, 0))

    def qualitative(self, symbol: str) -> Qualitative:
        s = self._get(symbol)
        return s.qual if s else Qualitative()

    # ---- indices
    @cached_property
    def _index_series(self) -> dict[str, np.ndarray]:
        defs = {
            "NIFTY 50": (NIFTY50, 1000.0),
            "BANK NIFTY": (BANK_INDEX, 1000.0),
            "SENSEX": (SENSEX, 1000.0),
            "NIFTY NEXT 50": (NEXT50, 1000.0),
            "NIFTY MIDCAP 150": (MIDCAP, 1000.0),
            "NIFTY SMALLCAP 250": (SMALLCAP, 1000.0),
        }
        # All sample indices start at 1,000 points so that they cannot be mistaken for real index levels.
        out = {}
        for name, (members, base) in defs.items():
            rets = np.zeros(N_DAYS)
            wsum = np.zeros(N_DAYS)
            for sym in members:
                s = self._stocks[sym]
                closes = np.array([c.c for c in s.daily])
                w = closes[-1] * s.profile.shares_cr * s.profile.ff / 100
                r = np.diff(closes) / closes[:-1]
                off = N_DAYS - closes.size
                rets[off + 1:] += w * r
                wsum[off + 1:] += w
            idx_r = np.divide(rets, wsum, out=np.zeros_like(rets), where=wsum > 0)
            out[name] = base * np.cumprod(1 + idx_r)
        return out

    def index_daily(self, name: str):
        series = self._index_series.get(name)
        if series is None:
            return [], self.unavailable(DataKind.INDICES, f"Unknown index {name}")
        candles = []
        prev = series[0]
        for d, c in zip(self.dates, series):
            hi, lo = max(prev, c) * 1.002, min(prev, c) * 0.998
            candles.append(Candle(t=_at(d, 15, 30), o=prev, h=hi, l=lo, c=float(c), v=0))
            prev = c
        return candles, self._meta(DataKind.INDICES)

    def indices(self):
        out = []
        for name, s in self._index_series.items():
            out.append(
                IndexQuote(
                    name=name, value=round(float(s[-1]), 2), prev_close=round(float(s[-2]), 2),
                    change_pct=round(float((s[-1] / s[-2] - 1) * 100), 2),
                    history=[round(float(x), 2) for x in s[-90:]],
                )
            )
        return out, self._meta(DataKind.INDICES)

    def breadth(self):
        from app.analytics.indicators import ema

        adv = dec = unch = above50 = above200 = hi52 = lo52 = 0
        vol = val = 0.0
        uni = self.universe()
        for c in uni:
            s = self._stocks[c.symbol]
            q = s.quote
            chg = q.ltp - q.prev_close
            adv += chg > 0
            dec += chg < 0
            unch += chg == 0
            closes = [x.c for x in s.daily]
            if q.ltp > ema(closes, 50)[-1]:
                above50 += 1
            if len(closes) >= 200 and q.ltp > ema(closes, 200)[-1]:
                above200 += 1
            hi52 += q.week52_high is not None and q.high >= q.week52_high
            lo52 += q.week52_low is not None and q.low <= q.week52_low
            vol += q.volume
            val += q.traded_value
        n = max(1, len(uni))
        b = Breadth(
            advancers=adv, decliners=dec, unchanged=unch,
            pct_above_ema50=round(above50 / n * 100, 1), pct_above_ema200=round(above200 / n * 100, 1),
            new_highs_52w=hi52, new_lows_52w=lo52, total_volume=vol, total_traded_value=val,
        )
        return b, self._meta(DataKind.QUOTE)

    # ---- events & announcements
    def events(self):
        out: list[MarketEvent] = []
        uni = [c for c in self.universe()]
        for i, c in enumerate(sorted(uni, key=lambda x: x.symbol)):
            d = date(2027, 1, 12) + timedelta(days=(i * 37) % 33)
            out.append(MarketEvent(date=d, symbol=c.symbol, kind="results", title=f"{c.name}: Q3FY27 results (sample date)"))
        extra = [
            (date(2026, 12, 9), "KADEF", "board_meeting", "Board meeting to consider fund raise (sample)"),
            (date(2026, 12, 11), "KESFM", "dividend", "Interim dividend record date (sample)"),
            (date(2026, 12, 14), "TINDL", "results", "Delayed Q2FY27 results expected (sample)"),
            (date(2026, 12, 16), "ANDLG", "agm", "Analyst day (sample)"),
            (date(2026, 12, 18), "NIVEL", "board_meeting", "Board meeting on capacity expansion (sample)"),
        ]
        for d, sym, kind, title in extra:
            out.append(MarketEvent(date=d, symbol=sym, kind=kind, title=title))
        out.sort(key=lambda e: e.date)
        return out, self._meta(DataKind.ANNOUNCEMENTS)

    def announcements(self):
        a = [
            ("2026-12-04 16:10", "KADEF", "institutional", "Bulk deal: Sample Mutual Fund A bought 0.8% of equity", "Disclosed bulk deal, average price near day's VWAP."),
            ("2026-12-03 17:30", "BETAC", "institutional", "Block deal: Sample Insurance Co bought 1.1% of equity", None),
            ("2026-12-02 12:05", "NIVEL", "corporate", "Order win worth Rs 1,250 crore (sample)", None),
            ("2026-12-01 19:00", "KOSAG", "insider", "Promoter pledge increased to 24% of holding", "Pledge has risen for six straight quarters."),
            ("2026-11-28 18:45", "TINDL", "insider", "Promoter pledged additional shares", None),
            ("2026-11-27 10:15", "TINDL", "corporate", "Intimation of delay in financial results", None),
            ("2026-11-26 15:50", "TAPEN", "insider", "Promoter bought 0.2% from the open market", None),
            ("2026-11-25 16:30", "MORST", "institutional", "Bulk deal: Sample Foreign Fund B sold 1.2% of equity", None),
            ("2026-11-20 11:00", "CRSTL", "corporate", "Order win from a municipal corporation (sample)", None),
            ("2026-11-14 18:00", "ARVEX", "results", "Q2FY27 results declared", None),
            ("2026-11-12 18:00", "NIVEL", "results", "Q2FY27 results declared", None),
            ("2026-11-10 18:00", "KOSAG", "results", "Q2FY27 results declared: margin contraction", None),
        ]
        out = [
            Announcement(timestamp=datetime.strptime(ts, "%Y-%m-%d %H:%M").replace(tzinfo=IST), symbol=s, category=cat, title=t, detail=d)
            for ts, s, cat, t, d in a
        ]
        return out, self._meta(DataKind.ANNOUNCEMENTS, out[0].timestamp)
