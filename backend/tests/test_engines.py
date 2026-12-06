from datetime import date

import pytest

from app.analytics.snapshot import SnapshotService
from app.core.datastatus import DataKind, DataMeta, DataStatus
from app.engines.horizons import ENGINES, EngineContext, risk_score
from app.engines.research import research_card
from app.engines.scoring import Component, Metric, combine, scale
from app.scanners.scanners import ScanFilters, run_scanner


@pytest.fixture(scope="module")
def snaps(provider):
    return SnapshotService(provider)


@pytest.fixture(scope="module")
def ctx(provider):
    return EngineContext(breadth=provider.breadth()[0], events=provider.events()[0], today=date(2026, 12, 4))


def test_scale_and_missing_data_excluded():
    assert scale(5, 0, 10) == 50 and scale(-1, 0, 10) == 0 and scale(20, 10, 0) == 0
    comps = [
        Component("a", "A", 60, [Metric("x", "X", 1, "1", 80.0, "")]),
        Component("b", "B", 40, [Metric("y", "Y", None, "n/a", None, "missing")]),
    ]
    r = combine("t", comps)
    assert r.score == pytest.approx(80.0)  # missing component excluded, not zero
    assert r.coverage == pytest.approx(0.6)
    assert r.confidence in ("low", "medium")
    assert "B / Y" in r.missing


def test_engines_use_different_weights(snaps, ctx):
    s = snaps.get("ARVEX")
    weights = {h: tuple(sorted((c.name, c.weight) for c in fn(s, ctx)["score"].components)) for h, fn in ENGINES.items()}
    assert len(set(weights.values())) == 4
    long_w = {c.key: c.weight for c in ENGINES["long"](s, ctx)["score"].components}
    assert long_w == {"growth": 20, "health": 20, "efficiency": 15, "moat": 15, "valuation": 15, "governance": 10, "institutional": 5}


def test_lender_metrics_marked_not_applicable(snaps):
    s = snaps.get("ORIBK")
    assert s.get("de") is None and "lenders" in s.missing["de"]
    assert s.get("roce") is None


def test_qualitative_never_invented(snaps, ctx):
    s = snaps.get("SABDG")  # sample company without analyst input
    r = ENGINES["long"](s, ctx)["score"]
    moat = next(c for c in r.components if c.key == "moat")
    assert moat.score is None
    assert any("moat" in m.lower() for m in r.missing)


def test_intraday_never_actionable_on_sample_data(snaps, ctx):
    for s in snaps.all():
        plan = ENGINES["intraday"](s, ctx)["plan"]
        assert plan["actionable"] is False


def test_stale_data_blocks_intraday():
    from datetime import datetime, timedelta, timezone

    old = DataMeta(source="x", status=DataStatus.LIVE, kind=DataKind.QUOTE, as_of=datetime.now(timezone.utc) - timedelta(minutes=10))
    assert old.is_fresh_for_intraday(60)[0] is False
    fresh = DataMeta(source="x", status=DataStatus.LIVE, kind=DataKind.QUOTE, as_of=datetime.now(timezone.utc))
    assert fresh.is_fresh_for_intraday(60)[0] is True
    delayed = DataMeta(source="x", status=DataStatus.DELAYED, kind=DataKind.QUOTE, as_of=datetime.now(timezone.utc), delay_seconds=900)
    assert delayed.is_fresh_for_intraday(60)[0] is False


def test_risk_score_flags_pledged_realty(snaps):
    assert risk_score(snaps.get("TINDL")).score > risk_score(snaps.get("ARVEX")).score + 30


def test_research_card_answers_all_questions(snaps, ctx):
    card = research_card(snaps.get("KADEF"), "swing", ctx)
    e = card["explanation"]
    for k in ("what_is_happening", "why_appearing", "supporting_data", "what_makes_it_interesting", "could_rise",
              "could_fall", "suitability", "valuation", "downside_risk", "invalidation", "monitor_next"):
        assert e[k], k
    assert card["status"]["code"] in ("strong", "watchlist", "avoid")
    assert "nothing here is investment advice" in card["disclaimer"].lower()
    assert card["data"]["quote"]["status"] == "sample"
    assert any("SYNTHETIC" in x for x in card["confidence"]["limitations"])


def test_governance_flags_force_avoid(snaps, ctx):
    assert research_card(snaps.get("KOSAG"), "long", ctx)["status"]["code"] == "avoid"
    assert research_card(snaps.get("TINDL"), "medium", ctx)["status"]["code"] == "avoid"


def test_scanners(snaps):
    all_s = snaps.all()
    ub = run_scanner("unusual-buying", all_s, ScanFilters(limit=3))
    assert ub[0]["symbol"] in ("KADEF", "BETAC")
    full = {r["symbol"]: r for r in run_scanner("unusual-buying", all_s, ScanFilters(limit=100))}
    assert full["GRNAG"]["anomalies"], "spoofing-like pattern should be flagged"
    assert any("retail" in c for c in full["FLXPK"]["cautions"])
    lp = run_scanner("low-price-potential", all_s, ScanFilters(limit=100))
    assert all(r["price"] <= 500 for r in lp)
    assert all(any("low share price" in c.lower() for c in r["cautions"]) for r in lp)
    fn = run_scanner("future-nifty", all_s, ScanFilters(limit=100))
    assert all("NIFTY 50" not in s.company.indices for s in all_s if s.symbol in {r["symbol"] for r in fn})
    assert all("not a predicted inclusion" in r["cautions"][0] for r in fn)
    eg = run_scanner("emerging-growth", all_s, ScanFilters(limit=100))
    assert all(r["cap_tier"] != "large" for r in eg)


def test_filters(snaps):
    rows = run_scanner("breakouts", snaps.all(), ScanFilters(sectors=["Infrastructure"], limit=100))
    assert all(r["sector"] == "Infrastructure" for r in rows)
