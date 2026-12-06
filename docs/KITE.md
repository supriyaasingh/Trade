# Zerodha Kite Connect and Coin

With `STOCKMIND_PROVIDER=kite`, Zerodha Kite Connect is StockMind's primary market data source:

- live quotes and market depth over the Kite WebSocket;
- historical candles, OHLC snapshots and instrument tokens over REST;
- a read-only view of your holdings, positions, orders and Coin mutual fund holdings.

StockMind never places, modifies or cancels orders, and there is no sandbox. Paper trading is a
separate simulation that never touches Kite.

> **Licensing.** Market data from Kite Connect is licensed to the Kite account holder for personal use.
> In Kite mode every market-data endpoint needs that user's own signed-in session, and StockMind does
> not share or redistribute the data. Follow Zerodha's API terms and the applicable exchange and SEBI
> rules. Do not expose a Kite-backed StockMind to other people.

## 1. Create a Kite Connect app

1. Create an app at the Kite developer console. A paid Kite Connect subscription is needed for
   market data and historical candles.
2. Set the **redirect URL** to `https://<your-domain>/api/auth/kite/callback`. For local
   development use `http://localhost:3000/api/auth/kite/callback`; the Next dev server proxies
   `/api` to the backend.
3. Note the API key and API secret.

## 2. Configure the backend

Set these only on the server. Never put any of them in the frontend or in a `NEXT_PUBLIC_*` variable.

| Variable | Required | Meaning |
|---|---|---|
| `STOCKMIND_PROVIDER` | yes | `kite` |
| `STOCKMIND_KITE_API_KEY` | yes | From the Kite developer console |
| `STOCKMIND_KITE_API_SECRET` | yes | From the Kite developer console |
| `STOCKMIND_SECRET_KEY` | yes | 32+ random characters. Encrypts the stored access token and signs the session cookie. Changing it signs everyone out. |
| `STOCKMIND_APP_URL` | yes | Public URL of the UI, e.g. `https://stockmind.example.com`. After sign-in the browser is sent back to `/settings`. |
| `STOCKMIND_KITE_ALLOWED_USERS` | recommended | Comma-separated Zerodha user IDs allowed to sign in. Leave it empty and any Kite user who completes the login can use the server. |
| `STOCKMIND_KITE_SYMBOLS` | yes, unless reference files exist | Comma-separated NSE symbols that make up the research universe, e.g. `RELIANCE,TCS,HDFCBANK`. If a licensed `companies.csv` is present (below), its companies form the universe instead. |
| `STOCKMIND_KITE_TICKER` | optional | `true`/`false`. Starts the WebSocket. Defaults to on, except on Vercel. |
| `STOCKMIND_KITE_HISTORY_DAYS` | optional | Days of daily candles to keep (default 1100). |
| `STOCKMIND_COOKIE_SECURE` | optional | Marks the session cookie `Secure`. Defaults to `true` on Vercel; set it to `true` on any other https deployment. |

Kite does not provide fundamentals, shareholding or corporate events. To include them, keep a
licensed `companies.csv` (and the other files) in `STOCKMIND_CSV_DIR` ([layout](DATA.md)). The Kite
provider then uses those files as reference data and labels them `end_of_day`. Without them those
sections show as unavailable; nothing is estimated.

## 3. Sign in

Open **Settings → Connect Zerodha**. The flow:

1. `GET /api/auth/kite/login` sets a one-time `state` cookie and redirects to Zerodha.
2. Zerodha redirects to `/api/auth/kite/callback` with a `request_token`. The server checks
   `state`, exchanges the token using `sha256(api_key + request_token + api_secret)`, and checks the
   allowed-users list.
3. The access token is encrypted with Fernet and stored in SQLite. The browser receives only an
   HttpOnly, SameSite=Lax session cookie, signed with HMAC.
4. Kite tokens expire at 06:00 IST every day. After that, any request that returns a
   `TokenException` clears the stored session and the UI asks you to sign in again.

**Disconnect** (`POST /api/auth/kite/logout`) invalidates the token at Zerodha and deletes it locally.

## How data flows

```
Kite WebSocket ──ticks──► TickStore ──► SSE /api/stream ──► browser (falls back to polling /api/quotes)
        │                    └─► 5-minute bars, market depth snapshots
Kite REST ──quotes (batched 500, 1 req/s)──► snapshot cache (3 s TTL; 30 s while ticks arrive)
          ──historical (3 req/s)──► CandleStore (SQLite, fetched incrementally) ──► indicators, engines, AI scores
```

- **Rate limits:** quote 1/s, historical 3/s, everything else 10/s. Transient errors and HTTP 429
  are retried with exponential backoff. Token errors are never retried.
- **WebSocket:** full mode with depth, a 10-second silence watchdog, and exponential reconnect up to
  60 s. A 403 means the token expired: the ticker stops and the session is cleared.
- **Staleness:** every quote carries `as_of`. A quote older than its expected delay is flagged
  `stale`. Intraday entry zones are produced only from fresh quotes, so stale or sample data never
  produces actionable levels.
- **Symbols:** `normalise_symbol` maps names such as `NIFTY`, `BANKNIFTY` and `SENSEX` to Kite
  instrument keys, and the instrument master resolves tokens.

## Serverless (Vercel) limits

A Vercel function cannot hold a WebSocket open, so on Vercel the ticker is off and quotes come from
batched REST polling. They are still labelled with their real timestamps. SSE connections close
after about 25 s and reconnect. SQLite lives in `/tmp`, so the stored session and candle cache are
lost when an instance is recycled, and you may have to sign in again. For streaming, run the
backend on a long-lived server (a VM or container running `uvicorn`).

## Mutual funds (Coin)

Zerodha Coin has **no public live stock API**. StockMind therefore handles funds separately:

- **Your Coin holdings** come from Kite's read-only `/mf/holdings` endpoint and are shown under
  Portfolio → Coin mutual funds, matched to scheme data by ISIN, with a look-through of what you own.
- **Scheme research** (NAV history, returns, risk, allocation, overlap) uses `STOCKMIND_FUND_PROVIDER`:
  - `sample` (default) gives fictional schemes, labelled as sample.
  - `files` reads AMFI's daily `NAVAll.txt` plus your licensed files in `STOCKMIND_FUND_DIR` (default `data/funds`):

```
funds/
  NAVAll.txt              latest AMFI NAV file (or set STOCKMIND_AMFI_NAV_URL to fetch it)
  meta.csv                code,expense_ratio_pct,aum_cr,benchmark,inception
  nav/<code>.csv          date,nav
  portfolio/<code>.csv    name,isin,symbol,asset_class,sector,market_cap,rating,weight_pct
```

Returns below one year are absolute; from one year they are CAGR. Sharpe and Sortino use
`STOCKMIND_RISK_FREE_RATE_PCT` (default 6.5). Every figure on the fund page shows its formula.

## What has been tested

The Kite client, WebSocket packet parser, rate limiter, OAuth flow, token expiry, encryption at rest,
incremental history and access gating are covered by `backend/tests/test_kite.py` against a mocked
Kite API. No test runs against a real Kite account. Before relying on it, verify with your own
credentials.
