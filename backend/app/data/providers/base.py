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
