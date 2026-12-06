"""Directional model with purged walk-forward validation and a cost-aware backtest.

* Walk-forward: train on the past, test on the next block, roll forward. Training rows whose
  label window overlaps the test block are purged and an embargo gap is added (prevents leakage
  from overlapping forward returns).
* Out-of-sample metrics are reported next to the naive base rate, so a model that has no
  edge is shown as having no edge.
* The backtest trades only on out-of-sample predictions, includes delisted stocks, charges Indian
  delivery costs and slippage, enforces a liquidity cap, and estimates short-term capital gains tax.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.analytics.indicators import ewma_volatility, max_drawdown
from app.data.providers.base import MarketDataProvider
from app.prediction.costs import CostModel
from app.prediction.features import FEATURE_LABELS, FEATURES, Dataset, build_dataset

MODELS = {
    "logistic": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=500)),
    "gradient_boosting": lambda: HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05,
                                                                l2_regularization=1.0, random_state=7),
}
MODEL_LABELS = {
    "logistic": "Logistic regression (standardised features)",
    "gradient_boosting": "Gradient-boosted trees (histogram GBM, LightGBM-style)",
}


@dataclass
class WalkForwardResult:
    model: str
    horizon: int
    oos_prob: np.ndarray
    oos_index: np.ndarray
    folds: list[dict]


def walk_forward(ds: Dataset, model: str, horizon: int, test_days: int = 63, min_train_days: int = 252,
                 embargo_days: int = 5) -> WalkForwardResult:
    dates = np.unique(ds.t)
    start = min_train_days
    probs, idxs, folds = [], [], []
    while start < dates.size:
        test_dates = dates[start:start + test_days]
        t0, t1 = test_dates[0], test_dates[-1]
        # purge: training labels end at t + horizon (trading days); drop rows whose window reaches t0
        cutoff_pos = max(0, start - horizon - embargo_days)
        train_mask = ds.t < dates[cutoff_pos]
        test_mask = (ds.t >= t0) & (ds.t <= t1)
        if train_mask.sum() < 500 or test_mask.sum() == 0:
            start += test_days
            continue
        clf = MODELS[model]()
        clf.fit(ds.X[train_mask], ds.y[train_mask])
        p = clf.predict_proba(ds.X[test_mask])[:, 1]
        y = ds.y[test_mask]
        idx = np.where(test_mask)[0]
        probs.append(p)
        idxs.append(idx)
        folds.append({
            "train_end": _d(dates[cutoff_pos]), "test_start": _d(t0), "test_end": _d(t1),
            "n_train": int(train_mask.sum()), "n_test": int(test_mask.sum()),
            "accuracy": float(((p > 0.5) == y).mean()),
            "base_rate": float(y.mean()),
            "auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else None,
        })
        start += test_days
    return WalkForwardResult(model, horizon, np.concatenate(probs) if probs else np.array([]),
                             np.concatenate(idxs) if idxs else np.array([], dtype=int), folds)


def _d(ordinal: int) -> str:
    from datetime import date

    return date.fromordinal(int(ordinal)).isoformat()


def oos_metrics(ds: Dataset, wf: WalkForwardResult) -> dict:
    if wf.oos_index.size == 0:
        return {"available": False}
    y = ds.y[wf.oos_index]
    p = wf.oos_prob
    base = float(y.mean())
    acc = float(((p > 0.5) == y).mean())
    naive_acc = max(base, 1 - base)
    auc = float(roc_auc_score(y, p)) if 0 < base < 1 else None
    brier = float(brier_score_loss(y, p))
    brier_naive = float(brier_score_loss(y, np.full_like(p, base)))
    bins = np.linspace(0, 1, 11)
    calib = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum() >= 20:
            calib.append({"bin": f"{lo:.1f}-{hi:.1f}", "predicted": float(p[m].mean()), "observed": float(y[m].mean()), "n": int(m.sum())})
    edge = (auc or 0.5) - 0.5
    verdict = (
        "No reliable edge: out-of-sample AUC is close to 0.5 (a coin flip)." if edge < 0.03 else
        "Weak edge: slightly better than chance out of sample. Treat probabilities with great caution." if edge < 0.07 else
        "Modest edge out of sample. It can still fail in new market regimes."
    )
    return {
        "available": True, "n_predictions": int(y.size), "accuracy": acc, "naive_accuracy": naive_acc,
        "base_rate_up": base, "auc": auc, "brier": brier, "brier_naive": brier_naive,
        "calibration": calib, "verdict": verdict,
    }


def backtest(ds: Dataset, wf: WalkForwardResult, p: MarketDataProvider, horizon: int, top_k: int = 5,
             capital: float = 10_00_000.0, costs: CostModel | None = None, min_traded_value: float = 1e7) -> dict:
    costs = costs or CostModel()
    if wf.oos_index.size == 0:
        return {"available": False}
    idx = wf.oos_index
    prob = wf.oos_prob
    t = ds.t[idx]
    dates = np.unique(t)
    rebal = dates[::horizon]
    equity = capital
    curve = [{"date": _d(rebal[0]), "equity": equity, "benchmark": capital}]
    idx_c, _ = p.index_daily("NIFTY 50")
    idx_by = {c.t.date().toordinal(): c.c for c in idx_c}
    bench0 = idx_by.get(int(rebal[0]))
    total_cost = 0.0
    gross_gain = 0.0
    trades = wins = 0
    turnover = 0.0
    yearly_gain: dict[int, float] = {}
    tax_paid = 0.0
    from datetime import date

    for k, d in enumerate(rebal):
        # each period's result is recorded at the period END (next rebalance date), not its start
        end_d = rebal[k + 1] if k + 1 < len(rebal) else dates[-1]
        m = t == d
        if not m.any():
            continue
        cand = np.where(m)[0]
        cand = cand[(prob[cand] > 0.5) & (ds.traded_value[idx[cand]] >= min_traded_value)]
        picks = cand[np.argsort(-prob[cand])][:top_k]
        if end_d <= d:
            break
        if picks.size == 0:
            b = idx_by.get(int(end_d))
            curve.append({"date": _d(end_d), "equity": round(equity, 2), "benchmark": round(capital * b / bench0, 2) if b and bench0 else None})
            continue
        alloc = equity / top_k
        period_pnl = 0.0
        for j in picks:
            row = idx[j]
            adv = ds.traded_value[row]
            size = min(alloc, adv * costs.max_participation)  # liquidity constraint
            buy = costs.order_cost(size, "buy", adv)
            gross = size * ds.fwd[row]
            sell = costs.order_cost(size + gross, "sell", adv)
            cost = buy["total"] + sell["total"]
            pnl = gross - cost
            period_pnl += pnl
            total_cost += cost
            gross_gain += gross
            turnover += 2 * size
            trades += 1
            wins += pnl > 0
            yr = date.fromordinal(int(d)).year
            yearly_gain[yr] = yearly_gain.get(yr, 0.0) + pnl
        equity += period_pnl
        b = idx_by.get(int(end_d))
        curve.append({"date": _d(end_d), "equity": round(equity, 2), "benchmark": round(capital * b / bench0, 2) if b and bench0 else None})
    for yr, g in yearly_gain.items():
        if g > 0:
            tax_paid += g * costs.stcg_rate
    years = max((rebal[-1] - rebal[0]) / 365.25, 1e-9)
    eq = np.array([c["equity"] for c in curve])
    rets = np.diff(eq) / eq[:-1]
    per_year = 252 / horizon
    after_tax = equity - tax_paid
    bench_end = curve[-1]["benchmark"]
    return {
        "available": True,
        "strategy": f"Every {horizon} sessions, hold the top {top_k} out-of-sample predictions with P(up) > 0.5, equal weight.",
        "start": curve[0]["date"], "end": curve[-1]["date"], "years": round(years, 2),
        "capital": capital, "final_equity": round(equity, 2), "final_equity_after_tax": round(after_tax, 2),
        "cagr_pct": round(((equity / capital) ** (1 / years) - 1) * 100, 2) if equity > 0 else None,
        "cagr_after_tax_pct": round(((after_tax / capital) ** (1 / years) - 1) * 100, 2) if after_tax > 0 else None,
        "benchmark_cagr_pct": round(((bench_end / capital) ** (1 / years) - 1) * 100, 2) if bench_end else None,
        "volatility_pct": round(float(rets.std() * np.sqrt(per_year) * 100), 2) if rets.size > 1 else None,
        "sharpe": round(float((rets.mean() * per_year - 0.065) / (rets.std() * np.sqrt(per_year))), 2) if rets.size > 1 and rets.std() > 0 else None,
        "max_drawdown_pct": round(max_drawdown(eq) * 100, 2),
        "trades": trades, "hit_rate": round(wins / trades, 3) if trades else None,
        "total_costs": round(total_cost, 2), "cost_drag_pct_of_capital": round(total_cost / capital * 100, 2),
        "gross_pnl": round(gross_gain, 2), "estimated_tax": round(tax_paid, 2),
        "turnover_x": round(turnover / capital, 2),
        "curve": curve,
        "costs": costs.describe(),
        "survivorship": "Universe is point-in-time and includes companies that were later delisted.",
        "statistical_note": (
            f"Only {trades} trades over {years:.1f} years of out-of-sample data. A result this short is dominated by luck; "
            "do not read a high or low return as evidence of skill without a far longer test and a significant edge in the "
            "out-of-sample metrics above."
        ),
    }


class PredictionService:
    """Trains once per (horizon, model) and caches the results. Thread-safe."""

    def __init__(self, provider: MarketDataProvider):
        self.p = provider
        self._lock = threading.Lock()
        self._cache: dict = {}

    def _get(self, horizon: int, model: str):
        key = (horizon, model)
        with self._lock:
            if key not in self._cache:
                ds = build_dataset(self.p, horizon)
                wf = walk_forward(ds, model, horizon)
                metrics = oos_metrics(ds, wf)
                clf = MODELS[model]()
                train = ds.t < np.unique(ds.t)[-horizon - 5] if np.unique(ds.t).size > horizon + 5 else np.ones_like(ds.t, bool)
                clf.fit(ds.X[train], ds.y[train])
                self._cache[key] = (ds, wf, metrics, clf)
            return self._cache[key]

    def report(self, horizon: int = 21, model: str = "logistic") -> dict:
        ds, wf, metrics, clf = self._get(horizon, model)
        bt = backtest(ds, wf, self.p, horizon)
        importance = None
        if model == "logistic":
            coefs = clf[-1].coef_[0]
            importance = sorted(
                [{"feature": FEATURE_LABELS[f], "weight": round(float(c), 4)} for f, c in zip(FEATURES, coefs)],
                key=lambda x: -abs(x["weight"]),
            )
        return {
            "model": model, "model_label": MODEL_LABELS[model], "horizon_days": horizon,
            "label": f"Direction of the {horizon}-session forward return (up = 1)",
            "features": [FEATURE_LABELS[f] for f in FEATURES],
            "validation": {
                "method": "Expanding-window walk-forward, 63-session test blocks",
                "purge": f"Training rows whose {horizon}-session label window overlaps the test block are removed",
                "embargo_days": 5,
                "folds": wf.folds,
            },
            "out_of_sample": metrics,
            "backtest": bt,
            "feature_weights": importance,
            "data_status": self.p.describe().get("status", "unknown"),
            "limitations": [
                "Probabilities come from historical patterns and can fail when market regimes change.",
                "Features are price/volume based; point-in-time fundamentals need announcement-dated data.",
                "On synthetic sample data the model SHOULD show no edge: the sample prices contain no real signal.",
                "No model reliably predicts every market move.",
            ],
        }

    def predict(self, symbol: str, horizon: int = 21, model: str = "logistic") -> dict:
        ds, wf, metrics, clf = self._get(horizon, model)
        symbol = symbol.upper()
        if symbol not in ds.latest:
            return {"available": False, "reason": "Not enough history to build features for this symbol."}
        x, ordinal, price = ds.latest[symbol]
        prob = float(clf.predict_proba(x.reshape(1, -1))[0, 1])
        # empirical outcome distribution of OOS predictions in the same probability bucket
        oos_p = wf.oos_prob
        fwd = ds.fwd[wf.oos_index]
        if oos_p.size:
            qs = np.quantile(oos_p, [0, 0.2, 0.4, 0.6, 0.8, 1.0])
            b = int(np.clip(np.searchsorted(qs, prob, side="right") - 1, 0, 4))
            m = (oos_p >= qs[b]) & (oos_p <= qs[b + 1])
            bucket = fwd[m]
        else:
            bucket = np.array([])
        daily, _ = self.p.daily_candles(symbol)
        dvol = ewma_volatility([c.c for c in daily])
        hvol = dvol * np.sqrt(horizon) * 100 if dvol else None
        auc = metrics.get("auc") or 0.5
        n = int(bucket.size)
        conf = "low" if auc < 0.53 or n < 200 else "medium" if auc < 0.58 else "high"
        out = {
            "available": True, "symbol": symbol, "model": model, "horizon_days": horizon,
            "as_of": _d(ordinal), "price": price,
            "probability_up": round(prob, 3),
            "expected_return_range_pct": {
                "p10": round(float(np.quantile(bucket, 0.1)) * 100, 1) if n else None,
                "median": round(float(np.median(bucket)) * 100, 1) if n else None,
                "p90": round(float(np.quantile(bucket, 0.9)) * 100, 1) if n else None,
                "basis": f"Distribution of actual {horizon}-session returns for {n} out-of-sample predictions in the same probability quintile.",
            },
            "expected_volatility_pct": None if hvol is None else round(hvol, 1),
            "downside_var95_pct": round(float(np.quantile(bucket, 0.05)) * 100, 1) if n else None,
            "confidence": conf,
            "model_oos_auc": None if metrics.get("auc") is None else round(metrics["auc"], 3),
            "model_verdict": metrics.get("verdict"),
            "explanation": (
                f"The model estimates a {prob:.0%} chance that the price is higher in {horizon} sessions. "
                f"Out of sample, this model's AUC is {auc:.2f} (0.50 = coin flip), so confidence is {conf}. "
                "This is a statistical estimate, not a forecast you should rely on by itself."
            ),
        }
        return out


def expected_vol_note() -> str:
    return "Expected volatility uses a RiskMetrics EWMA (lambda 0.94) of daily log returns, scaled by sqrt(horizon)."
