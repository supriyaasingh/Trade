"""Authentication (Kite OAuth), read-only broker data, live streaming, watchlist and data health."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.api.container import Container, get_container
from app.core.config import ON_VERCEL
from app.core.datastatus import DataKind
from app.core.security import SecretKeyMissing, Signer, random_state
from app.data.providers.kite.client import KiteError, KiteTokenError
from app.data.service import staleness

router = APIRouter(prefix="/api")
SESSION_COOKIE = "sm_session"
STATE_COOKIE = "sm_oauth_state"


def signer(c: Container) -> Signer | None:
    try:
        return Signer(c.cfg.secret_key)
    except SecretKeyMissing:
        return None


def session_user(request: Request, c: Container) -> str | None:
    """The Kite user id of a valid browser session that matches the stored broker session."""
    s = signer(c)
    body = s.verify(request.cookies.get(SESSION_COOKIE)) if s else None
    k = c.kite
    if not body or k is None:
        return None
    stored = k.sessions.public()
    return body.get("uid") if stored and stored["user_id"] == body.get("uid") else None


def require_kite(request: Request, c: Container = Depends(get_container)):
    k = c.kite
    if k is None:
        raise HTTPException(409, "Broker data needs STOCKMIND_PROVIDER=kite.")
    if session_user(request, c) is None:
        raise HTTPException(401, "Sign in with Zerodha to view account data.")
    return k


def _redirect_target(c: Container, query: str) -> str:
    return f"{c.cfg.app_url}/settings?{query}"


# ------------------------------------------------------------------ auth
@router.get("/auth/status")
def auth_status(request: Request, c: Container = Depends(get_container)):
    k = c.kite
    return {
        "provider": c.cfg.provider,
        "auth_required": k is not None,
        "signed_in": session_user(request, c) is not None if k else True,
        "kite": None if k is None else {
            "configured": k.config_error is None, "config_error": k.config_error, "connected": k.connected,
            "session": k.sessions.public() if session_user(request, c) else None,
            "ticker": dict(k.ticker.status) if k.ticker else {"state": "disabled"},
        },
    }


@router.get("/auth/kite/login")
def kite_login(c: Container = Depends(get_container)):
    k = c.kite
    if k is None or k.config_error:
        raise HTTPException(400, (k.config_error if k else None) or "Kite is not the active provider (STOCKMIND_PROVIDER=kite).")
    state = random_state()
    resp = RedirectResponse(k.login_url(state), status_code=302)
    resp.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, secure=c.cfg.cookie_secure, samesite="lax", path="/api/auth")
    return resp


@router.get("/auth/kite/callback")
def kite_callback(request: Request, request_token: str | None = None, status: str | None = None, state: str | None = None,
                  c: Container = Depends(get_container)):
    k = c.kite
    if k is None:
        raise HTTPException(400, "Kite is not the active provider.")
    expected = request.cookies.get(STATE_COOKIE)
    if not expected or not state or state != expected:
        return RedirectResponse(_redirect_target(c, "kite=error&reason=state"), status_code=302)
    if status != "success" or not request_token:
        return RedirectResponse(_redirect_target(c, "kite=error&reason=cancelled"), status_code=302)
    try:
        info = k.complete_login(request_token)
    except KiteError as e:
        return RedirectResponse(_redirect_target(c, f"kite=error&reason={'denied' if 'not allowed' in str(e) else 'exchange'}"),
                                status_code=302)
    s = signer(c)
    ttl = max(60.0, (datetime.fromisoformat(info["expires_at"]) - datetime.now(timezone.utc)).total_seconds())
    resp = RedirectResponse(_redirect_target(c, "kite=connected"), status_code=302)
    resp.set_cookie(SESSION_COOKIE, s.sign({"uid": info["user_id"]}, ttl), max_age=int(ttl), httponly=True,
                    secure=c.cfg.cookie_secure, samesite="lax", path="/")
    resp.delete_cookie(STATE_COOKIE, path="/api/auth")
    k._subscribed = False
    return resp


@router.post("/auth/kite/logout")
def kite_logout(request: Request, c: Container = Depends(get_container)):
    k = c.kite
    if k is not None and session_user(request, c):
        k.logout()
    from fastapi.responses import JSONResponse

    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


# ------------------------------------------------------------------ broker (read-only)
def _account(k, what: str):
    try:
        return k.account(what)
    except KiteTokenError:
        raise HTTPException(401, "Your Kite session has expired. Sign in again.") from None
    except KiteError as e:
        raise HTTPException(502, f"Kite error: {e}") from None


@router.get("/broker/holdings")
def broker_holdings(k=Depends(require_kite)):
    rows = _account(k, "holdings")
    total_inv = sum(r.get("average_price", 0) * r.get("quantity", 0) for r in rows)
    total_val = sum(r.get("last_price", 0) * r.get("quantity", 0) for r in rows)
    return {"holdings": rows, "invested": total_inv, "current_value": total_val,
            "pnl": total_val - total_inv, "as_of": datetime.now(timezone.utc).isoformat(), "source": k.name,
            "note": "Read-only view of your Zerodha holdings. StockMind never places orders."}


@router.get("/broker/positions")
def broker_positions(k=Depends(require_kite)):
    return _account(k, "positions")


@router.get("/broker/orders")
def broker_orders(k=Depends(require_kite)):
    return {"orders": _account(k, "orders"), "live_updates": list(k.ticks.orders)}


# ------------------------------------------------------------------ streaming
@router.get("/stream")
async def stream(request: Request, symbols: str = "", c: Container = Depends(get_container)):
    """Server-Sent Events: ``quote`` events for the requested symbols (and ``order`` events from the
    broker feed). With a WebSocket feed, ticks are pushed as they arrive; otherwise snapshots are sent
    every few seconds with their true data status, so nothing looks live that is not."""
    if c.kite is not None and session_user(request, c) is None:
        raise HTTPException(401, "Sign in with Zerodha to stream market data.")
    syms = [c.market.normalise(s) for s in symbols.split(",") if s.strip()][:100]
    want = set(syms)
    lifetime = 25.0 if ON_VERCEL else 3600.0  # serverless functions are short-lived; EventSource reconnects

    async def gen():
        yield "retry: 3000\n\n"
        started = time.monotonic()
        q = c.ticks.subscribe()
        try:
            last_snapshot = 0.0
            while time.monotonic() - started < lifetime:
                if await request.is_disconnected():
                    break
                if time.monotonic() - last_snapshot > 5:
                    last_snapshot = time.monotonic()
                    quotes = await asyncio.to_thread(lambda: [c.market.live_quote(s) for s in syms])
                    for qd in quotes:
                        yield f"event: quote\ndata: {json.dumps(qd, default=str)}\n\n"
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if msg["type"] == "tick" and msg["data"].get("symbol") in want:
                    qd = await asyncio.to_thread(c.market.live_quote, msg["data"]["symbol"])
                    yield f"event: quote\ndata: {json.dumps(qd, default=str)}\n\n"
                elif msg["type"] == "order":
                    yield f"event: order\ndata: {json.dumps(msg['data'], default=str)}\n\n"
        finally:
            c.ticks.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})


@router.get("/quotes")
def quotes(symbols: str, c: Container = Depends(get_container)):
    """Polling fallback for the live stream."""
    syms = [c.market.normalise(s) for s in symbols.split(",") if s.strip()][:100]
    return {"quotes": [c.market.live_quote(s) for s in syms]}


# ------------------------------------------------------------------ data health
@router.get("/data/status")
def data_status(c: Container = Depends(get_container)):
    return c.market.status_report()


@router.get("/market/index")
def index_chart(name: str = "NIFTY 50", range: str = Query("1M", pattern="^(1D|1W|1M|3M|1Y|5Y)$"),
                c: Container = Depends(get_container)):
    p = c.provider
    if range == "1D":
        fn = getattr(p, "index_intraday", None)
        if fn is None:
            meta = p.unavailable(DataKind.INDICES, "Intraday index data is not available from this data source.")
            data = []
        else:
            data, meta = fn(name)
    else:
        data, meta = p.index_daily(name)
        if data:
            days = {"1W": 7, "1M": 31, "3M": 92, "1Y": 366, "5Y": 1830}[range]
            cutoff = data[-1].t - timedelta(days=days)
            data = [x for x in data if x.t >= cutoff]
    first = data[0].c if data else None
    return {
        "name": name, "range": range, "meta": meta.model_dump(mode="json"), "staleness": staleness(meta),
        "points": [{"t": int(x.t.timestamp()), "o": x.o, "h": x.h, "l": x.l, "c": x.c} for x in data],
        "change_pct": (data[-1].c / first - 1) * 100 if data and first else None,
        "covers_full_range": bool(data) and (range != "5Y" or (data[-1].t - data[0].t).days > 1700),
    }


# ------------------------------------------------------------------ watchlist
class WatchIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=40)
    note: str | None = Field(default=None, max_length=200)


@router.get("/watchlist")
def watchlist(c: Container = Depends(get_container)):
    rows = c.db.query("SELECT symbol, note, added_at FROM watchlist ORDER BY added_at")
    return {"items": [dict(r, quote=c.market.live_quote(r["symbol"])) for r in rows]}


@router.post("/watchlist")
def watch_add(body: WatchIn, c: Container = Depends(get_container)):
    sym = c.market.normalise(body.symbol)
    if c.provider.company(sym) is None:
        raise HTTPException(404, f"Unknown symbol '{sym}'")
    c.db.execute("INSERT OR REPLACE INTO watchlist (symbol, note) VALUES (?, ?)", (sym, body.note))
    return {"ok": True, "symbol": sym}


@router.delete("/watchlist/{symbol}")
def watch_remove(symbol: str, c: Container = Depends(get_container)):
    c.db.execute("DELETE FROM watchlist WHERE symbol = ?", (c.market.normalise(symbol),))
    return {"ok": True}
