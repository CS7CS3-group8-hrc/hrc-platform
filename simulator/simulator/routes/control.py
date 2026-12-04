"""Simulator control (for the team and demos, not the platform). CLAUDE.md 5.4."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Response
from pydantic import ValidationError

from simulator.contracts import ControlAck, InjectRequest, SimState, SpeedRequest
from simulator.engine import Engine
from simulator.routes.deps import EngineDep
from simulator.scenario import load_scenario as load_scenario_file
from simulator.scenario import parse_scenario

router = APIRouter(prefix="/sim", tags=["Simulator control"])


@router.post("/scenario/load", response_model=ControlAck)
def load_scenario(engine: EngineDep, body: Annotated[dict[str, Any], Body()]) -> ControlAck:
    """Body is either {"name": "baseline"} or a full scenario document.

    Unknown scenario name → 404; invalid name or invalid document → 422.
    """
    try:
        if set(body) == {"name"}:
            scenario = load_scenario_file(str(body["name"]), engine.settings.scenario_dir)
        else:
            scenario = parse_scenario(body)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=422, detail=exc.errors(include_url=False, include_context=False)
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    engine.load_scenario(scenario)
    return _ack(engine)


@router.post("/start", response_model=ControlAck)
def start(engine: EngineDep) -> ControlAck:
    """STOPPED/PAUSED → RUNNING."""
    engine.start()
    return _ack(engine)


@router.post("/pause", response_model=ControlAck)
def pause(engine: EngineDep) -> ControlAck:
    """RUNNING → PAUSED."""
    engine.pause()
    return _ack(engine)


@router.post("/reset", response_model=ControlAck)
def reset(engine: EngineDep) -> ControlAck:
    """Rebuild the world from the loaded scenario (STOPPED at its startTime)."""
    engine.reset()
    return _ack(engine)


@router.post("/speed", response_model=ControlAck)
def set_speed(request: SpeedRequest, engine: EngineDep) -> ControlAck:
    """multiplier > 0 is checked by SpeedRequest (422 otherwise)."""
    engine.set_speed(request.multiplier)
    return _ack(engine)


@router.post("/inject", response_model=ControlAck)
def inject(request: InjectRequest, engine: EngineDep) -> ControlAck:
    """Apply an injection now. Bad params → 422 (unknown hospital/vehicle ids → 404 via
    UnknownEntity in app.py)."""
    try:
        engine.inject(request.type, request.params)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _ack(engine)


@router.get("/state", response_model=SimState)
def get_state(engine: EngineDep) -> SimState:
    """Clock, status, counters, hospitals (with patientRefs) and ambulances. Wall clock is fine
    here, in the route."""
    return engine.snapshot(datetime.now(UTC))


def _ack(engine: Engine) -> ControlAck:
    return ControlAck(status=engine.status, sim_time=engine._sim_time, speed=engine.speed)


metrics_router = APIRouter(tags=["Ops"])


@metrics_router.get("/metrics")
def metrics(engine: EngineDep) -> Response:
    """Prometheus text format (milestone 9).

    TODO: simplest approach that keeps state in the engine: build a fresh
    prometheus_client.CollectorRegistry per request, add a Counter/Gauge per entry in
    engine.counters (plus ticks, tick lag, sim status), and return
    Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST).
    """
    raise NotImplementedError
