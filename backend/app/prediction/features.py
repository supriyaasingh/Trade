"""Point-in-time feature engineering.

Every feature at date t uses only data available at the close of t. The label is the forward
return from t to t+H, so it is never available at t. Delisted companies are included for the
dates they traded (no survivorship bias).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.analytics import indicators as ind
from app.data.providers.base import MarketDataProvider

FEATURES = [
    "ret_5", "ret_20", "ret_60", "rsi_14", "macd_hist_norm", "dist_ema20", "dist_ema100",
    "rvol_20", "vol_20", "delivery_pct", "delivery_chg", "rs_63", "dist_high_126",
]
FEATURE_LABELS = {
    "ret_5": "5-day return", "ret_20": "20-day return", "ret_60": "60-day return", "rsi_14": "RSI (14)",
    "macd_hist_norm": "MACD histogram / price", "dist_ema20": "Distance from EMA 20",
    "dist_ema100": "Distance from EMA 100", "rvol_20": "Relative volume (20d)", "vol_20": "20-day volatility",
    "delivery_pct": "Delivery %", "delivery_chg": "Delivery % change (5d vs 20d)", "rs_63": "Relative strength vs NIFTY (63d)",
    "dist_high_126": "Distance from 126-day high",
}
WARMUP = 126


@dataclass
class Dataset:
    X: np.ndarray
    y: np.ndarray
    fwd: np.ndarray  # forward return (fraction)
    t: np.ndarray  # date ordinal of the feature row
    sym: np.ndarray
    price: np.ndarray
    traded_value: np.ndarray  # median 20d traded value (Rs) for liquidity constraints
    latest: dict  # symbol -> (feature vector, date ordinal, price) for today's prediction


def _rolling_mean(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(a.size, np.nan)
    c = np.cumsum(np.insert(a, 0, 0.0))
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def _rolling_std(a: np.ndarray, n: int) -> np.ndarray:
    m = _rolling_mean(a, n)
    m2 = _rolling_mean(a * a, n)
    return np.sqrt(np.maximum(m2 - m * m, 0))


def _rolling_max(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(a.size, np.nan)
    for i in range(n - 1, a.size):
        out[i] = a[i - n + 1:i + 1].max()
    return out


def stock_features(closes, highs, lows, vols, deliv, index_by_ord: dict, ords: np.ndarray) -> np.ndarray:
    c = np.asarray(closes, float)
    v = np.asarray(vols, float)
    lr = np.diff(np.log(c), prepend=np.log(c[0]))
    f = {}
    f["ret_5"] = np.concatenate([np.full(5, np.nan), c[5:] / c[:-5] - 1])
    f["ret_20"] = np.concatenate([np.full(20, np.nan), c[20:] / c[:-20] - 1])
    f["ret_60"] = np.concatenate([np.full(60, np.nan), c[60:] / c[:-60] - 1])
    f["rsi_14"] = ind.rsi(c, 14) / 100
    _, _, h = ind.macd(c)
    f["macd_hist_norm"] = h / c
    f["dist_ema20"] = c / ind.ema(c, 20) - 1
    f["dist_ema100"] = c / ind.ema(c, 100) - 1
    prev_avg = np.concatenate([[np.nan], _rolling_mean(v, 20)[:-1]])
    f["rvol_20"] = np.log(np.divide(v, prev_avg, out=np.full(v.size, np.nan), where=prev_avg > 0))
    f["vol_20"] = _rolling_std(lr, 20) * np.sqrt(252)
    d = np.asarray([x if x is not None else np.nan for x in deliv], float)
    dp = np.divide(d, v, out=np.full(v.size, np.nan), where=v > 0)
    f["delivery_pct"] = dp
    f["delivery_chg"] = _rolling_mean(np.nan_to_num(dp, nan=np.nanmean(dp) if np.isfinite(dp).any() else 0), 5) - \
        _rolling_mean(np.nan_to_num(dp, nan=np.nanmean(dp) if np.isfinite(dp).any() else 0), 20)
    idx = np.array([index_by_ord.get(o, np.nan) for o in ords])
    rs = np.full(c.size, np.nan)
    rs[63:] = (c[63:] / c[:-63]) - (idx[63:] / idx[:-63])
    f["rs_63"] = rs
    f["dist_high_126"] = c / _rolling_max(np.asarray(highs, float), 126) - 1
    return np.column_stack([f[k] for k in FEATURES])


def build_dataset(p: MarketDataProvider, horizon: int = 21) -> Dataset:
    idx_c, _ = p.index_daily("NIFTY 50")
    index_by_ord = {c.t.date().toordinal(): c.c for c in idx_c}
    Xs, ys, fw, ts, ss, px, tv = [], [], [], [], [], [], []
    latest = {}
    for comp in p.all_companies():  # includes delisted companies
        daily, _ = p.daily_candles(comp.symbol)
        if len(daily) < WARMUP + horizon + 10:
            continue
        c = np.array([x.c for x in daily])
        ords = np.array([x.t.date().toordinal() for x in daily])
        X = stock_features(c, [x.h for x in daily], [x.l for x in daily], [x.v for x in daily],
                           [x.delivery_qty for x in daily], index_by_ord, ords)
        value = _rolling_mean(np.array([x.c * x.v for x in daily]), 20)
        n = c.size
        fwd = np.full(n, np.nan)
        fwd[: n - horizon] = c[horizon:] / c[: n - horizon] - 1
        ok = np.isfinite(X).all(axis=1) & np.isfinite(fwd)
        ok[:WARMUP] = False
        Xs.append(X[ok]); fw.append(fwd[ok]); ts.append(ords[ok]); ss.append(np.full(ok.sum(), comp.symbol))
        px.append(c[ok]); tv.append(value[ok])
        if comp.delisted_on is None and np.isfinite(X[-1]).all():
            latest[comp.symbol] = (X[-1], int(ords[-1]), float(c[-1]))
    X = np.vstack(Xs)
    fwd = np.concatenate(fw)
    return Dataset(X=X, y=(fwd > 0).astype(int), fwd=fwd, t=np.concatenate(ts), sym=np.concatenate(ss),
                   price=np.concatenate(px), traded_value=np.concatenate(tv), latest=latest)
