"""Rule-based alerts, evaluated on demand and by a background task.

Each trigger stores the data timestamp and status it was based on, so a 'sample' or stale
trigger is never confused with a live one.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from app.analytics.snapshot import Snapshot, SnapshotService
from app.core.db import Database
from app.data.providers.base import MarketDataProvider

ALERT_KINDS = {
    "price_above": {"label": "Price target reached", "needs_symbol": True, "default": None, "unit": "Rs"},
    "price_below": {"label": "Stop-loss level reached", "needs_symbol": True, "default": None, "unit": "Rs"},
    "unusual_volume": {"label": "Unusual volume", "needs_symbol": False, "default": 2.0, "unit": "x avg volume"},
    "buying_interest": {"label": "Strong buying interest (OBI)", "needs_symbol": False, "default": 0.3, "unit": "OBI"},
    "breakout": {"label": "Breakout above 40-day high", "needs_symbol": False, "default": 1.5, "unit": "min rel. volume"},
    "breakdown_risk": {"label": "Breakdown risk", "needs_symbol": False, "default": None, "unit": ""},
    "valuation_change": {"label": "P/E falls to or below level", "needs_symbol": True, "default": None, "unit": "x P/E"},
    "quarterly_results": {"label": "Quarterly results upcoming", "needs_symbol": False, "default": 7, "unit": "days"},
    "disclosures": {"label": "Insider / institutional disclosure", "needs_symbol": False, "default": 3, "unit": "days"},
    "announcements": {"label": "Corporate announcement", "needs_symbol": False, "default": 3, "unit": "days"},
}


class AlertService:
    def __init__(self, db: Database, provider: MarketDataProvider, snaps: SnapshotService):
        self.db, self.p, self.snaps = db, provider, snaps

    def list(self) -> list[dict]:
        alerts = self.db.query("SELECT * FROM alerts ORDER BY id DESC")
        for a in alerts:
            a["label"] = ALERT_KINDS.get(a["kind"], {}).get("label", a["kind"])
        return alerts

    def create(self, kind: str, symbol: str | None, threshold: float | None, note: str | None) -> dict:
        spec = ALERT_KINDS.get(kind)
        if spec is None:
            raise ValueError(f"Unknown alert kind {kind}")
        if spec["needs_symbol"] and not symbol:
            raise ValueError(f"Alert '{kind}' needs a symbol")
        if symbol and self.p.company(symbol) is None:
            raise ValueError(f"Unknown symbol {symbol}")
        if threshold is None:
            threshold = spec["default"]
        if threshold is None and kind in ("price_above", "price_below", "valuation_change"):
            raise ValueError(f"Alert '{kind}' needs a threshold")
        aid = self.db.execute("INSERT INTO alerts(symbol, kind, threshold, note) VALUES (?,?,?,?)",
                              (symbol.upper() if symbol else None, kind, threshold, note))
        return self.db.query("SELECT * FROM alerts WHERE id=?", (aid,))[0]

    def delete(self, aid: int) -> None:
        self.db.execute("DELETE FROM alerts WHERE id=?", (aid,))

    def set_active(self, aid: int, active: bool) -> None:
        self.db.execute("UPDATE alerts SET active=? WHERE id=?", (1 if active else 0, aid))

    def events(self, limit: int = 100) -> list[dict]:
        rows = self.db.query(
            "SELECT e.*, a.kind, a.symbol AS alert_symbol FROM alert_events e JOIN alerts a ON a.id=e.alert_id "
            "ORDER BY e.id DESC LIMIT ?", (limit,))
        for r in rows:
            r["evidence"] = json.loads(r["evidence"]) if r["evidence"] else None
        return rows

    # ---- evaluation
    def evaluate(self, today: date | None = None) -> list[dict]:
        today = today or date.today()
        snaps = {s.symbol: s for s in self.snaps.all()}
        events, _ = self.p.events()
        anns, _ = self.p.announcements()
        fired = []
        for a in self.db.query("SELECT * FROM alerts WHERE active=1"):
            targets = [snaps[a["symbol"]]] if a["symbol"] and a["symbol"] in snaps else (
                [] if a["symbol"] else list(snaps.values()))
            for s in targets:
                hit = self._check(a, s, events, anns, today)
                if hit is None:
                    continue
                msg, evidence = hit
                as_of = s.quote_meta.as_of.isoformat() if s.quote_meta.as_of else None
                evidence["data_status"] = s.quote_meta.status.value
                dup = self.db.query("SELECT 1 FROM alert_events WHERE alert_id=? AND message=? AND IFNULL(data_as_of,'')=IFNULL(?, '')",
                                    (a["id"], msg, as_of))
                if not dup:
                    self.db.execute("INSERT INTO alert_events(alert_id, data_as_of, message, evidence) VALUES (?,?,?,?)",
                                    (a["id"], as_of, msg, json.dumps(evidence, default=str)))
                fired.append({"alert_id": a["id"], "kind": a["kind"], "symbol": s.symbol, "message": msg,
                              "evidence": evidence, "data_as_of": as_of, "new": not dup})
        return fired

    def _check(self, a: dict, s: Snapshot, events, anns, today: date):
        k, th = a["kind"], a["threshold"]
        price = s.get("price")
        if k == "price_above" and price is not None and price >= th:
            return f"{s.symbol} reached {price:,.2f} (target {th:,.2f}).", {"price": price, "target": th}
        if k == "price_below" and price is not None and price <= th:
            return f"{s.symbol} fell to {price:,.2f} (stop-loss level {th:,.2f}).", {"price": price, "stop": th}
        if k == "unusual_volume" and (s.get("rvol") or 0) >= th:
            return f"{s.symbol} volume is {s.get('rvol'):.1f}x its 20-day average.", {"rvol": s.get("rvol")}
        if k == "buying_interest" and (s.get("obi") or -1) >= th:
            return (f"{s.symbol} order book imbalance {s.get('obi'):+.2f}: pending buy quantity dominates. "
                    "Pending orders can be cancelled."), {"obi": s.get("obi"), "buy_qty": s.get("buy_qty"), "sell_qty": s.get("sell_qty")}
        if k == "breakout":
            hi = s.get("high_40d_prior")
            if price and hi and price > hi and (s.get("rvol") or 0) >= th:
                return f"{s.symbol} broke above its 40-day high {hi:,.2f} on {s.get('rvol'):.1f}x volume.", {"price": price, "high_40d": hi}
        if k == "breakdown_risk":
            lo, e50 = s.get("low_20d_prior"), s.get("ema50")
            if price and lo and price < lo:
                return f"{s.symbol} broke below its 20-day low {lo:,.2f}.", {"price": price, "low_20d": lo}
            if price and e50 and price < e50 and (s.get("rvol") or 0) >= 1.3 and (s.get("change_pct") or 0) < 0:
                return f"{s.symbol} closed below its 50-day EMA ({e50:,.2f}) on rising volume.", {"price": price, "ema50": e50}
        if k == "valuation_change" and s.get("pe") and s.get("pe") <= th:
            return f"{s.symbol} P/E is {s.get('pe'):.1f}x, at or below your level of {th:.1f}x.", {"pe": s.get("pe")}
        if k == "quarterly_results":
            for e in events:
                if e.symbol == s.symbol and e.kind == "results" and 0 <= (e.date - today).days <= th:
                    return f"{s.symbol}: {e.title} on {e.date.isoformat()}.", {"date": e.date.isoformat()}
        if k in ("disclosures", "announcements"):
            cats = {"insider", "institutional", "bulk_deal"} if k == "disclosures" else {"corporate", "results"}
            since = datetime.now(timezone.utc) - timedelta(days=th)
            ref = max((x.timestamp for x in anns), default=None)
            if ref and ref < since:  # sample / historical data: measure relative to the latest announcement
                since = ref - timedelta(days=th)
            for x in anns:
                if x.symbol == s.symbol and x.category in cats and x.timestamp >= since:
                    return f"{s.symbol}: {x.title}", {"category": x.category, "time": x.timestamp.isoformat()}
        return None
