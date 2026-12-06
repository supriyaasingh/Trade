"""Instrument master: normalises app symbols <-> Kite 'EXCHANGE:TRADINGSYMBOL' keys <-> instrument tokens."""

from __future__ import annotations

import threading
import time

# App index names -> Kite instrument keys
INDEX_KEYS = {
    "NIFTY 50": "NSE:NIFTY 50",
    "BANK NIFTY": "NSE:NIFTY BANK",
    "NIFTY NEXT 50": "NSE:NIFTY NEXT 50",
    "SENSEX": "BSE:SENSEX",
    "NIFTY 100": "NSE:NIFTY 100",
    "NIFTY 200": "NSE:NIFTY 200",
    "NIFTY 500": "NSE:NIFTY 500",
    "NIFTY MIDCAP 100": "NSE:NIFTY MIDCAP 100",
    "NIFTY SMALLCAP 100": "NSE:NIFTY SMLCAP 100",
    "NIFTY IT": "NSE:NIFTY IT",
    "NIFTY PHARMA": "NSE:NIFTY PHARMA",
    "NIFTY AUTO": "NSE:NIFTY AUTO",
    "NIFTY FMCG": "NSE:NIFTY FMCG",
    "NIFTY METAL": "NSE:NIFTY METAL",
}


def normalise_symbol(s: str) -> str:
    """'nse:infy', 'INFY-EQ', ' infy ' -> 'INFY'."""
    s = s.strip().upper()
    if ":" in s:
        s = s.split(":", 1)[1]
    if s.endswith("-EQ"):
        s = s[:-3]
    return s


class InstrumentMaster:
    """Loaded from Kite's daily instrument dump (refreshed after ``ttl_s``)."""

    def __init__(self, loader, ttl_s: float = 12 * 3600):
        self._loader = loader  # () -> list[dict] rows of the instrument CSV
        self._ttl = ttl_s
        self._lock = threading.Lock()
        self._loaded_at = 0.0
        self.by_key: dict[str, dict] = {}
        self.by_token: dict[int, dict] = {}

    def _ensure(self) -> None:
        with self._lock:
            if self.by_key and time.monotonic() - self._loaded_at < self._ttl:
                return
            by_key, by_token = {}, {}
            for r in self._loader():
                if r.get("segment") not in ("NSE", "BSE", "INDICES") or (r.get("segment") != "INDICES" and r.get("instrument_type") != "EQ"):
                    continue
                row = {"token": int(r["instrument_token"]), "exchange": r["exchange"], "tradingsymbol": r["tradingsymbol"],
                       "name": r.get("name") or r["tradingsymbol"], "tick_size": float(r.get("tick_size") or 0.05),
                       "segment": r["segment"]}
                key = f"{r['exchange']}:{r['tradingsymbol']}"
                by_key[key] = row
                by_token[row["token"]] = row
            self.by_key, self.by_token = by_key, by_token
            self._loaded_at = time.monotonic()

    def key_for(self, symbol: str, exchange: str = "NSE") -> str:
        if symbol in INDEX_KEYS:
            return INDEX_KEYS[symbol]
        return f"{exchange}:{normalise_symbol(symbol)}"

    def lookup(self, symbol: str, exchange: str = "NSE") -> dict | None:
        self._ensure()
        row = self.by_key.get(self.key_for(symbol, exchange))
        if row is None and exchange == "NSE" and symbol not in INDEX_KEYS:
            row = self.by_key.get(self.key_for(symbol, "BSE"))
        return row

    def token(self, symbol: str, exchange: str = "NSE") -> int | None:
        r = self.lookup(symbol, exchange)
        return r["token"] if r else None

    def symbol_for_token(self, token: int) -> str | None:
        self._ensure()
        r = self.by_token.get(token)
        if not r:
            return None
        key = f"{r['exchange']}:{r['tradingsymbol']}"
        for name, k in INDEX_KEYS.items():
            if k == key:
                return name
        return r["tradingsymbol"]
