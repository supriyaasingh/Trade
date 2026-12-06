"""The CSV provider reads user-licensed EOD files and never fabricates live/intraday data."""
import csv
from datetime import date, timedelta

import pytest

from app.analytics.snapshot import SnapshotService
from app.core.datastatus import DataStatus
from app.data.providers.csv_provider import CsvProvider


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture()
def root(tmp_path):
    _write(tmp_path / "companies.csv", [
        {"symbol": "TESTA", "name": "Test A Ltd", "exchange": "NSE", "sector": "Capital Goods", "industry": "Machinery",
         "cap_tier": "mid", "indices": "NIFTY 500", "shares_outstanding": "100000000", "free_float_pct": "45",
         "listing_date": "", "delisted_on": ""},
    ])
    d0 = date(2025, 1, 1)
    rows, px, i, n = [], 100.0, 0, 0
    while n < 300:
        d = d0 + timedelta(days=i)
        i += 1
        if d.weekday() >= 5:
            continue
        px *= 1.001
        rows.append({"date": d.isoformat(), "open": px, "high": px * 1.01, "low": px * 0.99, "close": px, "volume": 100000, "delivery_qty": 45000})
        n += 1
    _write(tmp_path / "daily" / "TESTA.csv", rows)
    _write(tmp_path / "indices" / "NIFTY 50.csv", [{"date": r["date"], "close": 1000 + k} for k, r in enumerate(rows)])
    _write(tmp_path / "annual" / "TESTA.csv", [
        {"fiscal_year": 2020 + k, "revenue": 1000 * 1.15 ** k, "ebit": 150 * 1.15 ** k, "net_profit": 100 * 1.15 ** k,
         "equity": 800 + 80 * k, "total_debt": 100, "cash": 50, "capital_employed": 900 + 80 * k,
         "operating_cash_flow": 110 * 1.15 ** k, "capex": 40, "eps": 10 * 1.15 ** k, "dividend_per_share": 2} for k in range(6)
    ])
    return tmp_path


def test_csv_provider_labels_eod_and_no_fake_intraday(root):
    p = CsvProvider(root)
    q, meta = p.quote("TESTA")
    assert meta.status == DataStatus.EOD and q.ltp > 0
    assert p.intraday_candles("TESTA")[1].status == DataStatus.UNAVAILABLE
    assert p.order_book_history("TESTA")[1].status == DataStatus.UNAVAILABLE
    s = SnapshotService(p).get("TESTA")
    assert s.get("obi") is None  # no order book in EOD data
    assert s.get("revenue_cagr_5y") == pytest.approx(15.0, abs=0.01)
    assert s.qual.source is None  # qualitative never invented


def test_missing_root_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        CsvProvider(tmp_path / "nope")
