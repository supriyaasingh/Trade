"""Unified market data service.

One place the API uses for market data, whatever the provider:

1. Retrieves data from the configured, authorised provider (sample, CSV or Kite Connect).
2. Normalises symbols (``nse:infy`` / ``INFY-EQ`` -> ``INFY``); Kite tokens are resolved in the provider.
3. Stores historical candles (SQLite) so history is fetched once and extended incrementally.
4. Streams updates to the browser over Server-Sent Events (ticks when a WebSocket feed runs,
   otherwise periodic quote snapshots carrying their true data status).
5. Indicators and 6. predictions are computed downstream from the same snapshots.
7. Every payload carries a timestamp, a data status and a staleness flag.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import Settings
from app.core.datastatus import DataMeta, DataStatus
from app.data.providers.base import MarketDataProvider
from app.data.providers.kite.instruments import normalise_symbol
from app.data.store import TickStore

LIVE_STALE_S = 60.0


def staleness(meta: DataMeta, max_age_s: float = LIVE_STALE_S) -> dict:
    """How fresh a value is, for the UI's stale-data warnings."""
    age = meta.age_seconds()
    if meta.status == DataStatus.UNAVAILABLE:
        return {"level": "unavailable", "age_s": None, "message": meta.note or "Unavailable"}
    if meta.status == DataStatus.SAMPLE:
        return {"level": "sample", "age_s": age, "message": "Sample data: not market data."}
    if meta.status == DataStatus.EOD:
        return {"level": "end_of_day", "age_s": age, "message": "End-of-day data, not live."}
    effective = (age or 0) + (meta.delay_seconds or 0)
    if age is None or effective > max_age_s:
        return {"level": "stale", "age_s": age,
                "message": f"Last update {effective / 60:.0f} min ago. The market may be closed or the feed interrupted."}
    return {"level": "fresh", "age_s": age, "message": "Live"}


class MarketDataService:
    def __init__(self, cfg: Settings, provider: MarketDataProvider, ticks: TickStore):
        self.cfg = cfg
        self.provider = provider
        self.ticks = ticks

    @staticmethod
    def normalise(symbol: str) -> str:
        return normalise_symbol(symbol)

    def live_quote(self, symbol: str) -> dict:
        sym = self.normalise(symbol)
        q, meta = self.provider.quote(sym)
        out = {"symbol": sym, "status": meta.status.value, "source": meta.source,
               "as_of": meta.as_of.isoformat() if meta.as_of else None, "staleness": staleness(meta)}
        if q:
            out.update(ltp=round(q.ltp, 2), prev_close=q.prev_close, change_pct=round(q.change_pct, 2), volume=q.volume,
                       high=q.high, low=q.low, open=q.open, bid=q.bid, ask=q.ask, buy_qty=q.buy_qty, sell_qty=q.sell_qty)
        return out

    def status_report(self) -> dict:
        """Data-health summary for the Settings page."""
        p = self.provider
        rows = []
        idx, m = p.indices()
        rows.append(self._row("Indices", m))
        br, m = p.breadth()
        rows.append(self._row("Quotes and breadth", m))
        uni = p.universe()
        if uni:
            sym = uni[0].symbol
            for label, (_, meta) in (("Daily candles", p.daily_candles(sym)), ("Intraday candles", p.intraday_candles(sym)),
                                     ("Order book", p.order_book_history(sym)), ("Financial statements", p.annual_financials(sym)),
                                     ("Shareholding", p.shareholding(sym))):
                rows.append(self._row(label, meta))
        ev, m = p.events()
        rows.append(self._row("Corporate events", m))
        return {"provider": p.describe(), "checked_at": datetime.now(timezone.utc).isoformat(), "feeds": rows,
                "universe_size": len(uni)}

    @staticmethod
    def _row(label: str, meta: DataMeta) -> dict:
        return {"feed": label, "source": meta.source, "status": meta.status.value,
                "as_of": meta.as_of.isoformat() if meta.as_of else None, "note": meta.note, "missing": meta.missing,
                "staleness": staleness(meta)}
