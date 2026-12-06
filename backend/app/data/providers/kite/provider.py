"""Market data provider backed by Zerodha Kite Connect.

Prices (quotes, depth, OHLC, volume, historical and intraday candles, indices) come from Kite.
Kite does not supply company fundamentals, shareholding or corporate events, so those are taken
from an optional *reference* provider (your licensed CSV files) or reported as unavailable.

Data flow
* WebSocket ticks (full mode) are the primary live source when the ticker runs.
* Otherwise quotes are fetched in batches of up to 500 instruments via REST, at most every few seconds.
* Daily history is stored in SQLite and extended incrementally; 5-minute candles are backfilled
  from the historical API and then extended from ticks.
* When no session exists, every price method returns ``unavailable``: nothing is simulated.

Kite market data is licensed for your personal use. Keep the deployment private (all API routes
require your Zerodha session in this mode) and do not redistribute the data.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from datetime import date, datetime, timedelta, timezone

from app.core.config import Settings
from app.core.datastatus import DataKind, DataMeta, DataStatus
from app.core.db import Database
from app.core.models import Candle, Company, IndexQuote, OrderBookSnapshot, Qualitative, Quote
from app.core.security import Cipher, SecretKeyMissing
from app.data.providers.base import MarketDataProvider, compute_breadth
from app.data.providers.kite.client import KiteClient, KiteError, KiteTokenError
from app.data.providers.kite.instruments import INDEX_KEYS, InstrumentMaster, normalise_symbol
from app.data.providers.kite.session import IST, SessionStore
from app.data.providers.kite.ticker import KiteTicker
from app.data.store import CandleStore, TickStore

log = logging.getLogger("stockmind.kite")
DASHBOARD_INDICES = ("NIFTY 50", "BANK NIFTY", "SENSEX", "NIFTY NEXT 50")
USAGE_NOTE = "Zerodha Kite Connect. Licensed for your personal use: do not share or redistribute."
BAR_S = 300  # 5-minute bars


def _parse_kite_ts(x) -> datetime | None:
    if not x:
        return None
    if isinstance(x, datetime):
        return x if x.tzinfo else x.replace(tzinfo=IST)
    s = str(x)
    try:
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=IST)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            d = datetime.strptime(s, fmt)
            return d if d.tzinfo else d.replace(tzinfo=IST)
        except ValueError:
            continue
    return None


class KiteProvider(MarketDataProvider):
    name = "Zerodha Kite Connect"

    def __init__(self, cfg: Settings, db: Database, reference: MarketDataProvider | None = None,
                 client: KiteClient | None = None, ticks: TickStore | None = None):
        self.cfg = cfg
        self.db = db
        self.reference = reference
        self.config_error: str | None = None
        if not cfg.kite_configured:
            self.config_error = "Set STOCKMIND_KITE_API_KEY and STOCKMIND_KITE_API_SECRET on the server."
        cipher = None
        try:
            cipher = Cipher(cfg.secret_key)
        except SecretKeyMissing as e:
            self.config_error = self.config_error or str(e)
        self.sessions = SessionStore(db, cipher)
        self.client = client or KiteClient(cfg.kite_api_key, self.sessions.access_token, on_token_error=self._token_expired)
        self.instruments = InstrumentMaster(lambda: self.client.instruments("NSE") + self.client.instruments("BSE"))
        self.ticks = ticks or TickStore()
        self.candles = CandleStore(db, "kite")
        self._lock = threading.RLock()
        self._quotes: dict[str, tuple[Quote, DataMeta]] = {}
        self._index_quotes: dict[str, dict] = {}
        self._quotes_at = 0.0
        self._daily_checked: dict[str, float] = {}
        self._intraday: dict[str, list[Candle]] = {}
        self._intraday_at: dict[str, float] = {}
        self._tick_bars: dict[str, list[Candle]] = {}
        self._bar_base_vol: dict[str, float] = {}
        self._books: dict[str, deque[OrderBookSnapshot]] = {}
        self._book_last: dict[str, tuple[float, float]] = {}
        self._universe: list[Company] | None = None
        self.ticker: KiteTicker | None = None
        self._worker: threading.Thread | None = None
        self._subscribed = False
        self.last_error: str | None = None

    # ================================================================ session
    @property
    def connected(self) -> bool:
        return self.config_error is None and self.sessions.load() is not None

    def _token_expired(self) -> None:
        log.info("Kite session expired or revoked; clearing stored token")
        self.sessions.clear()
        with self._lock:
            self._quotes.clear()
            self._quotes_at = 0.0
            self._subscribed = False

    def login_url(self, state: str) -> str:
        return KiteClient.login_url(self.cfg.kite_api_key, f"state={state}")

    def complete_login(self, request_token: str) -> dict:
        if self.config_error:
            raise KiteError(self.config_error)
        data = self.client.generate_session(request_token, self.cfg.kite_api_secret)
        user = data.get("user_id")
        if self.cfg.kite_allowed_users and user not in self.cfg.kite_allowed_users:
            self.client.invalidate_session(data["access_token"])
            raise KiteError(f"Kite user {user} is not allowed to sign in to this deployment.")
        rec = self.sessions.save(data)
        self._universe = None
        self._subscribed = False
        return {k: rec[k] for k in ("user_id", "user_name", "expires_at")}

    def logout(self) -> None:
        tok = self.sessions.access_token()
        if tok:
            self.client.invalidate_session(tok)
        self._token_expired()

    def _offline(self, kind: DataKind) -> DataMeta:
        note = self.config_error or "Not connected to Zerodha. Sign in with Kite in Settings."
        return self.unavailable(kind, note)

    def _meta(self, kind: DataKind, as_of: datetime | None, status=DataStatus.LIVE, missing=None, note=USAGE_NOTE) -> DataMeta:
        return DataMeta(source=self.name, status=status, kind=kind, as_of=as_of, missing=missing or [], note=note)

    # ================================================================ streaming
    def start_streaming(self) -> None:
        """Start the WebSocket ticker and the warm-up worker (long-lived processes only)."""
        if self.config_error or not self.cfg.kite_ticker or self._worker:
            return
        self.ticker = KiteTicker(self.cfg.kite_api_key, self.sessions.access_token, self._on_ticks,
                                 on_order=self.ticks.order_update, on_token_error=self._token_expired)
        self.ticker.start()
        self._worker = threading.Thread(target=self._work, name="kite-warmup", daemon=True)
        self._worker.start()

    def stop_streaming(self) -> None:
        if self.ticker:
            self.ticker.stop()

    def _work(self) -> None:
        while True:
            try:
                if self.connected:
                    if not self._subscribed and self.ticker:
                        syms = [c.symbol for c in self.universe()] + list(DASHBOARD_INDICES)
                        tokens = [t for t in (self.instruments.token(s) for s in syms) if t]
                        self.ticker.subscribe(tokens)
                        self._subscribed = True
                    for c in self.universe():
                        if not self.connected:
                            break
                        self.daily_candles(c.symbol)
                        if time.time() - self._intraday_at.get(c.symbol, 0) > 300:
                            self.fetch_intraday(c.symbol)
            except KiteTokenError:
                pass
            except Exception as e:  # noqa: BLE001
                self.last_error = f"{type(e).__name__}: {e}"
                log.warning("kite warm-up: %s", e)
            time.sleep(30)

    def _on_ticks(self, ticks: list[dict]) -> None:
        for t in ticks:
            sym = self.instruments.symbol_for_token(t["instrument_token"])
            if not sym:
                continue
            ts = t.get("exchange_timestamp") or datetime.now(timezone.utc)
            payload = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in t.items()}
            self.ticks.update(sym, payload)
            if t.get("tradable"):
                self._update_bar(sym, ts, t)
                if "depth" in t:
                    self._record_book(sym, ts, t.get("depth"), t.get("total_buy_quantity", 0), t.get("total_sell_quantity", 0),
                                      t.get("volume_traded", 0))

    def _update_bar(self, sym: str, ts: datetime, t: dict) -> None:
        px, vol = t["last_price"], float(t.get("volume_traded") or 0)
        start = datetime.fromtimestamp(int(ts.timestamp()) // BAR_S * BAR_S, timezone.utc)
        with self._lock:
            bars = self._tick_bars.setdefault(sym, [])
            if bars and bars[-1].t.astimezone(IST).date() != start.astimezone(IST).date():
                bars.clear()
            if bars and bars[-1].t == start:
                b = bars[-1]
                bars[-1] = Candle(t=start, o=b.o, h=max(b.h, px), l=min(b.l, px), c=px, v=max(0.0, vol - self._bar_base_vol[sym]))
            else:
                self._bar_base_vol[sym] = vol
                bars.append(Candle(t=start, o=px, h=px, l=px, c=px, v=0.0))

    def _record_book(self, sym: str, ts: datetime, depth: dict | None, buy_q: float, sell_q: float, volume: float) -> None:
        if not depth:
            return
        now = time.time()
        last_t, last_vol = self._book_last.get(sym, (0.0, volume))
        if now - last_t < 10:
            return
        buy, sell = depth.get("buy") or [], depth.get("sell") or []
        snap = OrderBookSnapshot(t=ts, best_bid=buy[0]["price"] if buy else 0.0, best_ask=sell[0]["price"] if sell else 0.0,
                                 bid_qty_top5=sum(x["quantity"] for x in buy), ask_qty_top5=sum(x["quantity"] for x in sell),
                                 total_buy_qty=buy_q, total_sell_qty=sell_q, traded_qty_since_last=max(0.0, volume - last_vol))
        with self._lock:
            self._books.setdefault(sym, deque(maxlen=180)).append(snap)
            self._book_last[sym] = (now, volume)

    # ================================================================ reference
    def universe(self, as_of: date | None = None) -> list[Company]:
        if self.reference is not None:
            return self.reference.universe(as_of)
        if self._universe is None:
            out = []
            for s in self.cfg.kite_symbols:
                sym = normalise_symbol(s)
                row = None
                if self.connected:
                    try:
                        row = self.instruments.lookup(sym)
                    except KiteError:
                        row = None
                    if row is None:
                        log.warning("symbol %s not found in Kite instruments; skipping", sym)
                        continue
                out.append(Company(symbol=sym, name=(row or {}).get("name") or sym, exchange=(row or {}).get("exchange", "NSE"),
                                   sector="Unclassified", industry="Unclassified", cap_tier="unclassified"))
            if not self.connected:
                return out  # names resolve after login
            self._universe = out
        return self._universe

    def all_companies(self) -> list[Company]:
        return self.reference.all_companies() if self.reference is not None else self.universe()

    def _ref(self, method: str, symbol: str, kind: DataKind, what: str):
        if self.reference is not None:
            return getattr(self.reference, method)(symbol)
        return [], self.unavailable(kind, f"Kite Connect does not provide {what}. Add licensed reference files (docs/DATA.md).")

    def annual_financials(self, symbol):
        return self._ref("annual_financials", symbol, DataKind.FINANCIALS, "financial statements")

    def quarterly_financials(self, symbol):
        return self._ref("quarterly_financials", symbol, DataKind.FINANCIALS, "financial statements")

    def shareholding(self, symbol):
        return self._ref("shareholding", symbol, DataKind.SHAREHOLDING, "shareholding patterns")

    def qualitative(self, symbol) -> Qualitative:
        return self.reference.qualitative(symbol) if self.reference is not None else Qualitative()

    def events(self):
        if self.reference is not None:
            return self.reference.events()
        return [], self.unavailable(DataKind.ANNOUNCEMENTS, "Kite Connect does not provide a corporate events calendar.")

    def announcements(self):
        if self.reference is not None:
            return self.reference.announcements()
        return [], self.unavailable(DataKind.ANNOUNCEMENTS, "Kite Connect does not provide corporate announcements.")

    # ================================================================ quotes
    def _refresh_quotes(self) -> None:
        live_ticker = bool(self.ticker and self.ticker.status["state"] == "connected")
        ttl = 30.0 if live_ticker else 3.0
        with self._lock:
            if time.monotonic() - self._quotes_at < ttl:
                return
            self._quotes_at = time.monotonic()
        syms = [c.symbol for c in self.universe()]
        keys = {self.instruments.key_for(s): s for s in syms}
        keys.update({INDEX_KEYS[n]: n for n in DASHBOARD_INDICES})
        try:
            data = self.client.quote(list(keys))
        except KiteTokenError:
            raise
        except KiteError as e:
            self.last_error = str(e)
            return
        quotes, idx = {}, {}
        for key, d in data.items():
            sym = keys.get(key)
            if sym is None:
                continue
            if sym in DASHBOARD_INDICES:
                idx[sym] = d
                continue
            quotes[sym] = self._quote_from(sym, d)
            depth = d.get("depth") or {}
            ts = _parse_kite_ts(d.get("timestamp")) or datetime.now(timezone.utc)
            self._record_book(sym, ts, depth, d.get("buy_quantity", 0), d.get("sell_quantity", 0), d.get("volume", 0))
        with self._lock:
            self._quotes.update(quotes)
            self._index_quotes.update(idx)

    def _quote_from(self, sym: str, d: dict) -> tuple[Quote, DataMeta]:
        """Build a Quote from a REST /quote item or a full-mode tick (same shape after mapping)."""
        ohlc = d.get("ohlc") or {}
        depth = d.get("depth") or {}
        buy, sell = depth.get("buy") or [], depth.get("sell") or []
        ltp = float(d["last_price"])
        vol = float(d.get("volume", d.get("volume_traded", 0)) or 0)
        avg = float(d.get("average_price", d.get("average_traded_price", 0)) or ltp)
        ts = _parse_kite_ts(d.get("timestamp") or d.get("exchange_timestamp")) or datetime.now(timezone.utc)
        daily = self._daily_cached(sym)
        hist = [c for c in daily if c.t.astimezone(IST).date() < ts.astimezone(IST).date()][-250:]
        q = Quote(
            symbol=sym, timestamp=ts, ltp=ltp, prev_close=float(ohlc.get("close") or ltp), open=float(ohlc.get("open") or ltp),
            high=float(ohlc.get("high") or ltp), low=float(ohlc.get("low") or ltp), volume=vol, traded_value=vol * avg, vwap=avg,
            buy_qty=float(d.get("buy_quantity", d.get("total_buy_quantity", 0)) or 0),
            sell_qty=float(d.get("sell_quantity", d.get("total_sell_quantity", 0)) or 0),
            buy_orders=int(sum(x.get("orders", 0) for x in buy)), sell_orders=int(sum(x.get("orders", 0) for x in sell)),
            bid=float(buy[0]["price"]) if buy and buy[0].get("price") else ltp,
            ask=float(sell[0]["price"]) if sell and sell[0].get("price") else ltp,
            avg_volume_20=(sum(c.v for c in hist[-20:]) / len(hist[-20:])) if hist else None,
            week52_high=max(c.h for c in hist) if hist else None, week52_low=min(c.l for c in hist) if hist else None,
        )
        missing = ["delivery_qty (not in Kite)", "order counts cover the top 5 depth levels only"]
        return q, self._meta(DataKind.QUOTE, ts, missing=missing)

    def quote(self, symbol: str):
        if not self.connected:
            return None, self._offline(DataKind.QUOTE)
        sym = normalise_symbol(symbol)
        tick = self.ticks.get(sym, max_age_s=5.0)
        if tick and tick.get("mode") == "full":
            return self._quote_from(sym, tick)
        try:
            self._refresh_quotes()
        except KiteTokenError:
            return None, self._offline(DataKind.QUOTE)
        with self._lock:
            hit = self._quotes.get(sym)
        return hit if hit else (None, self.unavailable(DataKind.QUOTE, self.last_error or f"No Kite quote for {sym}"))

    # ================================================================ candles
    def _daily_cached(self, sym: str) -> list[Candle]:
        return self.candles.load(sym, "day")

    def _fetch_history(self, sym: str, interval: str, token: int, start: datetime, end: datetime) -> list[Candle]:
        rows = self.client.historical(token, interval, start, end)
        out = []
        for r in rows:
            t = _parse_kite_ts(r[0])
            if t is None:
                continue
            if interval == "day":  # align daily bars to the 15:30 IST close like other providers
                t = datetime.combine(t.astimezone(IST).date(), datetime.min.time(), IST).replace(hour=15, minute=30)
            out.append(Candle(t=t, o=float(r[1]), h=float(r[2]), l=float(r[3]), c=float(r[4]), v=float(r[5] if len(r) > 5 else 0)))
        return out

    def _daily(self, sym: str, kind: DataKind) -> tuple[list[Candle], DataMeta]:
        cached = self._daily_cached(sym)
        if not self.connected:
            if cached:
                return cached, self._meta(kind, cached[-1].t, status=DataStatus.EOD,
                                          note="Stored Kite history; not connected, so not updated.")
            return [], self._offline(kind)
        if time.time() - self._daily_checked.get(sym, 0) > 900:
            self._daily_checked[sym] = time.time()
            try:
                token = self.instruments.token(sym)
                if token is None:
                    return [], self.unavailable(kind, f"{sym} not found in the Kite instrument list")
                now = datetime.now(IST)
                last = self.candles.last_ts(sym, "day")
                start = (datetime.fromtimestamp(last, IST) - timedelta(days=3)) if last else now - timedelta(days=self.cfg.kite_history_days)
                self.candles.upsert(sym, "day", self._fetch_history(sym, "day", token, start, now))
                cached = self._daily_cached(sym)
            except KiteTokenError:
                return cached, self._offline(kind)
            except KiteError as e:
                self.last_error = str(e)
                if not cached:
                    return [], self.unavailable(kind, f"Kite historical data unavailable: {e}")
        if not cached:
            return [], self.unavailable(kind, f"No Kite history for {sym}")
        return cached, self._meta(kind, cached[-1].t, status=DataStatus.EOD,
                                  note="Daily candles from Kite historical data (the latest bar may be the current session).")

    def daily_candles(self, symbol: str):
        return self._daily(normalise_symbol(symbol), DataKind.DAILY)

    def fetch_intraday(self, symbol: str):
        """Network backfill of today's (or the last session's) 5-minute candles."""
        sym = normalise_symbol(symbol)
        if not self.connected:
            return [], self._offline(DataKind.INTRADAY)
        try:
            token = self.instruments.token(sym)
            if token is None:
                return [], self.unavailable(DataKind.INTRADAY, f"{sym} not found in the Kite instrument list")
            now = datetime.now(IST)
            bars = self._fetch_history(sym, "5minute", token, now - timedelta(days=5), now)
        except KiteTokenError:
            return [], self._offline(DataKind.INTRADAY)
        except KiteError as e:
            return self.intraday_candles(sym)[0], self.unavailable(DataKind.INTRADAY, f"Kite intraday history unavailable: {e}")
        if bars:
            last_day = bars[-1].t.astimezone(IST).date()
            bars = [b for b in bars if b.t.astimezone(IST).date() == last_day]
        with self._lock:
            self._intraday[sym] = bars
            self._intraday_at[sym] = time.time()
        return self.intraday_candles(sym)

    def intraday_candles(self, symbol: str):
        """Cached backfill merged with bars built from live ticks. Never blocks on the network."""
        sym = normalise_symbol(symbol)
        if not self.connected:
            return [], self._offline(DataKind.INTRADAY)
        with self._lock:
            hist = list(self._intraday.get(sym, []))
            live = list(self._tick_bars.get(sym, []))
        if live:
            hist = [b for b in hist if b.t < live[0].t] + live
        if not hist:
            return [], self.unavailable(DataKind.INTRADAY, "Intraday candles are loading from Kite (backfilled every 5 minutes).")
        return hist, self._meta(DataKind.INTRADAY, hist[-1].t)

    def order_book_history(self, symbol: str):
        sym = normalise_symbol(symbol)
        if not self.connected:
            return [], self._offline(DataKind.ORDER_BOOK)
        with self._lock:
            book = list(self._books.get(sym, []))
        if not book:
            return [], self.unavailable(DataKind.ORDER_BOOK, "Order-book history builds up while connected (sampled from live depth every 10 s).")
        return book, self._meta(DataKind.ORDER_BOOK, book[-1].t, missing=["only the top 5 depth levels are available from Kite"])

    # ================================================================ indices & breadth
    def index_daily(self, name: str):
        return self._daily(name, DataKind.INDICES)

    def indices(self):
        if not self.connected:
            return [], self._offline(DataKind.INDICES)
        try:
            self._refresh_quotes()
        except KiteTokenError:
            return [], self._offline(DataKind.INDICES)
        out, as_of = [], None
        for name in DASHBOARD_INDICES:
            tick = self.ticks.get(name, max_age_s=5.0)
            with self._lock:
                d = tick or self._index_quotes.get(name)
            if not d:
                continue
            ohlc = d.get("ohlc") or {}
            prev = float(ohlc.get("close") or 0) or float(d["last_price"])
            hist = [c.c for c in self._daily_cached(name)[-90:]]
            out.append(IndexQuote(name=name, value=float(d["last_price"]), prev_close=prev,
                                  change_pct=(float(d["last_price"]) / prev - 1) * 100 if prev else 0.0, history=hist))
            ts = _parse_kite_ts(d.get("timestamp") or d.get("exchange_timestamp"))
            as_of = max(as_of, ts) if as_of and ts else (ts or as_of)
        if not out:
            return [], self.unavailable(DataKind.INDICES, self.last_error or "No index quotes from Kite")
        return out, self._meta(DataKind.INDICES, as_of)

    def breadth(self):
        if not self.connected:
            return None, self._offline(DataKind.QUOTE)
        return compute_breadth(self)

    # ================================================================ account
    def account(self, what: str):
        if not self.connected:
            raise KiteTokenError(self.config_error or "Not connected to Zerodha.", 403, "TokenException")
        return {"holdings": self.client.holdings, "positions": self.client.positions, "orders": self.client.orders,
                "mf_holdings": self.client.mf_holdings}[what]()

    def describe(self) -> dict:
        return {
            "name": self.name, "status": DataStatus.LIVE.value if self.connected else DataStatus.UNAVAILABLE.value,
            "configured": self.config_error is None, "config_error": self.config_error, "connected": self.connected,
            "session": self.sessions.public(), "ticker": dict(self.ticker.status) if self.ticker else
            {"state": "disabled", "note": "WebSocket streaming needs a long-lived server; using REST polling."},
            "reference": self.reference.describe() if self.reference is not None else None,
            "universe_size": len(self.universe()), "last_error": self.last_error, "usage_note": USAGE_NOTE,
        }


def _index_intraday(self: KiteProvider, name: str):
    """5-minute index candles for the dashboard's 1D chart (cached for a minute)."""
    if time.time() - self._intraday_at.get(name, 0) > 60:
        return self.fetch_intraday(name)
    return self.intraday_candles(name)


KiteProvider.index_intraday = _index_intraday  # type: ignore[attr-defined]
