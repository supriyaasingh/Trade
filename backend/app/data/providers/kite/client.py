"""Kite Connect v3 REST client.

* Every request carries ``X-Kite-Version: 3`` and ``Authorization: token api_key:access_token``.
* Requests are throttled per endpoint family to Kite's published limits (quote 1/s,
  historical 3/s, everything else 10/s) and retried with exponential backoff on 429/5xx and
  network errors.
* A ``TokenException`` (expired or revoked session; tokens expire every morning) clears the stored
  session through ``on_token_error`` and raises :class:`KiteTokenError`. It is never retried.
"""

from __future__ import annotations

import csv
import io
import threading
import time
from datetime import datetime, timedelta
from typing import Callable

import httpx

API_ROOT = "https://api.kite.trade"
LOGIN_URL = "https://kite.zerodha.com/connect/login"

RATE_LIMITS = {"quote": 1.0, "historical": 3.0, "default": 10.0}  # requests per second
QUOTE_BATCH = 500  # max instruments per /quote call
# Max days per historical request, by interval
HISTORY_SPAN = {"minute": 60, "3minute": 100, "5minute": 100, "10minute": 100, "15minute": 200,
                "30minute": 200, "60minute": 400, "day": 2000}


class KiteError(Exception):
    def __init__(self, message: str, status: int | None = None, error_type: str | None = None):
        super().__init__(message)
        self.status = status
        self.error_type = error_type


class KiteTokenError(KiteError):
    pass


class RateLimiter:
    """Blocking limiter: spaces calls at least 1/rate seconds apart, per family."""

    def __init__(self, limits: dict[str, float] = RATE_LIMITS, clock=time.monotonic, sleep=time.sleep):
        self._interval = {k: 1.0 / v for k, v in limits.items()}
        self._next: dict[str, float] = {}
        self._lock = threading.Lock()
        self._clock, self._sleep = clock, sleep

    def acquire(self, family: str) -> None:
        interval = self._interval.get(family, self._interval["default"])
        with self._lock:
            now = self._clock()
            start = max(now, self._next.get(family, 0.0))
            self._next[family] = start + interval
        if start > now:
            self._sleep(start - now)


class KiteClient:
    def __init__(self, api_key: str, token: Callable[[], str | None], on_token_error: Callable[[], None] | None = None,
                 http: httpx.Client | None = None, limiter: RateLimiter | None = None, retries: int = 3,
                 sleep=time.sleep):
        self.api_key = api_key
        self._token = token
        self._on_token_error = on_token_error or (lambda: None)
        self.http = http or httpx.Client(base_url=API_ROOT, timeout=15.0)
        self.limiter = limiter or RateLimiter()
        self.retries = retries
        self._sleep = sleep

    # ------------------------------------------------------------- core
    def _headers(self, auth: bool) -> dict:
        h = {"X-Kite-Version": "3", "User-Agent": "stockmind/0.2"}
        if auth:
            tok = self._token()
            if not tok:
                raise KiteTokenError("Not connected to Zerodha. Sign in with Kite first.", 403, "TokenException")
            h["Authorization"] = f"token {self.api_key}:{tok}"
        return h

    def request(self, method: str, path: str, family: str = "default", params=None, data=None,
                auth: bool = True, raw: bool = False):
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            self.limiter.acquire(family)
            try:
                r = self.http.request(method, path, params=params, data=data, headers=self._headers(auth))
            except httpx.TransportError as e:
                last = KiteError(f"Network error talking to Kite: {e}")
            else:
                if r.status_code == 429 or r.status_code >= 500:
                    last = KiteError(f"Kite returned HTTP {r.status_code}", r.status_code)
                else:
                    return self._parse(r, raw)
            if attempt < self.retries:
                self._sleep(min(8.0, 0.5 * 2 ** attempt))
        assert last is not None
        raise last

    def _parse(self, r: httpx.Response, raw: bool):
        if raw and r.status_code == 200:
            return r.text
        try:
            body = r.json()
        except ValueError:
            raise KiteError(f"Unexpected response from Kite (HTTP {r.status_code})", r.status_code) from None
        if r.status_code == 200 and body.get("status") == "success":
            return body.get("data")
        etype = body.get("error_type")
        msg = body.get("message") or f"Kite error (HTTP {r.status_code})"
        if etype == "TokenException" or r.status_code == 403:
            self._on_token_error()
            raise KiteTokenError(msg, r.status_code, etype)
        raise KiteError(msg, r.status_code, etype)

    # ------------------------------------------------------------- session
    @staticmethod
    def login_url(api_key: str, redirect_params: str | None = None) -> str:
        q = {"v": "3", "api_key": api_key}
        if redirect_params:
            q["redirect_params"] = redirect_params
        return f"{LOGIN_URL}?{httpx.QueryParams(q)}"

    def generate_session(self, request_token: str, api_secret: str) -> dict:
        import hashlib

        checksum = hashlib.sha256(f"{self.api_key}{request_token}{api_secret}".encode()).hexdigest()
        return self.request("POST", "/session/token", data={"api_key": self.api_key, "request_token": request_token,
                                                            "checksum": checksum}, auth=False)

    def invalidate_session(self, access_token: str) -> None:
        try:
            self.request("DELETE", "/session/token", params={"api_key": self.api_key, "access_token": access_token}, auth=False)
        except KiteError:
            pass  # already invalid: nothing to revoke

    def profile(self) -> dict:
        return self.request("GET", "/user/profile")

    # ------------------------------------------------------------- market data
    def instruments(self, exchange: str | None = None) -> list[dict]:
        text = self.request("GET", f"/instruments/{exchange}" if exchange else "/instruments", raw=True)
        return list(csv.DictReader(io.StringIO(text)))

    def _batched(self, path: str, instruments: list[str]) -> dict:
        out: dict = {}
        for i in range(0, len(instruments), QUOTE_BATCH):
            chunk = instruments[i:i + QUOTE_BATCH]
            out.update(self.request("GET", path, family="quote", params=[("i", x) for x in chunk]) or {})
        return out

    def quote(self, instruments: list[str]) -> dict:
        """Full quote incl. 5-level depth. Keys are 'EXCHANGE:TRADINGSYMBOL'."""
        return self._batched("/quote", instruments)

    def ohlc(self, instruments: list[str]) -> dict:
        return self._batched("/quote/ohlc", instruments)

    def ltp(self, instruments: list[str]) -> dict:
        return self._batched("/quote/ltp", instruments)

    def historical(self, instrument_token: int, interval: str, start: datetime, end: datetime) -> list[list]:
        """Candles as [timestamp, open, high, low, close, volume]; long ranges are split per Kite's span limits."""
        span = timedelta(days=HISTORY_SPAN.get(interval, 60))
        out: list[list] = []
        cur = start
        while cur < end:
            stop = min(end, cur + span)
            data = self.request("GET", f"/instruments/historical/{instrument_token}/{interval}", family="historical",
                                params={"from": cur.strftime("%Y-%m-%d %H:%M:%S"), "to": stop.strftime("%Y-%m-%d %H:%M:%S")})
            out.extend((data or {}).get("candles", []))
            cur = stop + timedelta(seconds=1)
        return out

    # ------------------------------------------------------------- account (read-only)
    def holdings(self) -> list[dict]:
        return self.request("GET", "/portfolio/holdings") or []

    def positions(self) -> dict:
        return self.request("GET", "/portfolio/positions") or {"net": [], "day": []}

    def orders(self) -> list[dict]:
        return self.request("GET", "/orders") or []

    def mf_holdings(self) -> list[dict]:
        return self.request("GET", "/mf/holdings") or []

    def mf_instruments(self) -> list[dict]:
        text = self.request("GET", "/mf/instruments", raw=True)
        return list(csv.DictReader(io.StringIO(text)))
