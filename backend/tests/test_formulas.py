import math

import numpy as np
import pytest

from app.analytics import formulas as F
from app.analytics import indicators as ind


def test_obi_matches_spec_example():
    r = F.order_book_imbalance(100_000, 40_000)
    assert r.value == pytest.approx(0.4286, abs=1e-4)
    assert "1,00,000" in r.substituted and "42.86%" in r.substituted
    assert r.caveat  # never presented as proof of future gains


def test_inr_grouping():
    assert F.inr(100000) == "1,00,000"
    assert F.inr(12345678) == "1,23,45,678"
    assert F.inr(999) == "999"
    assert F.inr(-1500000) == "-15,00,000"


def test_cagr_roe_roce_de_fcf_pe_peg_rr():
    assert F.cagr(1000, 1610.51, 5).value == pytest.approx(10.0, abs=0.01)
    assert F.cagr(-5, 10, 3).value is None
    assert F.roe(150, 900, 1100).value == pytest.approx(15.0)
    assert F.roce(200, 1000, 1000).value == pytest.approx(20.0)
    assert F.debt_to_equity(500, 1000).value == pytest.approx(0.5)
    assert F.free_cash_flow(300, 120).value == pytest.approx(180)
    assert F.pe_ratio(500, 25).value == pytest.approx(20)
    assert F.pe_ratio(500, -2).value is None
    assert F.peg_ratio(20, 25).value == pytest.approx(0.8)
    rr = F.risk_reward(100, 95, 110)
    assert rr.value == pytest.approx(2.0)
    assert F.risk_reward(100, 101, 110).value is None


def test_indicators_basic():
    x = np.arange(1, 101, dtype=float)
    assert ind.sma(x, 10)[-1] == pytest.approx(95.5)
    e = ind.ema(x, 10)
    assert math.isnan(e[8]) and not math.isnan(e[9])
    r = ind.rsi(x, 14)
    assert r[-1] == pytest.approx(100.0)  # monotonic rise
    down = ind.rsi(x[::-1], 14)
    assert down[-1] == pytest.approx(0.0)
    v = ind.vwap([10, 11], [8, 9], [9, 10], [100, 300])
    assert v[-1] == pytest.approx((9 * 100 + 10 * 300) / 400)
    assert ind.max_drawdown([100, 120, 90, 130]) == pytest.approx(-0.25)
    sup, res = ind.support_resistance(np.r_[np.linspace(100, 110, 30), np.linspace(110, 100, 30), np.linspace(100, 105, 20)],
                                      np.r_[np.linspace(98, 108, 30), np.linspace(108, 98, 30), np.linspace(98, 103, 20)],
                                      np.r_[np.linspace(99, 109, 30), np.linspace(109, 99, 30), np.linspace(99, 104, 20)])
    assert any(r > 104 for r in res)


def test_relative_strength():
    s = np.linspace(100, 120, 70)
    i = np.linspace(100, 110, 70)
    assert ind.relative_strength(s, i, 63) > 0
