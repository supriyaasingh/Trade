# Data sources and the CSV layout

StockMind AI never presents simulated numbers as market data. Every value the API returns carries a
`DataMeta` with `source`, `status` (`live`, `delayed`, `end_of_day`, `sample` or `unavailable`),
`as_of`, `delay_seconds` and a list of `missing` fields. The UI shows this as a badge next to the value.

## Providers

| `STOCKMIND_PROVIDER` | What it is | Status label |
|---|---|---|
| `sample` (default) | Deterministic synthetic data for 38 **fictional** companies (two delisted, so backtests are not survivorship-biased). Indices are based at 1,000 so they cannot be mistaken for real levels. | `sample` |
| `csv` | Your own licensed end-of-day and fundamentals files, laid out as below. | `end_of_day` |
| `kite` | Zerodha Kite Connect: live ticks, depth, quotes and historical candles for the signed-in user ([setup](KITE.md)). Uses the CSV files below as reference data for fundamentals when present. | `live`, or `unavailable` when signed out |

The CSV provider reports live quotes, intraday candles and order books as **unavailable**. The
intraday engine therefore produces no entries on CSV data. That is deliberate: entries are never made
from stale data. To get live or delayed data, implement `MarketDataProvider`
(`backend/app/data/providers/base.py`) against a feed you are licensed for (an exchange data vendor
or your broker's market-data API) and label it `live` or `delayed` with the correct delay.

Do not scrape exchange websites. Their terms of use generally forbid it.

## CSV layout (`STOCKMIND_CSV_DIR`, default `backend/data/csv`)

```
companies.csv
daily/<SYMBOL>.csv
annual/<SYMBOL>.csv
quarterly/<SYMBOL>.csv          (optional)
shareholding/<SYMBOL>.csv       (optional)
indices/<INDEX NAME>.csv        e.g. "indices/NIFTY 50.csv"
events.csv                      (optional)
announcements.csv               (optional)
qualitative.csv                 (optional)
```

Dates use ISO format (`2026-12-04`). Amounts are in ₹ crore, except per-share values (EPS, DPS) which
are in ₹. Commas inside numbers are tolerated. Missing files lead to `unavailable` or missing metrics.
They are never filled with guesses.

### companies.csv
`symbol, name, exchange, sector, industry, cap_tier, indices, shares_outstanding, free_float_pct, listing_date, delisted_on`

- `cap_tier` is one of `large`, `mid`, `small` or `micro`.
- `indices` is a list separated by `;`, for example `NIFTY 50;NIFTY 100`.
- `shares_outstanding` is an absolute count.
- Keep delisted companies and set `delisted_on`. Removing them biases backtests.

### daily/SYMBOL.csv
`date, open, high, low, close, volume, delivery_qty`. `delivery_qty` is optional and powers the
delivery-percentage signals. Use prices adjusted for splits and bonuses.

### annual/SYMBOL.csv
`fiscal_year, revenue, ebit, net_profit, equity, total_debt, cash, capital_employed, operating_cash_flow, capex, eps, dividend_per_share`

`fiscal_year` 2026 means FY26 (April 2025 to March 2026). Six or more years enable the 5-year CAGRs.

### quarterly/SYMBOL.csv
`quarter, period_end, revenue, ebit, net_profit, eps`. `quarter` looks like `Q2FY27`.

### shareholding/SYMBOL.csv
`quarter, promoter_pct, promoter_pledged_pct, fii_pct, dii_pct, public_pct`

### indices/NAME.csv
`date, close`. The dashboard looks for `NIFTY 50`, `BANK NIFTY`, `SENSEX` and `NIFTY NEXT 50`.

### events.csv
`date, symbol, kind, title`. `symbol` may be blank for market-wide events.

### announcements.csv
`timestamp, symbol, category, title, detail`

### qualitative.csv
`symbol, moat_rating, industry_outlook, management_rating, governance_flags, guidance_note, earnings_revision_pct, source`

Ratings run from 0 to 100. `governance_flags` is a list separated by `;`. These inputs come from your
own research or analysts. The long-term engine uses them only when they are supplied. Otherwise the
moat and management components are marked missing and confidence drops.
