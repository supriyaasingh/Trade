"""Runtime configuration, read from environment variables.

STOCKMIND_PROVIDER selects the market-data provider:
  * ``sample`` (default): deterministic synthetic data for fictional companies.
    Every value it returns is labelled ``sample`` and must never be read as market data.
  * ``csv``: your own licensed end-of-day / fundamentals files (see docs/DATA.md).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


# Vercel sets VERCEL=1. Its functions have a read-only filesystem except /tmp, and no long-lived process.
ON_VERCEL = bool(os.environ.get("VERCEL"))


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


settings = Settings()
