"""Shared stores used by the unified market data service.

* :class:`TickStore` keeps the latest streamed tick per symbol and fans updates out to
  Server-Sent-Event subscribers (the browser never talks to a broker directly).
* :class:`CandleStore` persists historical candles so history is fetched once and then
  extended incrementally, which keeps us well inside broker rate limits.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections import deque
from datetime import datetime, timezone

from app.core.db import Database
from app.core.models import Candle

IST_OFFSET = 19800


class TickStore:
    def __init__(self, maxlen_orders: int = 200):
        self._lock = threading.Lock()
        self._ticks: dict[str, dict] = {}
        self._subs: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = []
        self.orders: deque[dict] = deque(maxlen=maxlen_orders)

    def update(self, symbol: str, tick: dict) -> None:
        tick = dict(tick, symbol=symbol, received_at=time.time())
        with self._lock:
            self._ticks[symbol] = tick
            subs = list(self._subs)
        self._publish(subs, {"type": "tick", "data": tick})

    def order_update(self, order: dict) -> None:
        self.orders.appendleft(order)
        with self._lock:
            subs = list(self._subs)
        self._publish(subs, {"type": "order", "data": order})

    def get(self, symbol: str, max_age_s: float | None = None) -> dict | None:
        with self._lock:
            t = self._ticks.get(symbol)
        if t and max_age_s is not None and time.time() - t["received_at"] > max_age_s:
            return None
        return t

    def snapshot(self) -> dict[str, dict]:
        with self._lock:
            return dict(self._ticks)

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        with self._lock:
            self._subs.append((asyncio.get_running_loop(), q))
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            self._subs = [(lp, x) for lp, x in self._subs if x is not q]

    @staticmethod
    def _publish(subs, msg: dict) -> None:
        for loop, q in subs:
            def put(q=q):
                if not q.full():  # slow consumers drop messages instead of blocking the feed
                    q.put_nowait(msg)
            try:
                loop.call_soon_threadsafe(put)
            except RuntimeError:  # loop closed
                pass


class CandleStore:
    def __init__(self, db: Database, source: str):
        self.db = db
        self.source = source

    def upsert(self, symbol: str, interval: str, candles: list[Candle]) -> None:
        if not candles:
            return
        rows = [(self.source, symbol, interval, int(c.t.timestamp()), c.o, c.h, c.l, c.c, c.v) for c in candles]
        with self.db.tx() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO candles (source, symbol, interval, t, o, h, l, c, v) VALUES (?,?,?,?,?,?,?,?,?)", rows)

    def load(self, symbol: str, interval: str, since_ts: int | None = None) -> list[Candle]:
        sql = "SELECT t, o, h, l, c, v FROM candles WHERE source=? AND symbol=? AND interval=?"
        args: tuple = (self.source, symbol, interval)
        if since_ts is not None:
            sql += " AND t >= ?"
            args += (since_ts,)
        rows = self.db.query(sql + " ORDER BY t", args)
        return [Candle(t=datetime.fromtimestamp(r["t"], timezone.utc), o=r["o"], h=r["h"], l=r["l"], c=r["c"], v=r["v"]) for r in rows]

    def last_ts(self, symbol: str, interval: str) -> int | None:
        r = self.db.query("SELECT MAX(t) AS t FROM candles WHERE source=? AND symbol=? AND interval=?", (self.source, symbol, interval))
        return r[0]["t"] if r and r[0]["t"] is not None else None
