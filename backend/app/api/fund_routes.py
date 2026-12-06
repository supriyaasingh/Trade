"""Mutual fund research endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.container import Container, get_container
from app.api.live_routes import _account, require_kite

router = APIRouter(prefix="/api/funds")


@router.get("")
def funds(q: str | None = None, category: str | None = None, asset_class: str | None = None, plan: str | None = None,
          sort: str = "1Y", limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
          c: Container = Depends(get_container)):
    return c.funds.list(q, category, asset_class, plan, sort, limit, offset)


@router.get("/categories")
def categories(c: Container = Depends(get_container)):
    return c.funds.categories()


@router.get("/compare")
def compare(codes: str, c: Container = Depends(get_container)):
    cs = [x.strip() for x in codes.split(",") if x.strip()]
    if not 2 <= len(cs) <= 4:
        raise HTTPException(400, "Compare between 2 and 4 funds.")
    return c.funds.compare(cs)


@router.get("/overlap")
def overlap(a: str, b: str, c: Container = Depends(get_container)):
    return c.funds.overlap(a, b)


class LookItem(BaseModel):
    code: str
    amount: float = Field(gt=0)


class LookIn(BaseModel):
    items: list[LookItem] = Field(min_length=1, max_length=20)


@router.post("/look-through")
def look_through(body: LookIn, c: Container = Depends(get_container)):
    return c.funds.look_through([(i.code, i.amount) for i in body.items])


@router.get("/coin/holdings")
def coin_holdings(k=Depends(require_kite), c: Container = Depends(get_container)):
    return c.funds.coin_holdings(_account(k, "mf_holdings"))


@router.get("/{code}")
def detail(code: str, c: Container = Depends(get_container)):
    d = c.funds.detail(code)
    if d is None:
        raise HTTPException(404, "Unknown fund")
    return d


@router.get("/{code}/nav")
def nav(code: str, range: str = Query("3Y", pattern="^(1M|3M|6M|1Y|3Y|5Y|MAX)$"), c: Container = Depends(get_container)):
    return c.funds.nav(code, range)
