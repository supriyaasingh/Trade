"""Technical indicators implemented with NumPy (no TA-Lib binary dependency).

Conventions: inputs are sequences ordered oldest to newest; outputs are NumPy arrays of the
same length, with NaN where there is not yet enough history.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def _arr(x: Sequence[float]) -> np.ndarray:
    return np.asarray(x, dtype=float)


def sma(x: Sequence[float], n: int) -> np.ndarray:
    a = _arr(x)
    out = np.full(a.size, np.nan)
    if a.size >= n:
        c = np.cumsum(np.insert(a, 0, 0.0))
        out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def ema(x: Sequence[float], n: int) -> np.ndarray:
    """Exponential moving average, seeded with the SMA of the first n values."""
    a = _arr(x)
    out = np.full(a.size, np.nan)
    if a.size < n:
        if a.size:
            out[-1] = a.mean()  # best effort with short history
        return out
    k = 2.0 / (n + 1)
    out[n - 1] = a[:n].mean()
    for i in range(n, a.size):
        out[i] = a[i] * k + out[i - 1] * (1 - k)
    return out


def rsi(x: Sequence[float], n: int = 14) -> np.ndarray:
    """Wilder's RSI."""
    a = _arr(x)
    out = np.full(a.size, np.nan)
    if a.size <= n:
        return out
    d = np.diff(a)
    gain = np.where(d > 0, d, 0.0)
    loss = np.where(d < 0, -d, 0.0)
    ag, al = gain[:n].mean(), loss[:n].mean()
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, a.size):
        ag = (ag * (n - 1) + gain[i - 1]) / n
        al = (al * (n - 1) + loss[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def macd(x: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    line = ema(x, fast) - ema(x, slow)
    valid = ~np.isnan(line)
    sig = np.full(line.size, np.nan)
    if valid.sum() >= signal:
        sig[valid] = ema(line[valid], signal)
    return line, sig, line - sig


def true_range(h: Sequence[float], l: Sequence[float], c: Sequence[float]) -> np.ndarray:  # noqa: E741
    h, l, c = _arr(h), _arr(l), _arr(c)  # noqa: E741
    prev = np.concatenate([[c[0]], c[:-1]])
    return np.maximum(h - l, np.maximum(abs(h - prev), abs(l - prev)))


def atr(h, l, c, n: int = 14) -> np.ndarray:  # noqa: E741
    tr = true_range(h, l, c)
    out = np.full(tr.size, np.nan)
    if tr.size < n:
        return out
    out[n - 1] = tr[:n].mean()
    for i in range(n, tr.size):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def vwap(h, l, c, v) -> np.ndarray:  # noqa: E741
    """Cumulative session VWAP using the typical price (H+L+C)/3."""
    tp = (_arr(h) + _arr(l) + _arr(c)) / 3
    vv = _arr(v)
    cv = np.cumsum(vv)
    return np.divide(np.cumsum(tp * vv), cv, out=np.full(tp.size, np.nan), where=cv > 0)


def relative_volume(today_volume: float, avg_volume: float | None) -> float | None:
    if not avg_volume:
        return None
    return today_volume / avg_volume


def bollinger_width(x: Sequence[float], n: int = 20) -> np.ndarray:
    a = _arr(x)
    m = sma(a, n)
    sd = np.full(a.size, np.nan)
    for i in range(n - 1, a.size):
        sd[i] = a[i - n + 1:i + 1].std()
    return np.divide(4 * sd, m, out=np.full(a.size, np.nan), where=m > 0)


def obv(c, v) -> np.ndarray:
    c, v = _arr(c), _arr(v)
    sign = np.sign(np.diff(c, prepend=c[0]))
    return np.cumsum(sign * v)


def accumulation_distribution(h, l, c, v) -> np.ndarray:  # noqa: E741
    h, l, c, v = _arr(h), _arr(l), _arr(c), _arr(v)  # noqa: E741
    rng = h - l
    mfm = np.divide((c - l) - (h - c), rng, out=np.zeros_like(c), where=rng > 0)
    return np.cumsum(mfm * v)


def slope(x: Sequence[float], n: int) -> float | None:
    """Least-squares slope of the last n points, normalised by their mean (fraction per bar)."""
    a = _arr(x)[-n:]
    a = a[~np.isnan(a)]
    if a.size < 3:
        return None
    t = np.arange(a.size)
    b = np.polyfit(t, a, 1)[0]
    denom = np.mean(np.abs(a))
    return float(b / denom) if denom else None


def relative_strength(stock_closes: Sequence[float], index_closes: Sequence[float], n: int) -> float | None:
    """Stock return minus index return over n bars (percentage points)."""
    s, i = _arr(stock_closes), _arr(index_closes)
    if s.size <= n or i.size <= n:
        return None
    return float((s[-1] / s[-1 - n] - 1) * 100 - (i[-1] / i[-1 - n] - 1) * 100)


def support_resistance(h, l, c, lookback: int = 120, window: int = 5, tolerance: float = 0.015) -> tuple[list[float], list[float]]:  # noqa: E741
    """Swing-pivot levels clustered within ``tolerance``. Returns (supports, resistances)
    relative to the latest close, nearest first."""
    h, l, c = _arr(h)[-lookback:], _arr(l)[-lookback:], _arr(c)[-lookback:]  # noqa: E741
    if c.size < 2 * window + 1:
        return [], []
    pivots: list[float] = []
    for i in range(window, c.size - window):
        if h[i] == h[i - window:i + window + 1].max():
            pivots.append(float(h[i]))
        if l[i] == l[i - window:i + window + 1].min():
            pivots.append(float(l[i]))
    pivots.sort()
    clusters: list[list[float]] = []
    for p in pivots:
        if clusters and abs(p / np.mean(clusters[-1]) - 1) <= tolerance:
            clusters[-1].append(p)
        else:
            clusters.append([p])
    levels = [float(np.mean(cl)) for cl in clusters]
    last = float(c[-1])
    sup = sorted([x for x in levels if x < last], reverse=True)
    res = sorted([x for x in levels if x > last])
    return sup, res


def opening_range(intraday_h, intraday_l, bars: int = 3) -> tuple[float, float] | None:
    """High/low of the first ``bars`` bars (3 x 5-minute = 15-minute opening range)."""
    h, l = _arr(intraday_h), _arr(intraday_l)  # noqa: E741
    if h.size < bars:
        return None
    return float(h[:bars].max()), float(l[:bars].min())


def ewma_volatility(closes: Sequence[float], lam: float = 0.94) -> float | None:
    """RiskMetrics EWMA daily volatility of log returns."""
    c = _arr(closes)
    if c.size < 30:
        return None
    r = np.diff(np.log(c))
    var = r[:20].var()
    for x in r[20:]:
        var = lam * var + (1 - lam) * x * x
    return float(np.sqrt(var))


def max_drawdown(values: Sequence[float]) -> float:
    v = _arr(values)
    if v.size == 0:
        return 0.0
    peak = np.maximum.accumulate(v)
    return float(((v - peak) / peak).min())


def last(x: np.ndarray) -> float | None:
    if x.size == 0 or np.isnan(x[-1]):
        return None
    return float(x[-1])
