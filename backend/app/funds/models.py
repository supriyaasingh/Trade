"""Mutual fund domain models."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class Fund(BaseModel):
    code: str  # AMFI scheme code (or a sample code)
    name: str
    amc: str
    category: str  # e.g. "Large Cap Fund"
    asset_class: str  # Equity / Debt / Hybrid / Solution Oriented / Other
    plan: str | None = None  # Direct / Regular
    option: str | None = None  # Growth / IDCW
    isins: list[str] = Field(default_factory=list)
    latest_nav: float | None = None
    nav_date: date | None = None
    expense_ratio_pct: float | None = None
    aum_cr: float | None = None
    benchmark: str | None = None
    inception: date | None = None


class NavPoint(BaseModel):
    d: date
    nav: float


class FundHolding(BaseModel):
    name: str
    asset_class: str  # equity / debt / cash / other
    weight_pct: float
    sector: str | None = None
    isin: str | None = None
    symbol: str | None = None  # NSE symbol when the holding is a listed stock
    rating: str | None = None  # credit rating for debt instruments
