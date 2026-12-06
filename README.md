# StockMind AI

A research and decision-support platform for Indian equities (NSE/BSE). It ranks stocks across
four investment horizons, explains every score, and is honest about what it does not know.

> **It ships with synthetic sample data for fictional companies.** Nothing it shows out of the box is
> market data, and the UI labels every value as `Sample data`. Connect a licensed data source before
> relying on any output: Zerodha Kite Connect ([docs/KITE.md](docs/KITE.md)) or licensed files
> ([docs/DATA.md](docs/DATA.md)). This is research tooling, not investment advice. It never places trades.

## What it does

- **Zerodha Kite Connect as the primary live source** ([docs/KITE.md](docs/KITE.md)):
  - OAuth sign-in; the access token is encrypted at rest and never reaches the browser.
  - WebSocket ticks with market depth, streamed to the UI over SSE, with a polling fallback.
  - Batched REST quotes, incrementally stored historical candles and instrument-token normalisation,
    within Kite's rate limits.
  - Stale-data warnings and a read-only view of holdings, positions and orders.
  - A provider interface (`MarketDataProvider`) for adding more sources.
- **Mutual funds:**
  - Coin holdings via Kite's read-only MF API.
  - Scheme research from AMFI NAVs: returns with formulas, volatility, drawdown, Sharpe and Sortino,
    rolling and calendar returns, allocation, overlap and look-through.
- **Institutional dark UI:**
  - Collapsible sidebar, ⌘K search, and mobile drawer plus bottom navigation.
  - Every page shows data status and timestamps, with loading, empty, error and stale states.

- **Dashboard.** Indices, a sentiment composite, breadth, sector performance, unusual buying,
  breakouts, potentially undervalued names, events and announcements. Each value has a data-status
  badge.
- **Discovery scanners:**
  - Unusual buying uses the order-book imbalance (OBI). It keeps order count, order quantity,
    traded quantity and traded value separate, and flags spoofing.
  - Low price, high potential shows market cap, EV and shares outstanding, so a low share price is
    never treated as cheapness.
  - Future NIFTY candidates are potential candidates, not predicted inclusions.
  - Emerging growth carries small-cap risk flags.
- **Four horizon engines with separate weights.** Intraday (entry zone, stop, T1/T2, R/R and
  invalidation, produced only from fresh live data), swing, medium term (bull, base and bear
  scenarios) and long term (20/20/15/15/15/10/5 weights).
- **Scores from 0 to 100.** Each score shows its underlying metrics, the weights, the missing data,
  a confidence level and an uncertainty band. Missing metrics are excluded rather than scored as
  zero. A ranking score is not a probability.
- **Research card.** Answers 11 plain-English questions per stock and gives one of three statuses:
  *Strong research candidate*, *Watchlist* or *Avoid*. These are never turned into buy or sell
  instructions.
- **Formulas** (CAGR, ROE, ROCE, D/E, FCF, P/E, PEG, R/R) with worked numerical examples, and a
  **Learn more** drawer for every metric.
- **Backtesting:**
  - Point-in-time features and purged, embargoed walk-forward validation.
  - Logistic regression compared with gradient boosting.
  - Out-of-sample AUC, Brier score and calibration.
  - Backtest with Indian costs (STT, stamp duty, exchange and SEBI fees, GST, brokerage), slippage,
    a liquidity cap, short-term capital gains tax, and delisted names included.
  - On the sample data the models correctly report **no edge** (AUC ≈ 0.53).
- **Compare** up to five stocks, keep a **paper portfolio** (no live trading) and set **alerts**
  (checked by a background loop).

## Stack

- **Backend:** FastAPI, Python 3.11+, pandas, NumPy, scikit-learn, and SQLite for portfolios and
  alerts.
- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind CSS 4, and TradingView Lightweight Charts.

PostgreSQL and Redis are the intended production stores. The current build uses SQLite and in-process
TTL caches so it runs with no infrastructure. The storage layer is isolated in `backend/app/core/db.py`
and `backend/app/analytics/snapshot.py`.

## Run it

```bash
# API on :8000
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000          # docs at http://localhost:8000/docs
python -m pytest -q                        # 48 tests

# UI on :3000 (in another terminal)
cd frontend
npm install                                # /api is proxied to :8000 (STOCKMIND_API_ORIGIN to change)
npm run dev                                # or: npm run build && npm start
```

### Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `STOCKMIND_PROVIDER` | `sample` | `sample`, `csv` or `kite` ([Kite setup](docs/KITE.md)) |
| `STOCKMIND_SECRET_KEY` | none | Required for Kite: encrypts tokens and signs session cookies |
| `STOCKMIND_FUND_PROVIDER` | `sample` | `sample` or `files` (AMFI NAVs plus your files) |
| `STOCKMIND_CSV_DIR` | `data/csv` | Root of your licensed CSV files ([layout](docs/DATA.md)) |
| `STOCKMIND_DB_PATH` | `data/stockmind.sqlite3` | Paper portfolios and alerts |
| `STOCKMIND_CORS_ORIGINS` | `http://localhost:3000,...` | Allowed UI origins |

## Deploy on Vercel

`vercel.json` deploys both apps as one Vercel project with two services:

- **`frontend`** is Next.js and serves every path except `/api/*`.
- **`backend`** is FastAPI (`backend/app/main.py`) and serves `/api/*`. Its routes are already
  prefixed with `/api`.

The browser calls the API on the same origin, so leave `NEXT_PUBLIC_API_URL` unset on Vercel. Run
`vercel dev` from the repo root to start both services together locally.

Limits of running serverless:
- **Paper portfolios and alerts are not kept.** SQLite lives in `/tmp` and is lost whenever a
  function instance is recycled. Point the storage at a hosted Postgres before relying on them.
- **Alerts are not checked automatically.** The background checker is off (there is no long-lived
  process). Call `POST /api/alerts/evaluate` on a schedule instead.

## Layout

```
backend/app/
  core/          settings, DataMeta/DataStatus provenance, domain models, SQLite
  data/providers sample (synthetic) and csv (licensed EOD) providers behind one interface
  analytics/     indicators, formulas with worked examples, per-stock snapshot, glossary
  engines/       scoring framework, four horizon engines, research card, market overview
  scanners/      the four discovery scanners, breakouts, order-book anomaly detection
  prediction/    features, Indian cost model, walk-forward models, backtest
  portfolio/ alerts/ api/
  data/providers/kite/  Kite Connect client, WebSocket ticker, OAuth sessions, instruments
  data/service.py unified market data service (normalisation, live quotes, staleness)
  funds/         mutual fund providers (sample, AMFI files) and analytics
frontend/app/    overview, market-watch, discover, intraday, swing, undervalued, future-leaders,
                 research, stock/[symbol], funds, portfolio, backtesting, alerts, settings, compare, learn
```

## Design principles

1. Never invent data. Unavailable means unavailable, and missing inputs lower confidence.
2. Label every value with its source, timestamp and delay.
3. Make no entries from stale data, promise no prices, and place no trades.
4. Explain every score: metrics, weights, missing data and confidence.
5. Judge models out of sample, after costs, without leakage or survivorship bias.
