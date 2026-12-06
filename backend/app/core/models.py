"""Domain models shared by providers, analytics and the API."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class Company(BaseModel):
    symbol: str
    name: str
    exchange: str = "NSE"
    sector: str
    industry: str
    cap_tier: str  # large / mid / small / micro
    indices: list[str] = Field(default_factory=list)
    shares_outstanding: float | None = None  # number of shares; None when no reference data supplies it
    free_float_pct: float | None = None  # 0-100
    listing_date: date | None = None
    delisted_on: date | None = None  # kept for survivorship-bias-free backtests
    description: str | None = None


class Quote(BaseModel):
    symbol: str
    timestamp: datetime
    ltp: float
    prev_close: float
    open: float
    high: float
    low: float
    volume: float  # traded quantity (shares) today
    traded_value: float  # rupees traded today
    vwap: float
    buy_qty: float  # total pending buy quantity in the order book
    sell_qty: float  # total pending sell quantity in the order book
    buy_orders: int  # number of pending buy orders (order COUNT, not quantity)
    sell_orders: int
    bid: float
    ask: float
    delivery_qty: float | None = None  # previous session's delivery quantity
    avg_volume_20: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None

    @property
    def change_pct(self) -> float:
        return (self.ltp / self.prev_close - 1.0) * 100.0 if self.prev_close else 0.0


class Candle(BaseModel):
    t: datetime
    o: float
    h: float
    l: float  # noqa: E741
    c: float
    v: float
    delivery_qty: float | None = None


class OrderBookSnapshot(BaseModel):
    t: datetime
    best_bid: float
    best_ask: float
    bid_qty_top5: float
    ask_qty_top5: float
    total_buy_qty: float
    total_sell_qty: float
    traded_qty_since_last: float


class AnnualFinancials(BaseModel):
    fiscal_year: int  # e.g. 2026 means FY26 (Apr 2025 - Mar 2026)
    revenue: float
    ebit: float
    net_profit: float
    equity: float
    total_debt: float
    cash: float
    capital_employed: float
    operating_cash_flow: float
    capex: float
    eps: float
    dividend_per_share: float = 0.0


class QuarterlyFinancials(BaseModel):
    quarter: str  # e.g. "Q2FY27"
    period_end: date
    revenue: float
    ebit: float
    net_profit: float
    eps: float


class Shareholding(BaseModel):
    quarter: str
    promoter_pct: float
    promoter_pledged_pct: float  # % of promoter holding that is pledged
    fii_pct: float
    dii_pct: float
    public_pct: float


class Qualitative(BaseModel):
    """Analyst inputs that cannot be computed from numbers. Every field is optional:
    when absent, scores that depend on it are reported as missing, never guessed."""

    moat_rating: float | None = None  # 0-10
    industry_outlook: float | None = None  # 0-10
    management_rating: float | None = None  # 0-10
    governance_flags: list[str] = Field(default_factory=list)
    guidance_note: str | None = None
    earnings_revision_pct: float | None = None  # consensus EPS revision, last 90 days
    source: str | None = None


class IndexQuote(BaseModel):
    name: str
    value: float
    prev_close: float
    change_pct: float
    history: list[float] = Field(default_factory=list)  # recent closes for sparklines


class Breadth(BaseModel):
    advancers: int
    decliners: int
    unchanged: int
    pct_above_ema50: float
    pct_above_ema200: float
    new_highs_52w: int
    new_lows_52w: int
    total_volume: float
    total_traded_value: float


class MarketEvent(BaseModel):
    date: date
    symbol: str | None = None
    kind: str  # results / dividend / board_meeting / agm / macro
    title: str


class Announcement(BaseModel):
    timestamp: datetime
    symbol: str
    category: str  # institutional / insider / bulk_deal / corporate / results
    title: str
    detail: str | None = None
