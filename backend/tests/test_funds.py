"""Mutual fund module: AMFI parsing, analytics formulas, sample funds and the API."""
from datetime import date, timedelta

import pytest

from app.funds import analytics as fa
from app.funds.models import FundHolding, NavPoint
from app.funds.providers import FileFundProvider, parse_amfi_nav

AMFI = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date

Open Ended Schemes(Equity Scheme - Large Cap Fund)

Example Mutual Fund

100001;INF000A01AA1;-;Example Bluechip Fund - Direct Plan - Growth;123.4567;04-Dec-2026
100002;INF000A01AB9;INF000A01AC7;Example Bluechip Fund - Regular Plan - IDCW;45.10;04-Dec-2026

Open Ended Schemes(Debt Scheme - Liquid Fund)

Other Mutual Fund

200001;INF111B01AA1;-;Other Liquid Fund - Direct Plan - Growth;N.A.;04-Dec-2026
"""


def test_parse_amfi_nav():
    f = parse_amfi_nav(AMFI)
    assert len(f) == 3
    a = f[0]
    assert (a.code, a.amc, a.category, a.asset_class, a.plan, a.option) == (
        "100001", "Example Mutual Fund", "Large Cap Fund", "Equity", "Direct", "Growth")
    assert a.latest_nav == 123.4567 and a.nav_date == date(2026, 12, 4) and a.isins == ["INF000A01AA1"]
    assert f[1].plan == "Regular" and f[1].option == "IDCW" and len(f[1].isins) == 2
    assert f[2].asset_class == "Debt" and f[2].category == "Liquid Fund" and f[2].latest_nav is None


def test_file_provider_uses_cache_and_never_invents(tmp_path):
    p = FileFundProvider(tmp_path, "https://example.invalid/NAVAll.txt", fetch=lambda url: AMFI)
    funds, meta = p.funds()
    assert len(funds) == 3 and meta.status.value == "end_of_day"
    nav, m = p.nav_history("100001")
    assert nav == [] and m.status.value == "unavailable"
    (tmp_path / "nav").mkdir()
    (tmp_path / "nav" / "100001.csv").write_text("date,nav\n2025-12-04,100\n2026-12-04,123.4567\n")
    assert p.nav_history("100001")[0][-1].nav == 123.4567
    offline = FileFundProvider(tmp_path / "empty", "x", fetch=lambda url: (_ for _ in ()).throw(OSError("offline")))
    assert offline.funds()[1].status.value == "unavailable"


def _nav(values, start=date(2021, 1, 1), step=1):
    return [NavPoint(d=start + timedelta(days=i * step), nav=v) for i, v in enumerate(values)]


def test_trailing_returns_absolute_vs_cagr():
    nav = _nav([100 * (1.10 ** (i / 365)) for i in range(365 * 3 + 2)])
    r = {x["period"]: x for x in fa.trailing_returns(nav)}
    assert r["1Y"]["kind"] == "cagr" and r["1Y"]["value"] == pytest.approx(10.0, abs=0.05)
    assert r["3Y"]["value"] == pytest.approx(10.0, abs=0.05)
    assert r["5Y"]["value"] is None and "fewer than" in r["5Y"]["reason"]
    assert r["1M"]["kind"] == "absolute"
    assert "CAGR =" in r["3Y"]["formula"]


def test_max_drawdown_and_sharpe():
    vals = [100 + i * 0.1 for i in range(200)] + [119.9 * (1 - 0.002 * i) for i in range(1, 101)] + [96 + i * 0.05 for i in range(200)]
    risk = fa.risk_metrics(_nav(vals), 6.5)
    assert risk["max_drawdown_pct"] == pytest.approx(-20.0, abs=0.3)
    assert "sharpe_formula" in risk and risk["volatility_1y_pct"] > 0


def test_overlap_and_look_through():
    a = [FundHolding(name="A", asset_class="equity", weight_pct=10, symbol="A", sector="IT"),
         FundHolding(name="B", asset_class="equity", weight_pct=5, symbol="B", sector="Banks"),
         FundHolding(name="Bond", asset_class="debt", weight_pct=85)]
    b = [FundHolding(name="A", asset_class="equity", weight_pct=4, symbol="A", sector="IT"),
         FundHolding(name="C", asset_class="equity", weight_pct=96, symbol="C", sector="Auto")]
    o = fa.overlap(a, b)
    assert o["overlap_pct"] == 4 and o["common_count"] == 1
    lt = fa.look_through([("a", 75000, a), ("b", 25000, b)])
    assert lt["equity_pct"] == pytest.approx(0.75 * 15 + 0.25 * 100)
    assert lt["debt_pct"] == pytest.approx(0.75 * 85)
    top = {s["symbol"]: s for s in lt["stocks"]}
    assert top["A"]["weight_pct"] == pytest.approx(0.75 * 10 + 0.25 * 4) and top["A"]["funds"] == 2


def test_fund_api(client):
    lst = client.get("/api/funds").json()
    assert lst["total"] >= 10 and lst["meta"]["status"] == "sample"
    cats = client.get("/api/funds/categories").json()["categories"]
    assert any(c["asset_class"] == "Debt" for c in cats)
    d = client.get("/api/funds/SMP102").json()
    assert d["allocation"]["equity_pct"] > 80 and d["top_holdings"] and d["returns"]
    assert d["nav_meta"]["status"] == "sample"
    assert d["top_holdings"][0]["in_universe"] in (True, False)
    hyb = client.get("/api/funds/SMP201").json()["allocation"]
    assert hyb["equity_pct"] > 0 and hyb["debt_pct"] > 0
    assert client.get("/api/funds/SMP101/nav", params={"range": "1Y"}).json()["points"]
    cmp_ = client.get("/api/funds/compare", params={"codes": "SMP101,SMP103"}).json()
    assert len(cmp_["growth_of_100"]) == 2 and cmp_["growth_of_100"][0]["points"][0]["value"] == 100
    assert client.get("/api/funds/overlap", params={"a": "SMP101", "b": "SMP106"}).json()["overlap_pct"] is not None
    lt = client.post("/api/funds/look-through", json={"items": [{"code": "SMP101", "amount": 1000}, {"code": "SMP301", "amount": 1000}]}).json()
    assert 45 < lt["equity_pct"] < 52
    assert client.get("/api/funds/coin/holdings").status_code == 409  # needs Kite
    assert client.get("/api/funds/NOPE").status_code == 404
