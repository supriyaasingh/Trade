import numpy as np

from app.prediction.costs import CostModel
from app.prediction.features import build_dataset
from app.prediction.model import walk_forward


def test_costs_include_statutory_charges():
    c = CostModel()
    buy = c.order_cost(1_00_000, "buy", 1e9)
    sell = c.order_cost(1_00_000, "sell", 1e9)
    assert buy["stt"] == 100 and sell["stt"] == 100
    assert abs(buy["stamp"] - 15) < 1e-9 and sell["stamp"] == 0
    assert buy["brokerage"] == 20  # capped
    assert buy["total"] > buy["stt"] + buy["stamp"]
    illiquid = c.order_cost(1_00_000, "buy", 2_00_000)
    assert illiquid["slippage"] > buy["slippage"]


def test_dataset_is_point_in_time_and_includes_delisted(provider):
    ds = build_dataset(provider, 21)
    assert "DELTX" in set(ds.sym) and "OLDFN" in set(ds.sym)
    assert "DELTX" not in ds.latest  # no prediction for delisted names
    assert np.isfinite(ds.X).all()


def test_walk_forward_purges_overlap(provider):
    ds = build_dataset(provider, 21)
    wf = walk_forward(ds, "logistic", 21)
    assert wf.folds
    dates = np.unique(ds.t)
    for f in wf.folds:
        assert f["train_end"] < f["test_start"]
        # at least horizon + embargo sessions between train end and test start
        from datetime import date

        te, ts = date.fromisoformat(f["train_end"]).toordinal(), date.fromisoformat(f["test_start"]).toordinal()
        gap = ((dates > te) & (dates < ts)).sum()
        assert gap >= 21 + 5 - 1


def test_report_and_prediction(container):
    r = container.predictions.report(21, "logistic")
    oos = r["out_of_sample"]
    assert oos["available"] and 0.3 < oos["auc"] < 0.7
    assert r["backtest"]["available"] and r["backtest"]["total_costs"] > 0
    p = container.predictions.predict("NIVEL", 21)
    assert 0 <= p["probability_up"] <= 1
    assert p["confidence"] == "low"  # synthetic data has no real signal
