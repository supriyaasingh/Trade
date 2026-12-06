"""Parser for Kite Connect WebSocket binary market-data messages.

Message layout (big-endian): 2 bytes packet count, then for each packet 2 bytes length + packet.
Packet sizes: 8 (LTP), 28/32 (index quote/full), 44 (quote), 184 (full, with 5-level depth).
Prices arrive as integers in paise (divide by 100); currency derivatives use other divisors.
A 1-byte message is a heartbeat.
"""

from __future__ import annotations

import struct
from datetime import datetime, timezone

SEG_INDICES = 9
SEG_CDS = 3
SEG_BCD = 6


def _divisor(token: int) -> float:
    seg = token & 0xFF
    if seg == SEG_CDS:
        return 1e7
    if seg == SEG_BCD:
        return 1e4
    return 100.0


def _ts(x: int) -> datetime | None:
    return datetime.fromtimestamp(x, timezone.utc) if x else None


def parse_packet(p: bytes) -> dict | None:
    n = len(p)
    if n < 8:
        return None
    token = struct.unpack(">I", p[0:4])[0]
    d = _divisor(token)
    seg = token & 0xFF
    if n == 8:
        return {"instrument_token": token, "mode": "ltp", "tradable": seg != SEG_INDICES,
                "last_price": struct.unpack(">i", p[4:8])[0] / d}
    if n in (28, 32):
        ltp, high, low, open_, close, change = struct.unpack(">iiiiii", p[4:28])
        out = {"instrument_token": token, "mode": "full" if n == 32 else "quote", "tradable": False,
               "last_price": ltp / d, "ohlc": {"high": high / d, "low": low / d, "open": open_ / d, "close": close / d},
               "change": (ltp - close) * 100 / close if close else 0.0}
        if n == 32:
            out["exchange_timestamp"] = _ts(struct.unpack(">I", p[28:32])[0])
        return out
    if n in (44, 184):
        (ltp, last_qty, avg, vol, buy_q, sell_q, open_, high, low, close) = struct.unpack(">iiiiiiiiii", p[4:44])
        out = {
            "instrument_token": token, "mode": "quote" if n == 44 else "full", "tradable": seg != SEG_INDICES,
            "last_price": ltp / d, "last_traded_quantity": last_qty, "average_traded_price": avg / d,
            "volume_traded": vol, "total_buy_quantity": buy_q, "total_sell_quantity": sell_q,
            "ohlc": {"open": open_ / d, "high": high / d, "low": low / d, "close": close / d},
            "change": (ltp - close) * 100 / close if close else 0.0,
        }
        if n == 184:
            last_trade, oi, oi_hi, oi_lo, exch = struct.unpack(">IIIII", p[44:64])
            out.update(last_trade_time=_ts(last_trade), oi=oi, oi_day_high=oi_hi, oi_day_low=oi_lo, exchange_timestamp=_ts(exch))
            buy, sell = [], []
            for i in range(10):
                qty, price, orders = struct.unpack(">iiH", p[64 + i * 12: 64 + i * 12 + 10])
                (buy if i < 5 else sell).append({"quantity": qty, "price": price / d, "orders": orders})
            out["depth"] = {"buy": buy, "sell": sell}
        return out
    return None


def parse_message(data: bytes) -> list[dict]:
    if len(data) < 2:
        return []  # heartbeat
    count = struct.unpack(">H", data[0:2])[0]
    out, j = [], 2
    for _ in range(count):
        if j + 2 > len(data):
            break
        ln = struct.unpack(">H", data[j:j + 2])[0]
        pkt = parse_packet(data[j + 2:j + 2 + ln])
        if pkt:
            out.append(pkt)
        j += 2 + ln
    return out
