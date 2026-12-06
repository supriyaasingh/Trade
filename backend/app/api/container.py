"""Application service container (one instance per process)."""

from __future__ import annotations

from datetime import date
from functools import cached_property

from app.alerts.service import AlertService
from app.analytics.snapshot import SnapshotService
from app.core.config import Settings, settings
from app.core.datastatus import DataStatus
from app.core.db import Database
from app.data.providers.base import MarketDataProvider
from app.data.service import MarketDataService
from app.data.store import TickStore
from app.engines.horizons import EngineContext
from app.portfolio.service import PortfolioService
from app.prediction.model import PredictionService


def make_provider(cfg: Settings, db: Database | None = None, ticks: TickStore | None = None) -> MarketDataProvider:
    if cfg.provider == "kite":
        from app.data.providers.csv_provider import CsvProvider
        from app.data.providers.kite.provider import KiteProvider

        ref = CsvProvider(cfg.csv_data_dir) if (cfg.csv_data_dir / "companies.csv").exists() else None
        return KiteProvider(cfg, db or Database(cfg.database_path), reference=ref, ticks=ticks)
    if cfg.provider == "csv":
        from app.data.providers.csv_provider import CsvProvider

        return CsvProvider(cfg.csv_data_dir)
    if cfg.provider == "sample":
        from app.data.providers.sample import SampleProvider

        return SampleProvider()
    raise ValueError(f"Unknown STOCKMIND_PROVIDER '{cfg.provider}'. Use 'sample', 'csv' or 'kite'.")


class Container:
    def __init__(self, cfg: Settings = settings, provider: MarketDataProvider | None = None, db: Database | None = None):
        self.cfg = cfg
        self.db = db or Database(cfg.database_path)
        self.ticks = TickStore()
        self.provider = provider or make_provider(cfg, self.db, self.ticks)
        self.ticks = getattr(self.provider, "ticks", self.ticks)
        self.snaps = SnapshotService(self.provider, ttl_s=cfg.snapshot_ttl_s)
        self.market = MarketDataService(cfg, self.provider, self.ticks)

    @property
    def kite(self):
        """The Kite provider when that is the active provider, else None."""
        from app.data.providers.kite.provider import KiteProvider

        return self.provider if isinstance(self.provider, KiteProvider) else None

    @cached_property
    def funds(self):
        from app.funds.service import FundService

        return FundService(self.cfg, self.provider, self.snaps)

    @cached_property
    def predictions(self) -> PredictionService:
        return PredictionService(self.provider)

    @cached_property
    def portfolio(self) -> PortfolioService:
        return PortfolioService(self.db, self.provider, self.snaps)

    @cached_property
    def alerts(self) -> AlertService:
        return AlertService(self.db, self.provider, self.snaps)

    def reference_date(self) -> date:
        """'Today' for calendars. For sample/EOD data this is the data's own session date, so that
        event windows line up with the data rather than the wall clock."""
        b, meta = self.provider.breadth()
        if meta.status in (DataStatus.SAMPLE, DataStatus.EOD) and meta.as_of:
            return meta.as_of.date()
        return date.today()

    def ctx(self) -> EngineContext:
        breadth, _ = self.provider.breadth()
        events, _ = self.provider.events()
        return EngineContext(breadth=breadth, events=events, today=self.reference_date())


_container: Container | None = None


def get_container() -> Container:
    global _container
    if _container is None:
        _container = Container()
    return _container


def set_container(c: Container) -> None:
    global _container
    _container = c
