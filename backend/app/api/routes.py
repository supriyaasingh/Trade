"""HTTP API. All responses that carry market data include its provenance (source, status, as_of)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.alerts.service import ALERT_KINDS
from app.analytics import glossary
from app.api.container import Container, get_container
from app.engines.horizons import ENGINES, HORIZONS, fundamental_score, risk_score, technical_score, valuation_score
from app.engines.market import compare, formulas_for, market_overview
from app.engines.research import CARD_DISCLAIMER, research_card, status_for
from app.scanners.scanners import SCANNERS, ScanFilters, run_scanner

router = APIRouter(prefix="/api")
Horizon = Literal["intraday", "swing", "medium", "long"]


def _filters(
    sector: list[str] = Query(default=[]),
    cap: list[str] = Query(default=[]),
    index: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_traded_value_cr: float | None = None,
    min_volume: float | None = None,
    min_score: float = 0.0,
    limit: int = Query(default=50, ge=1, le=500),
) -> ScanFilters:
    return ScanFilters(sectors=sector, cap_tiers=cap, index=index, min_price=min_price, max_price=max_price,
                       min_traded_value_cr=min_traded_value_cr, min_volume=min_volume, min_score=min_score, limit=limit)


def _snap(c: Container, symbol: str):
    s = c.snaps.get(symbol)
    if s is None:
        raise HTTPException(404, f"Unknown or delisted symbol '{symbol}'")
    return s


# ------------------------------------------------------------------ meta
@router.get("/health")
def health():
    return {"ok": True}


@router.get("/meta")
def meta(c: Container = Depends(get_container)):
    return {
        "provider": c.provider.describe(),
        "reference_date": c.reference_date().isoformat(),
        "horizons": HORIZONS,
        "scanners": {k: {"title": v[0], "description": v[1]} for k, v in SCANNERS.items()},
        "alert_kinds": ALERT_KINDS,
        "disclaimer": CARD_DISCLAIMER,
        "intraday_max_staleness_s": c.cfg.intraday_max_staleness_s,
    }


@router.get("/market/overview")
def overview(c: Container = Depends(get_container)):
    return market_overview(c.provider, c.snaps, c.ctx())


# ------------------------------------------------------------------ universe & scanners
@router.get("/universe")
def universe(f: ScanFilters = Depends(_filters), horizon: Horizon = "long", c: Container = Depends(get_container)):
    ctx = c.ctx()
    rows = []
    for s in c.snaps.all():
        if not f.accept(s):
            continue
        sc = ENGINES[horizon](s, ctx)["score"]
        rows.append({
            "symbol": s.symbol, "name": s.company.name, "sector": s.company.sector, "cap_tier": s.company.cap_tier,
            "indices": s.company.indices, "price": s.get("price"), "change_pct": s.get("change_pct"),
            "market_cap_cr": s.get("market_cap_cr"), "pe": s.get("pe"), "roe": s.get("roe"),
            "volume": s.get("volume"), "median_traded_value_cr": s.get("median_traded_value_cr"),
            "score": None if sc.score is None else round(sc.score, 1), "confidence": sc.confidence,
            "data_status": s.quote_meta.status.value,
        })
    rows = [r for r in rows if (r["score"] or 0) >= f.min_score]
    rows.sort(key=lambda r: -(r["score"] or 0))
    sectors = sorted({s.company.sector for s in c.snaps.all()})
    return {"horizon": horizon, "rows": rows[: f.limit], "sectors": sectors, "count": len(rows)}


@router.get("/scanners/{name}")
def scanner(name: str, f: ScanFilters = Depends(_filters), c: Container = Depends(get_container)):
    if name not in SCANNERS:
        raise HTTPException(404, f"Unknown scanner '{name}'. Options: {', '.join(SCANNERS)}")
    title, desc = SCANNERS[name]
    return {"name": name, "title": title, "description": desc, "results": run_scanner(name, c.snaps.all(), f)}


@router.get("/engines/{horizon}")
def engine(horizon: Horizon, f: ScanFilters = Depends(_filters), c: Container = Depends(get_container)):
    ctx = c.ctx()
    rows = []
    for s in c.snaps.all():
        if not f.accept(s):
            continue
        res = ENGINES[horizon](s, ctx)
        sc = res["score"]
        if sc.score is None or sc.score < f.min_score:
            continue
        risk = risk_score(s)
        rows.append({
            "symbol": s.symbol, "name": s.company.name, "sector": s.company.sector, "cap_tier": s.company.cap_tier,
            "price": s.get("price"), "change_pct": s.get("change_pct"), "market_cap_cr": s.get("market_cap_cr"),
            "score": round(sc.score, 1), "confidence": sc.confidence, "uncertainty": sc.uncertainty,
            "risk_score": None if risk.score is None else round(risk.score, 1),
            "status": status_for(sc, risk, s),
            "strengths": sc.strengths[:3], "weaknesses": sc.weaknesses[:3],
            "components": [{"name": x.name, "weight": x.weight, "score": None if x.score is None else round(x.score, 1)} for x in sc.components],
            "plan": res.get("plan"), "scenarios": res.get("scenarios"),
            "data_status": s.quote_meta.status.value,
            "as_of": s.quote_meta.as_of.isoformat() if s.quote_meta.as_of else None,
        })
    rows.sort(key=lambda r: -r["score"])
    return {"horizon": horizon, "label": HORIZONS[horizon], "results": rows[: f.limit]}


# ------------------------------------------------------------------ stocks
@router.get("/stocks/{symbol}/card")
def card(symbol: str, horizon: Horizon = "long", c: Container = Depends(get_container)):
    return research_card(_snap(c, symbol), horizon, c.ctx())


@router.get("/stocks/{symbol}/scores")
def scores(symbol: str, c: Container = Depends(get_container)):
    s = _snap(c, symbol)
    ctx = c.ctx()
    out = {h: fn(s, ctx)["score"].to_dict() for h, fn in ENGINES.items()}
    out.update({"technical": technical_score(s).to_dict(), "fundamental": fundamental_score(s).to_dict(),
                "valuation": valuation_score(s).to_dict(), "risk": risk_score(s).to_dict()})
    return out


@router.get("/stocks/{symbol}/candles")
def candles(symbol: str, interval: Literal["1d", "5m"] = "1d", c: Container = Depends(get_container)):
    s = _snap(c, symbol)
    data, meta = (c.provider.daily_candles(s.symbol) if interval == "1d" else c.provider.intraday_candles(s.symbol))
    idx, _ = c.provider.index_daily("NIFTY 50") if interval == "1d" else ([], None)
    return {
        "symbol": s.symbol, "interval": interval, "meta": meta.model_dump(mode="json"),
        "candles": [{"t": int(x.t.timestamp()), "o": round(x.o, 2), "h": round(x.h, 2), "l": round(x.l, 2), "c": round(x.c, 2),
                     "v": x.v, "d": x.delivery_qty} for x in data],
        "benchmark": [{"t": int(x.t.timestamp()), "c": round(x.c, 2)} for x in idx],
    }


@router.get("/stocks/{symbol}/financials")
def financials(symbol: str, c: Container = Depends(get_container)):
    s = _snap(c, symbol)
    return {
        "symbol": s.symbol, "unit": "Rs crore (EPS and DPS in Rs per share)",
        "annual": [a.model_dump() for a in s.annual], "quarterly": [q.model_dump(mode="json") for q in s.quarterly],
        "shareholding": [h.model_dump() for h in s.shareholding], "meta": s.fin_meta.model_dump(mode="json"),
    }


@router.get("/stocks/{symbol}/formulas")
def formulas(symbol: str, c: Container = Depends(get_container)):
    s = _snap(c, symbol)
    return {"symbol": s.symbol, "formulas": formulas_for(s), "data_status": s.fin_meta.status.value}


@router.get("/stocks/{symbol}/orderbook")
def orderbook(symbol: str, c: Container = Depends(get_container)):
    from app.scanners.scanners import detect_order_book_anomalies

    s = _snap(c, symbol)
    return {"symbol": s.symbol, "meta": s.book_meta.model_dump(mode="json"),
            "snapshots": [b.model_dump(mode="json") for b in s.book], "anomalies": detect_order_book_anomalies(s)}


@router.get("/stocks/{symbol}/prediction")
def prediction(symbol: str, horizon: int = Query(21, ge=5, le=63), model: Literal["logistic", "gradient_boosting"] = "logistic",
               c: Container = Depends(get_container)):
    _snap(c, symbol)
    return c.predictions.predict(symbol, horizon, model)


@router.get("/models/report")
def model_report(horizon: int = Query(21, ge=5, le=63), model: Literal["logistic", "gradient_boosting"] = "logistic",
                 c: Container = Depends(get_container)):
    return c.predictions.report(horizon, model)


@router.get("/compare")
def compare_route(symbols: str, c: Container = Depends(get_container)):
    syms = [x.strip().upper() for x in symbols.split(",") if x.strip()]
    if not 2 <= len(syms) <= 5:
        raise HTTPException(400, "Compare between 2 and 5 symbols.")
    return compare([_snap(c, x) for x in syms], c.ctx())


# ------------------------------------------------------------------ learn
@router.get("/learn")
def learn_all():
    return glossary.all_entries()


@router.get("/learn/{key}")
def learn(key: str):
    e = glossary.get(key)
    if e is None:
        raise HTTPException(404, "No entry")
    return e


# ------------------------------------------------------------------ portfolio
class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PositionIn(BaseModel):
    symbol: str
    quantity: float = Field(gt=0)
    avg_price: float = Field(gt=0)
    bought_on: str | None = None
    notes: str | None = Field(default=None, max_length=500)


@router.get("/portfolios")
def portfolios(c: Container = Depends(get_container)):
    return c.portfolio.list()


@router.post("/portfolios")
def create_portfolio(body: PortfolioIn, c: Container = Depends(get_container)):
    return c.portfolio.create(body.name)


@router.delete("/portfolios/{pid}")
def delete_portfolio(pid: int, c: Container = Depends(get_container)):
    c.portfolio.delete(pid)
    return {"ok": True}


@router.get("/portfolios/{pid}")
def analyse_portfolio(pid: int, max_position_pct: float = 15.0, max_sector_pct: float = 35.0, c: Container = Depends(get_container)):
    try:
        return c.portfolio.analyse(pid, max_position_pct, max_sector_pct)
    except KeyError:
        raise HTTPException(404, "Portfolio not found") from None


@router.post("/portfolios/{pid}/positions")
def add_position(pid: int, body: PositionIn, c: Container = Depends(get_container)):
    try:
        return c.portfolio.add_position(pid, body.symbol, body.quantity, body.avg_price, body.bought_on, body.notes)
    except KeyError:
        raise HTTPException(404, "Portfolio not found") from None
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.delete("/portfolios/{pid}/positions/{position_id}")
def remove_position(pid: int, position_id: int, c: Container = Depends(get_container)):
    c.portfolio.remove_position(pid, position_id)
    return {"ok": True}


# ------------------------------------------------------------------ alerts
class AlertIn(BaseModel):
    kind: str
    symbol: str | None = None
    threshold: float | None = None
    note: str | None = Field(default=None, max_length=300)


class AlertPatch(BaseModel):
    active: bool


@router.get("/alerts")
def alerts(c: Container = Depends(get_container)):
    return {"alerts": c.alerts.list(), "kinds": ALERT_KINDS}


@router.post("/alerts")
def create_alert(body: AlertIn, c: Container = Depends(get_container)):
    try:
        return c.alerts.create(body.kind, body.symbol, body.threshold, body.note)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.patch("/alerts/{aid}")
def patch_alert(aid: int, body: AlertPatch, c: Container = Depends(get_container)):
    c.alerts.set_active(aid, body.active)
    return {"ok": True}


@router.delete("/alerts/{aid}")
def delete_alert(aid: int, c: Container = Depends(get_container)):
    c.alerts.delete(aid)
    return {"ok": True}


@router.post("/alerts/evaluate")
def evaluate_alerts(c: Container = Depends(get_container)):
    return {"triggered": c.alerts.evaluate(c.reference_date())}


@router.get("/alerts/events")
def alert_events(limit: int = Query(100, ge=1, le=1000), c: Container = Depends(get_container)):
    return c.alerts.events(limit)


# ------------------------------------------------------------------ screener
SCREEN_METRICS = {  # query param -> (snapshot key, comparison)
    "min_mcap_cr": ("market_cap_cr", "ge"), "max_mcap_cr": ("market_cap_cr", "le"),
    "min_volume": ("volume", "ge"), "min_rvol": ("rvol", "ge"), "max_pe": ("pe", "le"),
    "min_revenue_cagr": ("revenue_cagr_3y", "ge"), "min_profit_cagr": ("profit_cagr_3y", "ge"),
    "min_roce": ("roce", "ge"), "max_de": ("de", "le"), "min_institutional": ("institutional_pct", "ge"),
}


@router.get("/screener")
def screener(
    horizon: Horizon = "long",
    sector: list[str] = Query(default=[]),
    cap: list[str] = Query(default=[]),
    min_price: float | None = None, max_price: float | None = None,
    min_mcap_cr: float | None = None, max_mcap_cr: float | None = None,
    min_volume: float | None = None, min_rvol: float | None = None, max_pe: float | None = None,
    min_revenue_cagr: float | None = None, min_profit_cagr: float | None = None,
    min_roce: float | None = None, max_de: float | None = None, min_institutional: float | None = None,
    min_score: float = 0.0, limit: int = Query(200, ge=1, le=1000),
    c: Container = Depends(get_container),
):
    """Multi-factor screen. A stock missing a filtered metric is excluded and counted, never assumed to pass."""
    given = {k: v for k, v in locals().items() if k in SCREEN_METRICS and v is not None}
    ctx = c.ctx()
    rows, excluded_missing = [], {}
    for s in c.snaps.all():
        if sector and s.company.sector not in sector:
            continue
        if cap and s.company.cap_tier not in cap:
            continue
        px = s.get("price")
        if (min_price is not None and (px is None or px < min_price)) or (max_price is not None and (px is None or px > max_price)):
            continue
        ok = True
        for param, val in given.items():
            key, op = SCREEN_METRICS[param]
            v = s.get(key)
            if v is None:
                excluded_missing[key] = excluded_missing.get(key, 0) + 1
                ok = False
                break
            if (op == "ge" and v < val) or (op == "le" and v > val):
                ok = False
                break
        if not ok:
            continue
        res = ENGINES[horizon](s, ctx)
        sc = res["score"]
        if sc.score is None or sc.score < min_score:
            continue
        risk = risk_score(s)
        plan = res.get("plan")
        rows.append({
            "symbol": s.symbol, "name": s.company.name, "sector": s.company.sector, "cap_tier": s.company.cap_tier,
            "price": px, "change_pct": s.get("change_pct"), "market_cap_cr": s.get("market_cap_cr"), "pe": s.get("pe"),
            "revenue_cagr_3y": s.get("revenue_cagr_3y"), "profit_cagr_3y": s.get("profit_cagr_3y"), "roce": s.get("roce"),
            "de": s.get("de"), "institutional_pct": s.get("institutional_pct"), "rvol": s.get("rvol"), "volume": s.get("volume"),
            "score": round(sc.score, 1), "confidence": sc.confidence, "coverage": round(sc.coverage, 2), "uncertainty": sc.uncertainty,
            "risk_score": None if risk.score is None else round(risk.score, 1), "status": status_for(sc, risk, s),
            "strength": sc.strengths[0] if sc.strengths else None, "weakness": sc.weaknesses[0] if sc.weaknesses else None,
            "plan": None if not plan else {k: plan.get(k) for k in ("available", "actionable", "illustrative_only", "setup", "entry_zone",
                                                                     "stop_loss", "target_1", "target_2", "risk_reward_t1", "bias")},
            "data_status": s.quote_meta.status.value, "as_of": s.quote_meta.as_of.isoformat() if s.quote_meta.as_of else None,
        })
    rows.sort(key=lambda r: -r["score"])
    return {"horizon": horizon, "label": HORIZONS[horizon], "count": len(rows), "rows": rows[:limit],
            "excluded_missing": excluded_missing, "sectors": sorted({s.company.sector for s in c.snaps.all()}),
            "cap_tiers": sorted({s.company.cap_tier for s in c.snaps.all()})}
