"""Paper-trading portfolio analytics. No live orders are ever placed."""

from __future__ import annotations

import numpy as np

from app.analytics.indicators import max_drawdown
from app.analytics.snapshot import SnapshotService
from app.core.db import Database
from app.data.providers.base import MarketDataProvider

PAPER_NOTE = ("Paper portfolio: virtual positions for learning and tracking. StockMind does not place real orders; "
              "live trading would need explicit authorisation and a regulated broker integration.")


class PortfolioService:
    def __init__(self, db: Database, provider: MarketDataProvider, snaps: SnapshotService):
        self.db, self.p, self.snaps = db, provider, snaps

    # ---- CRUD
    def list(self) -> list[dict]:
        return self.db.query("SELECT * FROM portfolios ORDER BY id")

    def create(self, name: str) -> dict:
        pid = self.db.execute("INSERT INTO portfolios(name) VALUES (?)", (name,))
        return self.db.query("SELECT * FROM portfolios WHERE id=?", (pid,))[0]

    def delete(self, pid: int) -> None:
        self.db.execute("DELETE FROM portfolios WHERE id=?", (pid,))

    def add_position(self, pid: int, symbol: str, quantity: float, avg_price: float, bought_on: str | None, notes: str | None) -> dict:
        if not self.db.query("SELECT 1 FROM portfolios WHERE id=?", (pid,)):
            raise KeyError("portfolio not found")
        if self.p.company(symbol) is None:
            raise ValueError(f"Unknown symbol {symbol}")
        new_id = self.db.execute(
            "INSERT INTO positions(portfolio_id, symbol, quantity, avg_price, bought_on, notes) VALUES (?,?,?,?,?,?)",
            (pid, symbol.upper(), quantity, avg_price, bought_on, notes),
        )
        return self.db.query("SELECT * FROM positions WHERE id=?", (new_id,))[0]

    def remove_position(self, pid: int, position_id: int) -> None:
        self.db.execute("DELETE FROM positions WHERE id=? AND portfolio_id=?", (position_id, pid))

    # ---- analytics
    def analyse(self, pid: int, max_position_pct: float = 15.0, max_sector_pct: float = 35.0) -> dict:
        port = self.db.query("SELECT * FROM portfolios WHERE id=?", (pid,))
        if not port:
            raise KeyError("portfolio not found")
        rows = self.db.query("SELECT * FROM positions WHERE portfolio_id=? ORDER BY id", (pid,))
        holdings = []
        total_cost = total_value = 0.0
        statuses = []
        for r in rows:
            snap = self.snaps.get(r["symbol"])
            quote, meta = self.p.quote(r["symbol"])
            price = quote.ltp if quote else None
            cost = r["quantity"] * r["avg_price"]
            value = r["quantity"] * price if price else None
            total_cost += cost
            total_value += value or 0.0
            holdings.append({
                **r,
                "name": snap.company.name if snap else r["symbol"],
                "sector": snap.company.sector if snap else "Unknown",
                "cap_tier": snap.company.cap_tier if snap else None,
                "price": price,
                "cost": cost,
                "value": value,
                "pnl": None if value is None else value - cost,
                "pnl_pct": None if value is None else (value / cost - 1) * 100,
                "day_change_pct": quote.change_pct if quote else None,
                "data_status": meta.status.value,
                "as_of": meta.as_of.isoformat() if meta.as_of else None,
                "vol_ann": snap.get("vol_ann") if snap else None,
            })
            statuses.append(meta.status.value)
        for h in holdings:
            h["weight_pct"] = (h["value"] / total_value * 100) if h["value"] and total_value else 0.0

        sectors: dict[str, float] = {}
        tiers: dict[str, float] = {}
        for h in holdings:
            sectors[h["sector"]] = sectors.get(h["sector"], 0) + h["weight_pct"]
            if h["cap_tier"]:
                tiers[h["cap_tier"]] = tiers.get(h["cap_tier"], 0) + h["weight_pct"]
        w = np.array([h["weight_pct"] / 100 for h in holdings]) if holdings else np.array([])
        hhi = float((w ** 2).sum()) if w.size else 0.0
        sector_w = np.array(list(sectors.values())) / 100 if sectors else np.array([])
        sector_hhi = float((sector_w ** 2).sum()) if sector_w.size else 0.0

        risk = self._risk(holdings)
        rebalance = []
        for h in holdings:
            if h["weight_pct"] > max_position_pct and h["value"]:
                excess = (h["weight_pct"] - max_position_pct) / 100 * total_value
                rebalance.append({
                    "type": "position", "symbol": h["symbol"],
                    "message": f"{h['symbol']} is {h['weight_pct']:.1f}% of the portfolio (limit {max_position_pct:.0f}%). "
                               f"Trimming about Rs {excess:,.0f} would bring it back within the limit.",
                    "amount": round(excess, 2),
                })
        for sec, wt in sectors.items():
            if wt > max_sector_pct:
                rebalance.append({
                    "type": "sector", "sector": sec,
                    "message": f"{sec} is {wt:.1f}% of the portfolio (limit {max_sector_pct:.0f}%): concentrated sector exposure.",
                    "amount": round((wt - max_sector_pct) / 100 * total_value, 2),
                })
        small = tiers.get("small", 0) + tiers.get("micro", 0)
        if small > 30:
            rebalance.append({"type": "size", "message": f"{small:.0f}% in small/micro caps: higher volatility and liquidity risk."})

        return {
            "portfolio": port[0],
            "note": PAPER_NOTE,
            "data_status": sorted(set(statuses)),
            "summary": {
                "positions": len(holdings),
                "total_cost": round(total_cost, 2),
                "total_value": round(total_value, 2),
                "pnl": round(total_value - total_cost, 2),
                "pnl_pct": round((total_value / total_cost - 1) * 100, 2) if total_cost else None,
            },
            "holdings": holdings,
            "allocation": {
                "by_sector": {k: round(v, 2) for k, v in sorted(sectors.items(), key=lambda x: -x[1])},
                "by_cap_tier": {k: round(v, 2) for k, v in tiers.items()},
            },
            "diversification": {
                "hhi": round(hhi, 4),
                "effective_positions": round(1 / hhi, 2) if hhi else 0,
                "sector_hhi": round(sector_hhi, 4),
                "effective_sectors": round(1 / sector_hhi, 2) if sector_hhi else 0,
                "explanation": ("Effective positions = 1 / sum of squared weights. Ten equal positions give 10; "
                                "one dominant position pulls it towards 1."),
            },
            "risk": risk,
            "rebalancing": rebalance,
        }

    def _risk(self, holdings: list[dict]) -> dict:
        valid = [h for h in holdings if h["value"]]
        if not valid:
            return {"available": False}
        series = []
        for h in valid:
            d, _ = self.p.daily_candles(h["symbol"])
            series.append(np.array([c.c for c in d[-253:]]))
        n = min(len(x) for x in series)
        if n < 30:
            return {"available": False, "reason": "Not enough shared price history"}
        prices = np.vstack([x[-n:] for x in series])
        rets = np.diff(prices, axis=1) / prices[:, :-1]
        w = np.array([h["value"] for h in valid])
        w = w / w.sum()
        port_r = w @ rets
        idx, _ = self.p.index_daily("NIFTY 50")
        ic = np.array([c.c for c in idx[-n:]])
        ir = np.diff(ic) / ic[:-1]
        beta = float(np.cov(port_r, ir)[0, 1] / ir.var()) if ir.var() > 0 else None
        qty = np.array([h["quantity"] for h in valid])
        value_path = (prices * qty[:, None]).sum(axis=0)
        cov = np.cov(rets)
        cov = np.atleast_2d(cov)
        port_var = float(w @ cov @ w)
        contrib = (w * (cov @ w)) / port_var if port_var > 0 else np.zeros_like(w)
        return {
            "available": True,
            "volatility_ann_pct": round(float(port_r.std() * np.sqrt(252) * 100), 2),
            "beta_vs_nifty": None if beta is None else round(beta, 2),
            "var95_1d_pct": round(float(np.percentile(port_r, 5) * 100), 2),
            "max_drawdown_pct": round(max_drawdown(value_path) * 100, 2),
            "return_period_pct": round(float((value_path[-1] / value_path[0] - 1) * 100), 2),
            "lookback_sessions": int(n),
            "risk_contribution": [
                {"symbol": h["symbol"], "weight_pct": round(float(wi * 100), 2), "risk_share_pct": round(float(ci * 100), 2)}
                for h, wi, ci in zip(valid, w, contrib)
            ],
            "method": ("Uses the current holdings' quantities over the last year of prices (a hypothetical "
                       "'if held throughout' path), so it shows the risk of today's mix, not your actual trade history."),
        }
