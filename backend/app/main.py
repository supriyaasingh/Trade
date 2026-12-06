"""StockMind AI API entry point.

Run locally:  uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.container import get_container
from app.api.fund_routes import router as fund_router
from app.api.live_routes import router as live_router
from app.api.live_routes import session_user
from app.api.routes import router
from app.core.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("stockmind")


async def _alert_loop(interval: float) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            c = get_container()
            fired = await asyncio.to_thread(c.alerts.evaluate, c.reference_date())
            new = [f for f in fired if f["new"]]
            if new:
                log.info("alerts: %d new trigger(s)", len(new))
        except Exception:  # keep the loop alive; log and continue
            log.exception("alert evaluation failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    c = get_container()
    log.info("provider: %s", c.provider.describe().get("name"))
    if c.kite is not None:
        c.kite.start_streaming()
    task = asyncio.create_task(_alert_loop(settings.alert_interval_s)) if settings.alert_interval_s > 0 else None
    yield
    if task:
        task.cancel()
    if c.kite is not None:
        c.kite.stop_streaming()


app = FastAPI(
    title="StockMind AI",
    description="Explainable Indian stock research and decision-support API. Not investment advice.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["*"], allow_headers=["*"],
                   allow_credentials=True)

# With a broker feed, market data is licensed to the signed-in account holder only, so every data
# route requires the Zerodha session. These paths stay open so the sign-in flow can work.
OPEN_PATHS = ("/api/health", "/api/meta", "/api/auth/", "/api/learn")


@app.middleware("http")
async def require_session_for_broker_data(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and request.method != "OPTIONS" and not path.startswith(OPEN_PATHS):
        c = get_container()
        if c.kite is not None and session_user(request, c) is None:
            return JSONResponse({"detail": "Sign in with Zerodha to view market data.", "code": "auth_required"}, status_code=401)
    return await call_next(request)


@app.middleware("http")
async def timing(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Response-Time-ms"] = f"{ms:.1f}"
    if ms > 1500:
        log.warning("slow request %s %s took %.0f ms", request.method, request.url.path, ms)
    return response


app.include_router(router)
app.include_router(live_router)
app.include_router(fund_router)
