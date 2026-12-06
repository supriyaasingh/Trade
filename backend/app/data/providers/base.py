"""Market data provider interface.

Implement this for a licensed data vendor (exchange feed, broker API, fundamentals vendor).
Each method returns data together with a :class:`DataMeta` describing source, status and
timestamp, so the UI can always show whether a value is live, delayed, end-of-day, sample or
unavailable. A provider that cannot supply something must return an empty value with status
``unavailable``. It must never fill the gap with simulated numbers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from app.core.datastatus import DataKind, DataMeta, DataStatus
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


class MarketDataProvider(ABC):
    name: str = "abstract"

    # ---- reference data -------------------------------------------------
    @abstractmethod
    def universe(self, as_of: date | None = None) -> list[Company]:
        """Companies listed on ``as_of`` (point-in-time, so delisted names are included
        for dates before their delisting: needed to avoid survivorship bias)."""

    def company(self, symbol: str) -> Company | None:
        symbol = symbol.upper()
        for c in self.universe():
            if c.symbol == symbol:
                return c
        for c in self.all_companies():
            if c.symbol == symbol:
                return c
        return None

    def all_companies(self) -> list[Company]:
        """Every company ever in the dataset, including delisted ones."""
        return self.universe()

    # ---- market data ----------------------------------------------------
    @abstractmethod
    def quote(self, symbol: str) -> tuple[Quote | None, DataMeta]: ...

    @abstractmethod
    def daily_candles(self, symbol: str) -> tuple[list[Candle], DataMeta]: ...

    @abstractmethod
    def intraday_candles(self, symbol: str) -> tuple[list[Candle], DataMeta]: ...

    @abstractmethod
    def order_book_history(self, symbol: str) -> tuple[list[OrderBookSnapshot], DataMeta]: ...

    @abstractmethod
    def indices(self) -> tuple[list[IndexQuote], DataMeta]: ...

    @abstractmethod
    def index_daily(self, name: str) -> tuple[list[Candle], DataMeta]: ...

    @abstractmethod
    def breadth(self) -> tuple[Breadth | None, DataMeta]: ...

    # ---- fundamentals & disclosures --------------------------------------
    @abstractmethod
    def annual_financials(self, symbol: str) -> tuple[list[AnnualFinancials], DataMeta]: ...

    @abstractmethod
    def quarterly_financials(self, symbol: str) -> tuple[list[QuarterlyFinancials], DataMeta]: ...

    @abstractmethod
    def shareholding(self, symbol: str) -> tuple[list[Shareholding], DataMeta]: ...

    def qualitative(self, symbol: str) -> Qualitative:
        return Qualitative()

    @abstractmethod
    def events(self) -> tuple[list[MarketEvent], DataMeta]: ...

    @abstractmethod
    def announcements(self) -> tuple[list[Announcement], DataMeta]: ...

    # ---- helpers --------------------------------------------------------
    def unavailable(self, kind: DataKind, note: str) -> DataMeta:
        return DataMeta(source=self.name, status=DataStatus.UNAVAILABLE, kind=kind, note=note)

    def describe(self) -> dict:
        return {"name": self.name}


def compute_breadth(p: MarketDataProvider, kind_status: DataStatus | None = None) -> tuple[Breadth | None, DataMeta]:
    """Advance/decline, % above EMAs and 52-week highs/lows over the provider's universe, using only
    the provider's own quotes and daily candles."""
    from app.analytics.indicators import ema

    adv = dec = unch = a50 = a200 = hi = lo = 0
    vol = val = 0.0
    as_of, status, n = None, kind_status, 0
    for c in p.universe():
        q, m = p.quote(c.symbol)
        if not q:
            continue
        n += 1
        as_of = max(as_of, m.as_of) if as_of and m.as_of else (m.as_of or as_of)
        status = status or m.status
        adv += q.ltp > q.prev_close
        dec += q.ltp < q.prev_close
        unch += q.ltp == q.prev_close
        closes = [x.c for x in p.daily_candles(c.symbol)[0]]
        a50 += len(closes) >= 50 and q.ltp > ema(closes, 50)[-1]
        a200 += len(closes) >= 200 and q.ltp > ema(closes, 200)[-1]
        hi += bool(q.week52_high and q.high >= q.week52_high)
        lo += bool(q.week52_low and q.low <= q.week52_low)
        vol += q.volume
        val += q.traded_value
    if n == 0:
        return None, p.unavailable(DataKind.QUOTE, "No quotes available to compute breadth")
    return (Breadth(advancers=adv, decliners=dec, unchanged=unch, pct_above_ema50=a50 / n * 100, pct_above_ema200=a200 / n * 100,
                    new_highs_52w=hi, new_lows_52w=lo, total_volume=vol, total_traded_value=val),
            DataMeta(source=p.name, status=status or DataStatus.UNAVAILABLE, kind=DataKind.QUOTE, as_of=as_of))
