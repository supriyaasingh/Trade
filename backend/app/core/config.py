"""Runtime configuration, read from environment variables.

STOCKMIND_PROVIDER selects the market-data provider:
  * ``sample`` (default): deterministic synthetic data for fictional companies.
    Every value it returns is labelled ``sample`` and must never be read as market data.
  * ``csv``: your own licensed end-of-day / fundamentals files (see docs/DATA.md).
  * ``kite``: Zerodha Kite Connect (live quotes, depth, historical candles) for prices, with
    optional CSV reference files for company metadata and fundamentals (see docs/KITE.md).

Secrets (Kite API secret, encryption key) are read from the environment only and never sent to
the browser.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


# Vercel sets VERCEL=1. Its functions have a read-only filesystem except /tmp, and no long-lived process.
ON_VERCEL = bool(os.environ.get("VERCEL"))


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def _env_list(name: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in os.environ.get(name, "").split(",") if x.strip())


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    provider: str = field(default_factory=lambda: os.environ.get("STOCKMIND_PROVIDER", "sample"))
    csv_data_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("STOCKMIND_CSV_DIR", "data/csv"))
    )
    database_path: Path = field(
        default_factory=lambda: Path(os.environ.get(
                "STOCKMIND_DB_PATH", "/tmp/stockmind.sqlite3" if ON_VERCEL else "data/stockmind.sqlite3"
            ))
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.environ.get(
                "STOCKMIND_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
            ).split(",")
            if o.strip()
        )
    )
    # Intraday setups are only "actionable" when the quote is at most this many seconds old.
    intraday_max_staleness_s: float = field(
        default_factory=lambda: _env_float("STOCKMIND_INTRADAY_MAX_STALENESS_S", 60.0)
    )
    # How often the background alert evaluator runs (seconds). 0 disables it. Off by default on
    # Vercel, where there is no long-lived process: call POST /api/alerts/evaluate instead.
    alert_interval_s: float = field(
        default_factory=lambda: _env_float("STOCKMIND_ALERT_INTERVAL_S", 0.0 if ON_VERCEL else 300.0)
    )


    # Snapshot cache lifetime. Scores are recomputed at most this often; live prices stream separately.
    snapshot_ttl_s: float = field(default_factory=lambda: _env_float("STOCKMIND_SNAPSHOT_TTL_S", 60.0))

    # ---- security -------------------------------------------------------
    # Long random value used to encrypt stored broker credentials and sign session cookies.
    secret_key: str = field(default_factory=lambda: os.environ.get("STOCKMIND_SECRET_KEY", ""))
    # Where the browser is sent after Kite login (the frontend origin; empty = same origin).
    app_url: str = field(default_factory=lambda: os.environ.get("STOCKMIND_APP_URL", "").rstrip("/"))
    cookie_secure: bool = field(default_factory=lambda: _env_bool("STOCKMIND_COOKIE_SECURE", ON_VERCEL))

    # ---- Zerodha Kite Connect ------------------------------------------
    kite_api_key: str = field(default_factory=lambda: os.environ.get("STOCKMIND_KITE_API_KEY", ""))
    kite_api_secret: str = field(default_factory=lambda: os.environ.get("STOCKMIND_KITE_API_SECRET", ""))
    # Optional comma-separated Kite user IDs allowed to sign in. Empty = any user who completes Kite login.
    kite_allowed_users: tuple[str, ...] = field(default_factory=lambda: _env_list("STOCKMIND_KITE_ALLOWED_USERS"))
    # Symbols to track when no companies.csv reference file is supplied.
    kite_symbols: tuple[str, ...] = field(default_factory=lambda: _env_list("STOCKMIND_KITE_SYMBOLS"))
    # The WebSocket ticker needs a long-lived process; serverless platforms fall back to REST polling.
    kite_ticker: bool = field(default_factory=lambda: _env_bool("STOCKMIND_KITE_TICKER", not ON_VERCEL))
    kite_history_days: int = field(default_factory=lambda: int(_env_float("STOCKMIND_KITE_HISTORY_DAYS", 1100)))

    # ---- mutual funds ---------------------------------------------------
    # ``sample`` (fictional funds) or ``files`` (AMFI NAV file + your own NAV-history / portfolio CSVs).
    fund_provider: str = field(default_factory=lambda: os.environ.get("STOCKMIND_FUND_PROVIDER", "sample"))
    fund_data_dir: Path = field(default_factory=lambda: Path(os.environ.get("STOCKMIND_FUND_DIR", "data/funds")))
    amfi_nav_url: str = field(default_factory=lambda: os.environ.get(
        "STOCKMIND_AMFI_NAV_URL", "https://www.amfiindia.com/spages/NAVAll.txt"))
    risk_free_rate_pct: float = field(default_factory=lambda: _env_float("STOCKMIND_RISK_FREE_RATE_PCT", 6.5))

    @property
    def kite_configured(self) -> bool:
        return bool(self.kite_api_key and self.kite_api_secret)


settings = Settings()
