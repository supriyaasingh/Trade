"""Kite Connect integration, tested against a mocked Kite API (no network, no real credentials)."""
import struct
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.api.container import Container, get_container, set_container
from app.core.config import Settings
from app.core.datastatus import DataStatus
from app.core.db import Database
from app.data.providers.kite.client import KiteClient, KiteError, KiteTokenError, RateLimiter
from app.data.providers.kite.instruments import normalise_symbol
from app.data.providers.kite.parser import parse_message
from app.data.providers.kite.provider import KiteProvider
from app.data.providers.kite.session import IST, next_expiry

SECRET = "test-secret-key-0123456789abcdef"
INSTR_NSE = (
    "instrument_token,exchange_token,tradingsymbol,name,last_price,expiry,strike,tick_size,lot_size,instrument_type,segment,exchange\n"
    "408065,1594,INFY,INFOSYS,0,,0,0.05,1,EQ,NSE,NSE\n"
    "738561,2885,RELIANCE,RELIANCE INDUSTRIES,0,,0,0.05,1,EQ,NSE,NSE\n"
    "256265,1001,NIFTY 50,NIFTY 50,0,,0,0,0,EQ,INDICES,NSE\n"
    "260105,1016,NIFTY BANK,NIFTY BANK,0,,0,0,0,EQ,INDICES,NSE\n"
)
INSTR_BSE = (
    "instrument_token,exchange_token,tradingsymbol,name,last_price,expiry,strike,tick_size,lot_size,instrument_type,segment,exchange\n"
    "265,1,SENSEX,SENSEX,0,,0,0,0,EQ,INDICES,BSE\n"
)


def _quote(px, close, ts="2026-12-04 15:29:59"):
    return {"instrument_token": 1, "timestamp": ts, "last_price": px, "volume": 120000, "average_price": px - 1,
            "buy_quantity": 90000, "sell_quantity": 30000, "ohlc": {"open": close, "high": px + 5, "low": close - 5, "close": close},
            "depth": {"buy": [{"price": px - 0.05, "quantity": 500, "orders": 7}] + [{"price": 0, "quantity": 0, "orders": 0}] * 4,
                      "sell": [{"price": px + 0.05, "quantity": 300, "orders": 4}] + [{"price": 0, "quantity": 0, "orders": 0}] * 4}}


class FakeKite:
    def __init__(self):
        self.calls = []
        self.token_valid = True
        self.fail_next = 0

    def __call__(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path
        self.calls.append((req.method, path))
        if self.fail_next:
            self.fail_next -= 1
            return httpx.Response(429, json={"status": "error", "message": "Too many requests"})
        if path == "/session/token" and req.method == "POST":
            form = parse_qs(req.content.decode())
            if form["request_token"][0] != "good":
                return httpx.Response(403, json={"status": "error", "error_type": "TokenException", "message": "Invalid token"})
            return httpx.Response(200, json={"status": "success", "data": {"user_id": "AB1234", "user_name": "Test User", "access_token": "acc-123"}})
        if path == "/session/token":
            return httpx.Response(200, json={"status": "success", "data": True})
        if not self.token_valid or req.headers.get("Authorization") != "token key:acc-123":
            return httpx.Response(403, json={"status": "error", "error_type": "TokenException", "message": "Token expired"})
        if path == "/instruments/NSE":
            return httpx.Response(200, text=INSTR_NSE)
        if path == "/instruments/BSE":
            return httpx.Response(200, text=INSTR_BSE)
        if path == "/quote":
            keys = [v for k, v in req.url.params.multi_items() if k == "i"]
            book = {"NSE:INFY": _quote(1500.0, 1480.0), "NSE:RELIANCE": _quote(2500.0, 2510.0),
                    "NSE:NIFTY 50": _quote(1000.0, 990.0), "NSE:NIFTY BANK": _quote(2000.0, 2010.0), "BSE:SENSEX": _quote(3000.0, 2990.0)}
            return httpx.Response(200, json={"status": "success", "data": {k: book[k] for k in keys if k in book}})
        if path.startswith("/instruments/historical/"):
            start = datetime.strptime(req.url.params["from"], "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(req.url.params["to"], "%Y-%m-%d %H:%M:%S")
            interval = path.rsplit("/", 1)[1]
            rows, d, px = [], start, 100.0
            step = timedelta(days=1) if interval == "day" else timedelta(minutes=5)
            while d <= end and len(rows) < 3000:
                if interval == "day" and d.weekday() >= 5:
                    d += step
                    continue
                px *= 1.001
                rows.append([d.strftime("%Y-%m-%dT%H:%M:%S+0530"), px, px * 1.01, px * 0.99, px, 1000])
                d += step
            return httpx.Response(200, json={"status": "success", "data": {"candles": rows}})
        if path == "/portfolio/holdings":
            return httpx.Response(200, json={"status": "success", "data": [
                {"tradingsymbol": "INFY", "quantity": 10, "average_price": 1400.0, "last_price": 1500.0}]})
        return httpx.Response(404, json={"status": "error", "message": "not found"})


def _client(fake, token="acc-123", on_err=None):
    return KiteClient("key", lambda: token, on_token_error=on_err, http=httpx.Client(base_url="https://api.kite.trade",
                      transport=httpx.MockTransport(fake)), limiter=RateLimiter(clock=lambda: 0.0, sleep=lambda s: None),
                      sleep=lambda s: None)


# ---------------------------------------------------------------- parser
def _full_packet(token=408065, ltp=150000, close=148000):
    head = struct.pack(">IIIIIIIIIII", token, ltp, 10, 149950, 120000, 90000, 30000, 148500, 150500, 147900, close)
    tail = struct.pack(">IIIII", 1764842399, 0, 0, 0, 1764842399)
    depth = b"".join(struct.pack(">iiH2x", 100 * (i + 1), ltp - 5 * i, i + 1) for i in range(5))
    depth += b"".join(struct.pack(">iiH2x", 50 * (i + 1), ltp + 5 * (i + 1), i + 2) for i in range(5))
    return head + tail + depth


def test_parse_full_and_ltp_and_heartbeat():
    full = _full_packet()
    ltp = struct.pack(">Ii", 738561, 250050)
    msg = struct.pack(">H", 2) + struct.pack(">H", len(full)) + full + struct.pack(">H", len(ltp)) + ltp
    ticks = parse_message(msg)
    assert len(full) == 184 and len(ticks) == 2
    t = ticks[0]
    assert t["instrument_token"] == 408065 and t["mode"] == "full" and t["last_price"] == 1500.0
    assert t["ohlc"]["close"] == 1480.0 and t["total_buy_quantity"] == 90000
    assert t["depth"]["buy"][0] == {"quantity": 100, "price": 1500.0, "orders": 1}
    assert t["depth"]["sell"][4]["price"] == 1500.25 and t["exchange_timestamp"].year == 2025
    assert ticks[1] == {"instrument_token": 738561, "mode": "ltp", "tradable": True, "last_price": 2500.5}
    assert parse_message(b"\x00") == []  # heartbeat


def test_parse_index_packet_is_not_tradable():
    pkt = struct.pack(">IIIIIII", 256265, 100000, 101000, 99000, 99500, 99000, 0)
    t = parse_message(struct.pack(">HH", 1, len(pkt)) + pkt)[0]
    assert t["tradable"] is False and t["last_price"] == 1000.0 and t["change"] == pytest.approx(1.0101, abs=1e-3)


# ---------------------------------------------------------------- client
def test_client_retries_rate_limited_and_batches():
    fake = FakeKite()
    fake.fail_next = 2
    c = _client(fake)
    data = c.quote(["NSE:INFY", "NSE:RELIANCE"])
    assert set(data) == {"NSE:INFY", "NSE:RELIANCE"}
    assert [m for m, p in fake.calls].count("GET") == 3  # two 429s then success


def test_rate_limiter_spaces_calls():
    now = [0.0]
    slept = []
    rl = RateLimiter({"quote": 1.0, "default": 10.0}, clock=lambda: now[0], sleep=slept.append)
    rl.acquire("quote")
    rl.acquire("quote")
    rl.acquire("quote")
    assert slept == [1.0, 2.0]


def test_token_exception_clears_session_and_is_not_retried():
    fake = FakeKite()
    fake.token_valid = False
    cleared = []
    c = _client(fake, on_err=lambda: cleared.append(1))
    with pytest.raises(KiteTokenError):
        c.holdings()
    assert cleared == [1] and len(fake.calls) == 1


def test_login_url_and_checksum():
    url = KiteClient.login_url("key", "state=abc")
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://kite.zerodha.com/connect/login") and q["api_key"] == ["key"] and q["redirect_params"] == ["state=abc"]


def test_expiry_is_next_6am_ist():
    assert next_expiry(datetime(2026, 12, 4, 10, 0, tzinfo=IST)) == datetime(2026, 12, 5, 6, 0, tzinfo=IST)
    assert next_expiry(datetime(2026, 12, 4, 2, 0, tzinfo=IST)) == datetime(2026, 12, 4, 6, 0, tzinfo=IST)


def test_symbol_normalisation():
    assert normalise_symbol(" nse:infy ") == "INFY" and normalise_symbol("INFY-EQ") == "INFY"


# ---------------------------------------------------------------- provider
@pytest.fixture()
def kite_provider():
    fake = FakeKite()
    cfg = Settings(provider="kite", kite_api_key="key", kite_api_secret="sec", secret_key=SECRET,
                   kite_symbols=("INFY", "RELIANCE"), kite_ticker=False, alert_interval_s=0)
    db = Database(":memory:")
    p = KiteProvider(cfg, db)
    p.client = _client(fake, token=None)
    p.client._token = p.sessions.access_token
    p.client._on_token_error = p._token_expired
    p.instruments._loader = lambda: p.client.instruments("NSE") + p.client.instruments("BSE")
    return p, fake, db


def test_provider_offline_reports_unavailable_never_simulates(kite_provider):
    p, fake, _ = kite_provider
    q, meta = p.quote("INFY")
    assert q is None and meta.status == DataStatus.UNAVAILABLE and "Sign in" in meta.note
    assert p.indices()[1].status == DataStatus.UNAVAILABLE
    assert fake.calls == []


def test_provider_login_encrypts_token_and_maps_quotes(kite_provider):
    p, fake, db = kite_provider
    info = p.complete_login("good")
    assert info["user_id"] == "AB1234"
    blob = db.query("SELECT payload FROM credentials")[0]["payload"]
    assert b"acc-123" not in bytes(blob)  # encrypted at rest
    assert "access_token" not in (p.sessions.public() or {})
    q, meta = p.quote("infy")
    assert meta.status == DataStatus.LIVE and q.ltp == 1500.0 and q.prev_close == 1480.0
    assert q.buy_orders == 7 and q.bid == 1499.95 and q.vwap == 1499.0
    assert meta.as_of.tzinfo is not None and "redistribute" in meta.note
    ok, why = meta.is_fresh_for_intraday(60)
    assert not ok  # timestamp is in the past: no intraday entries from stale quotes
    d, dm = p.daily_candles("INFY")
    assert len(d) > 500 and dm.status == DataStatus.EOD and d[-1].t.astimezone(IST).hour == 15
    n_hist = sum(1 for m, path in fake.calls if "historical" in path)
    p._daily_checked.clear()
    p.daily_candles("INFY")  # incremental: short fetch, not the full history again
    assert sum(1 for m, path in fake.calls if "historical" in path) == n_hist + 1
    idx, im = p.indices()
    assert {i.name for i in idx} == {"NIFTY 50", "BANK NIFTY", "SENSEX"} and im.status == DataStatus.LIVE
    assert p.annual_financials("INFY")[1].status == DataStatus.UNAVAILABLE  # Kite has no fundamentals


def test_token_expiry_mid_session_goes_unavailable(kite_provider):
    p, fake, _ = kite_provider
    p.complete_login("good")
    fake.token_valid = False
    p._quotes_at = 0
    q, meta = p.quote("RELIANCE")
    assert q is None and meta.status == DataStatus.UNAVAILABLE
    assert p.sessions.load() is None


def test_ticks_build_bars_and_quotes(kite_provider):
    p, _, _ = kite_provider
    p.complete_login("good")
    p.instruments._ensure()
    now = datetime.now(timezone.utc)
    tick = parse_message(struct.pack(">HH", 1, 184) + _full_packet())[0]
    tick["exchange_timestamp"] = now
    p._on_ticks([tick])
    q, meta = p.quote("INFY")
    assert q.ltp == 1500.0 and meta.is_fresh_for_intraday(60)[0]
    bars, bm = p.intraday_candles("INFY")
    assert bars and bars[-1].c == 1500.0
    assert p.order_book_history("INFY")[0]


# ---------------------------------------------------------------- API: OAuth + gating
def test_oauth_flow_and_session_gating(kite_provider, client):
    p, fake, db = kite_provider
    prev = get_container()
    c = Container(p.cfg, provider=p, db=db)
    set_container(c)
    try:
        assert client.get("/api/market/overview").status_code == 401  # licensed data needs the session
        assert client.get("/api/health").status_code == 200
        st = client.get("/api/auth/status").json()
        assert st["auth_required"] and not st["signed_in"] and st["kite"]["configured"]
        r = client.get("/api/auth/kite/login", follow_redirects=False)
        assert r.status_code == 302 and "kite.zerodha.com" in r.headers["location"]
        state = client.cookies.get("sm_oauth_state")
        bad = client.get("/api/auth/kite/callback", params={"request_token": "good", "status": "success", "state": "forged"},
                         follow_redirects=False)
        assert "reason=state" in bad.headers["location"]
        ok = client.get("/api/auth/kite/callback", params={"request_token": "good", "status": "success", "state": state},
                        follow_redirects=False)
        assert "kite=connected" in ok.headers["location"]
        assert "acc-123" not in ok.headers.get("set-cookie", "")
        st = client.get("/api/auth/status").json()
        assert st["signed_in"] and st["kite"]["session"]["user_id"] == "AB1234"
        assert "acc-123" not in str(st)
        h = client.get("/api/broker/holdings").json()
        assert h["pnl"] == pytest.approx(1000.0)
        assert client.get("/api/quotes", params={"symbols": "INFY"}).json()["quotes"][0]["status"] == "live"
        client.post("/api/auth/kite/logout")
        assert client.get("/api/broker/holdings").status_code == 401
    finally:
        client.cookies.clear()
        set_container(prev)
