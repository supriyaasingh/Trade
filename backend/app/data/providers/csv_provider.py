"""Provider for YOUR OWN licensed end-of-day and fundamentals files (see docs/DATA.md).

Everything it returns is labelled ``end_of_day`` with the file's last date. Live quotes, intraday
candles and order books are reported as ``unavailable``: they are never simulated.
"""

from __future__ import annotations

import csv
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from app.core.datastatus import DataKind, DataMeta, DataStatus
from app.core.models import (
    AnnualFinancials,
    Announcement,
    Breadth,
    Candle,
    Company,
    IndexQuote,
    MarketEvent,
    QuarterlyFinancials,
    Qualitative,
    Quote,
    Shareholding,
)
from app.data.providers.base import MarketDataProvider

IST = timezone(timedelta(hours=5, minutes=30))


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(x: str | None, default: float | None = None) -> float | None:
    if x is None or x.strip() == "":
        return default
    return float(x.replace(",", ""))


def _d(x: str | None) -> date | None:
    return date.fromisoformat(x) if x else None


class CsvProvider(MarketDataProvider):
    def __init__(self, root: Path, source_name: str = "User-supplied licensed EOD files"):
        self.root = Path(root)
        self.name = source_name
        if not (self.root / "companies.csv").exists():
            raise FileNotFoundError(f"{self.root / 'companies.csv'} not found. See docs/DATA.md for the expected layout.")

    def _meta(self, kind: DataKind, as_of: datetime | None, missing: list[str] | None = None, note: str | None = None) -> DataMeta:
        return DataMeta(source=self.name, status=DataStatus.EOD, kind=kind, as_of=as_of, missing=missing or [], note=note)

    def describe(self) -> dict:
        return {"name": self.name, "status": DataStatus.EOD.value, "root": str(self.root)}

    @lru_cache(maxsize=1)
    def all_companies(self) -> list[Company]:  # type: ignore[override]
        out = []
        for r in _rows(self.root / "companies.csv"):
            out.append(Company(
                symbol=r["symbol"].upper(), name=r["name"], exchange=r.get("exchange") or "NSE", sector=r["sector"],
                industry=r.get("industry") or r["sector"], cap_tier=r.get("cap_tier") or "mid",
                indices=[x.strip() for x in (r.get("indices") or "").split(";") if x.strip()],
                shares_outstanding=_f(r["shares_outstanding"]), free_float_pct=_f(r.get("free_float_pct"), 50.0),
                listing_date=_d(r.get("listing_date")), delisted_on=_d(r.get("delisted_on")),
            ))
        return out

    def universe(self, as_of: date | None = None) -> list[Company]:
        as_of = as_of or date.today()
        return [c for c in self.all_companies()
                if (not c.listing_date or c.listing_date <= as_of) and (not c.delisted_on or c.delisted_on > as_of)]

    @lru_cache(maxsize=4096)
    def _daily(self, symbol: str) -> tuple[Candle, ...]:
        out = []
        for r in _rows(self.root / "daily" / f"{symbol}.csv"):
            out.append(Candle(t=datetime.combine(_d(r["date"]), datetime.min.time(), IST).replace(hour=15, minute=30),
                              o=_f(r["open"]), h=_f(r["high"]), l=_f(r["low"]), c=_f(r["close"]), v=_f(r["volume"], 0.0),
                              delivery_qty=_f(r.get("delivery_qty"))))
        return tuple(sorted(out, key=lambda c: c.t))

    def daily_candles(self, symbol: str):
        d = list(self._daily(symbol.upper()))
        if not d:
            return [], self.unavailable(DataKind.DAILY, "No daily file")
        return d, self._meta(DataKind.DAILY, d[-1].t)

    def quote(self, symbol: str):
        d = list(self._daily(symbol.upper()))
        if len(d) < 2:
            return None, self.unavailable(DataKind.QUOTE, "No daily data")
        last, prev = d[-1], d[-2]
        hist = d[-251:-1]
        q = Quote(
            symbol=symbol.upper(), timestamp=last.t, ltp=last.c, prev_close=prev.c, open=last.o, high=last.h, low=last.l,
            volume=last.v, traded_value=last.v * (last.h + last.l + last.c) / 3, vwap=(last.h + last.l + last.c) / 3,
            buy_qty=0, sell_qty=0, buy_orders=0, sell_orders=0, bid=last.c, ask=last.c, delivery_qty=prev.delivery_qty,
            avg_volume_20=sum(c.v for c in d[-21:-1]) / max(1, len(d[-21:-1])),
            week52_high=max(c.h for c in hist) if hist else None, week52_low=min(c.l for c in hist) if hist else None,
        )
        return q, self._meta(DataKind.QUOTE, last.t, ["order_book", "bid_ask", "vwap (approximated by typical price)"],
                             "End-of-day close, not a live quote. Order book data is not available from EOD files.")

    def intraday_candles(self, symbol: str):
        return [], self.unavailable(DataKind.INTRADAY, "Intraday data requires a licensed live or delayed feed.")

    def order_book_history(self, symbol: str):
        return [], self.unavailable(DataKind.ORDER_BOOK, "Order book data requires a licensed market-depth feed.")

    def annual_financials(self, symbol: str):
        rows = _rows(self.root / "annual" / f"{symbol.upper()}.csv")
        out = [AnnualFinancials(**{k: (int(v) if k == "fiscal_year" else _f(v, 0.0)) for k, v in r.items() if k in AnnualFinancials.model_fields}) for r in rows]
        out.sort(key=lambda a: a.fiscal_year)
        return out, (self._meta(DataKind.FINANCIALS, None) if out else self.unavailable(DataKind.FINANCIALS, "No annual file"))

    def quarterly_financials(self, symbol: str):
        rows = _rows(self.root / "quarterly" / f"{symbol.upper()}.csv")
        out = [QuarterlyFinancials(quarter=r["quarter"], period_end=_d(r["period_end"]), revenue=_f(r["revenue"]),
                                   ebit=_f(r["ebit"]), net_profit=_f(r["net_profit"]), eps=_f(r["eps"])) for r in rows]
        out.sort(key=lambda q: q.period_end)
        return out, (self._meta(DataKind.FINANCIALS, None) if out else self.unavailable(DataKind.FINANCIALS, "No quarterly file"))

    def shareholding(self, symbol: str):
        rows = _rows(self.root / "shareholding" / f"{symbol.upper()}.csv")
        out = [Shareholding(quarter=r["quarter"], promoter_pct=_f(r["promoter_pct"]), promoter_pledged_pct=_f(r.get("promoter_pledged_pct"), 0.0),
                            fii_pct=_f(r["fii_pct"]), dii_pct=_f(r["dii_pct"]), public_pct=_f(r["public_pct"])) for r in rows]
        return out, (self._meta(DataKind.SHAREHOLDING, None) if out else self.unavailable(DataKind.SHAREHOLDING, "No shareholding file"))

    def qualitative(self, symbol: str) -> Qualitative:
        for r in _rows(self.root / "qualitative.csv"):
            if r["symbol"].upper() == symbol.upper():
                return Qualitative(
                    moat_rating=_f(r.get("moat_rating")), industry_outlook=_f(r.get("industry_outlook")),
                    management_rating=_f(r.get("management_rating")),
                    governance_flags=[x.strip() for x in (r.get("governance_flags") or "").split(";") if x.strip()],
                    guidance_note=r.get("guidance_note") or None, earnings_revision_pct=_f(r.get("earnings_revision_pct")),
                    source=r.get("source") or "User analyst input",
                )
        return Qualitative()

    def index_daily(self, name: str):
        rows = _rows(self.root / "indices" / f"{name}.csv")
        if not rows:
            return [], self.unavailable(DataKind.INDICES, f"No file for index {name}")
        out, prev = [], None
        for r in rows:
            c = _f(r["close"])
            o = prev if prev is not None else c
            out.append(Candle(t=datetime.combine(_d(r["date"]), datetime.min.time(), IST).replace(hour=15, minute=30),
                              o=o, h=max(o, c), l=min(o, c), c=c, v=0))
            prev = c
        return out, self._meta(DataKind.INDICES, out[-1].t)

    def indices(self):
        out, as_of = [], None
        for name in ("NIFTY 50", "BANK NIFTY", "SENSEX", "NIFTY NEXT 50"):
            c, meta = self.index_daily(name)
            if len(c) >= 2:
                out.append(IndexQuote(name=name, value=c[-1].c, prev_close=c[-2].c, change_pct=(c[-1].c / c[-2].c - 1) * 100,
                                      history=[x.c for x in c[-90:]]))
                as_of = meta.as_of
        return out, (self._meta(DataKind.INDICES, as_of) if out else self.unavailable(DataKind.INDICES, "No index files"))

    def breadth(self):
        from app.analytics.indicators import ema

        adv = dec = unch = a50 = a200 = hi = lo = 0
        vol = val = 0.0
        uni = self.universe()
        as_of = None
        for c in uni:
            q, m = self.quote(c.symbol)
            if not q:
                continue
            as_of = m.as_of
            adv += q.ltp > q.prev_close
            dec += q.ltp < q.prev_close
            unch += q.ltp == q.prev_close
            closes = [x.c for x in self._daily(c.symbol)]
            a50 += len(closes) >= 50 and q.ltp > ema(closes, 50)[-1]
            a200 += len(closes) >= 200 and q.ltp > ema(closes, 200)[-1]
            hi += bool(q.week52_high and q.high >= q.week52_high)
            lo += bool(q.week52_low and q.low <= q.week52_low)
            vol += q.volume
            val += q.traded_value
        n = max(1, len(uni))
        return Breadth(advancers=adv, decliners=dec, unchanged=unch, pct_above_ema50=a50 / n * 100, pct_above_ema200=a200 / n * 100,
                       new_highs_52w=hi, new_lows_52w=lo, total_volume=vol, total_traded_value=val), self._meta(DataKind.QUOTE, as_of)

    def events(self):
        out = [MarketEvent(date=_d(r["date"]), symbol=r.get("symbol") or None, kind=r["kind"], title=r["title"])
               for r in _rows(self.root / "events.csv")]
        out.sort(key=lambda e: e.date)
        return out, self._meta(DataKind.ANNOUNCEMENTS, None)

    def announcements(self):
        out = [Announcement(timestamp=datetime.fromisoformat(r["timestamp"]), symbol=r["symbol"], category=r["category"],
                            title=r["title"], detail=r.get("detail") or None) for r in _rows(self.root / "announcements.csv")]
        out.sort(key=lambda a: a.timestamp, reverse=True)
        return out, self._meta(DataKind.ANNOUNCEMENTS, out[0].timestamp if out else None)
