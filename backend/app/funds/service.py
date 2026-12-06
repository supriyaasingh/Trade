"""Mutual fund research service: screening, fund detail, comparison, overlap and look-through."""

from __future__ import annotations

from datetime import timedelta

from app.core.config import Settings
from app.funds import analytics as fa
from app.funds.models import Fund
from app.funds.providers import FileFundProvider, FundProvider, SampleFundProvider


def make_fund_provider(cfg: Settings) -> FundProvider:
    if cfg.fund_provider == "files":
        return FileFundProvider(cfg.fund_data_dir, cfg.amfi_nav_url)
    if cfg.fund_provider == "sample":
        return SampleFundProvider()
    raise ValueError(f"Unknown STOCKMIND_FUND_PROVIDER '{cfg.fund_provider}'. Use 'sample' or 'files'.")


class FundService:
    def __init__(self, cfg: Settings, market_provider=None, snaps=None, provider: FundProvider | None = None):
        self.cfg = cfg
        self.p = provider or make_fund_provider(cfg)
        self.market = market_provider
        self.snaps = snaps
        self._returns: dict[str, dict] = {}

    # ---------------------------------------------------------------- helpers
    def _caps(self) -> dict[str, str]:
        if self.market is None:
            return {}
        try:
            return {c.symbol: c.cap_tier for c in self.market.universe()}
        except Exception:  # noqa: BLE001
            return {}

    def _summary(self, f: Fund) -> dict:
        if f.code not in self._returns:
            nav, _ = self.p.nav_history(f.code)
            tr = {r["period"]: r["value"] for r in fa.trailing_returns(nav)} if nav else {}
            risk = fa.risk_metrics(nav, self.cfg.risk_free_rate_pct) if nav else {}
            self._returns[f.code] = {"returns": tr, "volatility_1y_pct": risk.get("volatility_1y_pct"),
                                     "max_drawdown_pct": risk.get("max_drawdown_pct"), "sharpe_1y": risk.get("sharpe_1y"),
                                     "has_history": bool(nav)}
        return {**f.model_dump(mode="json"), **self._returns[f.code]}

    # ---------------------------------------------------------------- API
    def categories(self) -> dict:
        funds, meta = self.p.funds()
        cats: dict[tuple[str, str], int] = {}
        for f in funds:
            cats[(f.asset_class, f.category)] = cats.get((f.asset_class, f.category), 0) + 1
        return {"categories": [{"asset_class": a, "category": c, "count": n} for (a, c), n in sorted(cats.items())],
                "meta": meta.model_dump(mode="json")}

    def list(self, q: str | None = None, category: str | None = None, asset_class: str | None = None, plan: str | None = None,
             sort: str = "1Y", limit: int = 50, offset: int = 0) -> dict:
        funds, meta = self.p.funds()
        sel = [f for f in funds
               if (not q or q.lower() in f.name.lower() or q.lower() in f.amc.lower() or q == f.code)
               and (not category or f.category == category) and (not asset_class or f.asset_class == asset_class)
               and (not plan or f.plan == plan)]
        rows = [self._summary(f) for f in sel[: max(limit + offset, 500)]] if len(sel) <= 2000 else [f.model_dump(mode="json") for f in sel]
        if sort in ("1M", "3M", "6M", "1Y", "3Y", "5Y"):
            rows.sort(key=lambda r: -((r.get("returns") or {}).get(sort) if (r.get("returns") or {}).get(sort) is not None else -1e9))
        elif sort == "aum":
            rows.sort(key=lambda r: -(r.get("aum_cr") or 0))
        elif sort == "expense":
            rows.sort(key=lambda r: (r.get("expense_ratio_pct") is None, r.get("expense_ratio_pct") or 0))
        else:
            rows.sort(key=lambda r: r["name"])
        return {"total": len(sel), "rows": rows[offset: offset + limit], "meta": meta.model_dump(mode="json"), "provider": self.p.name}

    def detail(self, code: str) -> dict | None:
        f = self.p.fund(code)
        if f is None:
            return None
        nav, nmeta = self.p.nav_history(code)
        hold, hmeta = self.p.portfolio(code)
        caps = self._caps()
        alloc = fa.allocation(hold, caps) if hold else None
        peers = [x for x in self.p.funds()[0] if x.category == f.category and x.code != f.code]
        rank = None
        mine = self._summary(f)["returns"].get("1Y")
        if mine is not None:
            peer_vals = [v for v in (self._summary(x)["returns"].get("1Y") for x in peers[:300]) if v is not None]
            if peer_vals:
                rank = {"period": "1Y", "rank": 1 + sum(v > mine for v in peer_vals), "of": len(peer_vals) + 1}
        top = []
        for h in hold[:15]:
            d = h.model_dump()
            d["in_universe"] = bool(h.symbol and h.symbol in caps)
            top.append(d)
        return {
            "fund": f.model_dump(mode="json"), "nav_meta": nmeta.model_dump(mode="json"), "portfolio_meta": hmeta.model_dump(mode="json"),
            "returns": fa.trailing_returns(nav), "risk": fa.risk_metrics(nav, self.cfg.risk_free_rate_pct) if nav else None,
            "calendar": fa.calendar_returns(nav) if nav else [], "allocation": alloc, "top_holdings": top, "category_rank": rank,
            "peers": [self._summary(x) for x in peers[:8]],
        }

    def nav(self, code: str, range_: str = "3Y") -> dict:
        nav, meta = self.p.nav_history(code)
        if nav and range_ != "MAX":
            days = {"1M": 31, "3M": 92, "6M": 183, "1Y": 366, "3Y": 1096, "5Y": 1827}.get(range_, 1096)
            cut = nav[-1].d - timedelta(days=days)
            nav = [p for p in nav if p.d >= cut]
        return {"code": code, "range": range_, "meta": meta.model_dump(mode="json"),
                "points": [{"time": p.d.isoformat(), "value": p.nav} for p in nav]}

    def compare(self, codes: list[str]) -> dict:
        out, series = [], []
        navs = {c: self.p.nav_history(c)[0] for c in codes}
        common_start = max((n[0].d for n in navs.values() if n), default=None)
        for c in codes:
            f = self.p.fund(c)
            if f is None:
                continue
            hold, _ = self.p.portfolio(c)
            alloc = fa.allocation(hold, self._caps()) if hold else None
            out.append({**self._summary(f), "allocation": alloc and {k: alloc[k] for k in ("equity_pct", "debt_pct", "cash_pct", "top10_pct", "holdings_count")}})
            n = [p for p in navs[c] if common_start and p.d >= common_start]
            if n:
                series.append({"code": c, "name": f.name, "points": [{"time": p.d.isoformat(), "value": round(p.nav / n[0].nav * 100, 2)} for p in n]})
        return {"funds": out, "growth_of_100": series, "common_start": common_start.isoformat() if common_start else None}

    def overlap(self, a: str, b: str) -> dict:
        ha, ma = self.p.portfolio(a)
        hb, mb = self.p.portfolio(b)
        if not ha or not hb:
            return {"overlap_pct": None, "reason": "Portfolio disclosure missing for one of the funds",
                    "meta": [ma.model_dump(mode="json"), mb.model_dump(mode="json")]}
        return fa.overlap(ha, hb)

    def look_through(self, items: list[tuple[str, float]]) -> dict:
        resolved, missing = [], []
        for code, amount in items:
            f = self.p.fund(code)
            hold, _ = self.p.portfolio(code)
            if f is None or not hold:
                missing.append(code)
                continue
            resolved.append((f.name, amount, hold))
        res = fa.look_through(resolved)
        res["missing_portfolios"] = missing
        return res

    def coin_holdings(self, rows: list[dict]) -> dict:
        """Your Coin holdings (from Kite /mf/holdings) mapped to fund data by ISIN."""
        out, items = [], []
        for r in rows:
            isin = r.get("tradingsymbol")
            f = self.p.by_isin(isin) if isin else None
            qty, avg, last = float(r.get("quantity") or 0), float(r.get("average_price") or 0), float(r.get("last_price") or 0)
            inv, cur = qty * avg, qty * last
            out.append({"fund": r.get("fund"), "isin": isin, "folio": r.get("folio"), "quantity": qty, "average_nav": avg,
                        "last_nav": last, "last_nav_date": r.get("last_price_date"), "invested": inv, "current_value": cur,
                        "pnl": cur - inv, "pnl_pct": (cur / inv - 1) * 100 if inv else None,
                        "code": f.code if f else None, "category": f.category if f else None})
            if f:
                items.append((f.code, cur))
        inv = sum(x["invested"] for x in out)
        cur = sum(x["current_value"] for x in out)
        return {"holdings": out, "invested": inv, "current_value": cur, "pnl": cur - inv,
                "look_through": self.look_through(items) if items else None,
                "note": "From your Zerodha Coin account via Kite Connect (read-only)."}
