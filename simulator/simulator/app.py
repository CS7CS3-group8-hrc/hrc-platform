"""FastAPI app. The lifespan builds the sinks and engine, loads the start-up scenario and runs
the simulation loop in the background (CLAUDE.md 7)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from simulator.config import Settings
from simulator.engine import Engine, EngineNotLoaded, HisUnavailable, UnknownEntity
from simulator.routes import control, his, tracking, travel
from simulator.scenario import load_scenario
from simulator.sinks import make_sinks
from simulator.world import InvalidTransition

log = logging.getLogger(__name__)

# Attributes every LogRecord has; anything else was passed via `extra=` and goes in the JSON.
_STANDARD_RECORD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    """One JSON object per line (Fluent Bit collects them). `extra=` fields are included."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD_RECORD_ATTRS:
                entry[key] = value
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # uvicorn installs its own plain-text handlers; route its logs through the JSON one too.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv = logging.getLogger(name)
        uv.handlers[:] = []
        uv.propagate = True


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Start-up and shutdown: sinks, engine, start-up scenario, and the real-time loop.

    Tests that need an engine can set app.state.engine themselves before making requests.
    """
    settings: Settings = app.state.settings
    configure_logging(settings.log_level)
    ambulance_sink, adt_sink = make_sinks(settings)
    await ambulance_sink.start()
    await adt_sink.start()

    engine = Engine(settings, ambulance_sink, adt_sink)
    app.state.engine = engine
    engine.load_scenario(load_scenario(settings.sim_scenario, settings.scenario_dir))
    if settings.sim_autostart:
        engine.start()
    log.info(
        "simulator started",
        extra={"scenario": settings.sim_scenario, "status": str(engine.status)},
    )

    task = asyncio.create_task(engine.run_forever())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        await ambulance_sink.stop()
        await adt_sink.stop()


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(
        title="HRC External Systems Simulator",
        version="0.1.0",
        description="Simulates HIS (EXT-01), Ambulance Tracking (EXT-02) and Travel-Time (EXT-04).",
        lifespan=lifespan,
    )
    app.state.settings = settings or Settings()

    app.include_router(his.router)
    app.include_router(tracking.router)
    app.include_router(travel.router)
    app.include_router(control.router)
    app.include_router(control.metrics_router)

    @app.get("/health", tags=["Ops"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    _register_error_handlers(app)
    return app


def _register_error_handlers(app: FastAPI) -> None:
    """Map engine exceptions to HTTP status codes in one place."""

    @app.exception_handler(UnknownEntity)
    async def _404(_: Request, exc: UnknownEntity) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(HisUnavailable)
    async def _503(_: Request, exc: HisUnavailable) -> JSONResponse:
        return JSONResponse(
            status_code=503, content={"detail": str(exc)}, headers={"Retry-After": "30"}
        )

    @app.exception_handler(EngineNotLoaded)
    async def _409_not_loaded(_: Request, exc: EngineNotLoaded) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(InvalidTransition)
    async def _409_transition(_: Request, exc: InvalidTransition) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})


app = create_app()
