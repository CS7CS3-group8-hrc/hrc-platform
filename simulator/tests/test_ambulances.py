"""Milestone 4: movement, statuses, emergency_call, PositionUpdate (CLAUDE.md 4.5, 5.2)."""

from datetime import timedelta

from fastapi.testclient import TestClient

from simulator.contracts import AmbulanceStatus, PositionUpdate, VehicleStatus
from simulator.engine import Engine
from simulator.processes import SCENE_MAX_SECONDS
from simulator.sinks import InMemorySink

from .helpers import call_near_a3, run_until_status


def test_emergency_call_dispatches_nearest_available(engine: Engine) -> None:
    """Inject a call next to A3's base: A3 goes EN_ROUTE_TO_SCENE, others stay AVAILABLE."""
    a3 = call_near_a3(engine)
    assert a3.status is AmbulanceStatus.EN_ROUTE_TO_SCENE
    assert a3.patient_category == "TRAUMA"
    others = [a for v, a in engine.require_world().ambulances.items() if v != "A3"]
    assert all(a.status is AmbulanceStatus.AVAILABLE for a in others)


def test_ambulance_reaches_scene_then_awaits_destination(engine: Engine) -> None:
    """run_until AT_SCENE, then within 15 sim minutes AWAITING_DESTINATION with a patient_ref."""
    a3 = call_near_a3(engine)
    run_until_status(engine, a3, AmbulanceStatus.AT_SCENE, max_seconds=600)
    assert (a3.lat, a3.lon) == (53.3205, -6.2505)  # snapped to the scene
    assert a3.current_speed_kmh == 0
    run_until_status(engine, a3, AmbulanceStatus.AWAITING_DESTINATION, SCENE_MAX_SECONDS + 1)
    assert a3.patient_ref is not None and a3.patient_ref.startswith("SIM-PT-")
    # It waits there: nothing moves it on without a destination.
    engine.run_for(3600)
    assert a3.status is AmbulanceStatus.AWAITING_DESTINATION


def test_position_update_every_tick(engine: Engine, ambulance_sink: InMemorySink) -> None:
    """step(5) -> 5 x 4 PositionUpdates, timestamps equal to sim time, key = vehicleId."""
    start = engine.sim_time
    engine.step(5)
    envelopes = ambulance_sink.envelopes
    assert len(envelopes) == 20
    for i, env in enumerate(envelopes):
        event = env.event
        assert isinstance(event, PositionUpdate)
        assert env.key == event.vehicle_id
        assert event.timestamp == start + timedelta(seconds=i // 4 + 1)
        assert env.headers["eventId"] == event.event_id
        assert env.headers["timestamp"] == event.timestamp.isoformat().replace("+00:00", "Z")
    assert [e.key for e in envelopes[:4]] == ["A1", "A2", "A3", "A4"]


def test_tracking_endpoints(client: TestClient) -> None:
    """GET /tracking/vehicles lists 4; GET /tracking/vehicles/A1 ok; unknown -> 404."""
    resp = client.get("/tracking/vehicles")
    assert resp.status_code == 200
    vehicles = [VehicleStatus.model_validate(v) for v in resp.json()]
    assert [v.vehicle_id for v in vehicles] == ["A1", "A2", "A3", "A4"]
    resp = client.get("/tracking/vehicles/A1")
    assert resp.status_code == 200
    assert VehicleStatus.model_validate(resp.json()).status is AmbulanceStatus.AVAILABLE
    assert client.get("/tracking/vehicles/NOPE").status_code == 404
