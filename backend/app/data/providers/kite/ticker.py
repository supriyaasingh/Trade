"""Kite Connect WebSocket ticker running in a background thread.

* Connects to ``wss://ws.kite.trade`` with the stored access token and subscribes tokens in
  ``full`` mode (LTP, OHLC, volume, totals, 5-level depth).
* Treats >10 s of silence as a dead connection (Kite sends a heartbeat every second).
* Reconnects with exponential backoff capped at 60 s; a 403 handshake means the token expired, so
  it clears the session and waits for a new login instead of hammering the server.
* Text frames carry order updates (postbacks) and errors; they are forwarded to ``on_order``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from typing import Callable

from app.data.providers.kite.parser import parse_message

log = logging.getLogger("stockmind.kite.ticker")
WS_URL = "wss://ws.kite.trade"
MAX_TOKENS = 3000  # per connection


class KiteTicker:
    def __init__(self, api_key: str, token: Callable[[], str | None], on_ticks: Callable[[list[dict]], None],
                 on_order: Callable[[dict], None] | None = None, on_token_error: Callable[[], None] | None = None,
                 connect=None, silence_timeout: float = 10.0):
        self.api_key = api_key
        self._token = token
        self._on_ticks = on_ticks
        self._on_order = on_order or (lambda o: None)
        self._on_token_error = on_token_error or (lambda: None)
        self._connect = connect
        self._silence = silence_timeout
        self._tokens: set[int] = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ws = None
        self.status = {"state": "stopped", "since": time.time(), "reconnects": 0, "last_message_at": None, "note": None,
                       "subscribed": 0}

    def _set(self, state: str, note: str | None = None) -> None:
        self.status.update(state=state, since=time.time(), note=note)

    # ------------------------------------------------------------- control
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._thread_main, name="kite-ticker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._loop and self._ws is not None:
            asyncio.run_coroutine_threadsafe(self._ws.close(), self._loop)

    def subscribe(self, tokens: list[int]) -> None:
        with self._lock:
            new = [t for t in tokens if t not in self._tokens][: max(0, MAX_TOKENS - len(self._tokens))]
            self._tokens.update(new)
            self.status["subscribed"] = len(self._tokens)
        if new and self._loop and self._ws is not None:
            asyncio.run_coroutine_threadsafe(self._send_subscribe(self._ws, new), self._loop)

    # ------------------------------------------------------------- loop
    def _thread_main(self) -> None:
        self._loop = asyncio.new_event_loop()
        try:
            self._loop.run_until_complete(self._run())
        finally:
            self._loop.close()
            self._set("stopped")

    async def _send_subscribe(self, ws, tokens: list[int]) -> None:
        await ws.send(json.dumps({"a": "subscribe", "v": tokens}))
        await ws.send(json.dumps({"a": "mode", "v": ["full", tokens]}))

    async def _run(self) -> None:
        connect = self._connect
        if connect is None:
            from websockets.asyncio.client import connect  # noqa: PLC0415
        backoff = 1.0
        while not self._stop.is_set():
            token = self._token()
            if not token:
                self._set("waiting_for_login", "Sign in with Zerodha to start live streaming.")
                await asyncio.sleep(5)
                continue
            url = f"{WS_URL}?api_key={self.api_key}&access_token={token}"
            try:
                self._set("connecting")
                async with connect(url, max_size=2 ** 22, ping_interval=None) as ws:
                    self._ws = ws
                    self._set("connected")
                    backoff = 1.0
                    with self._lock:
                        tokens = list(self._tokens)
                    if tokens:
                        await self._send_subscribe(ws, tokens)
                    while not self._stop.is_set():
                        msg = await asyncio.wait_for(ws.recv(), timeout=self._silence)
                        self.status["last_message_at"] = time.time()
                        if isinstance(msg, (bytes, bytearray)):
                            ticks = parse_message(bytes(msg))
                            if ticks:
                                self._on_ticks(ticks)
                        else:
                            self._text(msg)
            except asyncio.TimeoutError:
                self._set("reconnecting", "No data for 10 s; reconnecting.")
            except Exception as e:  # noqa: BLE001
                status = getattr(getattr(e, "response", None), "status_code", None)
                if status == 403:
                    self._set("token_expired", "Kite session expired. Sign in again.")
                    self._on_token_error()
                    continue
                self._set("reconnecting", f"{type(e).__name__}: {e}")
                log.warning("ticker disconnected: %s", e)
            finally:
                self._ws = None
            if self._stop.is_set():
                break
            self.status["reconnects"] += 1
            await asyncio.sleep(backoff)
            backoff = min(60.0, backoff * 2)

    def _text(self, msg: str) -> None:
        try:
            body = json.loads(msg)
        except ValueError:
            return
        if body.get("type") == "order":
            self._on_order(body.get("data") or {})
        elif body.get("type") == "error":
            self.status["note"] = str(body.get("data"))
