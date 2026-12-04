"""Milestone 8: fault injection (CLAUDE.md 6, 10)."""

from datetime import timedelta

from fastapi.testclient import TestClient

from simulator.contracts import (
    AmbulanceStatus,
    BedStatus,
    CrewMessage,
    Department,
    InjectionType,
    PositionUpdate,
)
from simulator.engine import Engine
from simulator.processes import CREW_RESPONSE_MAX_SECONDS
from simulator.sinks import InMemorySink

from .helpers import adt_events


def test_his_feed_down(client: TestClient, engine: Engine, adt_sink: InMemorySink) -> None:
    """his_feed_down H001 for 30 min: census 503, no ADT for H001 during it (beds still change),
    census 200 again after."""
    resp = client.post(
        "/sim/inject",
        json={"type": "his_feed_down", "params": {"hospitalId": "H001", "durationMinutes": 30}},
    )
    assert resp.status_code == 200
    resp = client.get("/his/H001/census")
    assert resp.status_code == 503
    assert resp.headers["retry-after"] == "30"
    assert client.get("/his/H002/census").status_code == 200

    engine.run_for(30 * 60 - 1)
    assert client.get("/his/H001/census").status_code == 503
    assert [e for e in adt_events(adt_sink) if e.hospital_id == "H001"] == []
    assert engine.counters["adt_dropped_feed_down"] > 0  # the world moved on, events were lost
    assert any(e.hospital_id != "H001" for e in adt_events(adt_sink))

    engine.step()
    assert client.get("/his/H001/census").status_code == 200


def test_telemetry_offline(
    client: TestClient, engine: Engine, ambulance_sink: InMemorySink
) -> None:
    """telemetry_offline A1 2 min: no A1 PositionUpdates, updatedAt goes stale (> 60 s),
    crew message -> QUEUED and is answered after telemetry returns."""
    engine.step()
    last_seen = engine.sim_time
    engine.inject(InjectionType.TELEMETRY_OFFLINE, {"vehicleId": "A1", "durationMinutes": 2})
    ambulance_sink.clear()

    resp = client.post(
        "/tracking/vehicles/A1/messages",
        json={"messageId": "m-1", "type": "DESTINATION", "hospitalId": "H001", "department": "ED"},
    )
    assert resp.json()["status"] == "QUEUED"

    engine.run_for(2 * 60 - 1)
    positions = [e.event for e in ambulance_sink.envelopes if isinstance(e.event, PositionUpdate)]
    assert positions and all(p.vehicle_id != "A1" for p in positions)
    status = client.get("/tracking/vehicles/A1").json()
    assert status["online"] is False
    assert status["updatedAt"] == last_seen.isoformat().replace("+00:00", "Z")
    assert engine.sim_time - last_seen > timedelta(seconds=60)
    assert client.get("/tracking/messages/m-1/response").status_code == 404

    engine.step(1 + CREW_RESPONSE_MAX_SECONDS)
    assert client.get("/tracking/vehicles/A1").json()["online"] is True
    # Delivered once telemetry returned. A1 is AVAILABLE, so a DESTINATION doesn't fit: REJECTED.
    assert client.get("/tracking/messages/m-1/response").json()["response"] == "REJECTED"


def test_beds_out_of_service(engine: Engine) -> None:
    """beds_out_of_service H003 ICU 3: previously FREE beds become OUT_OF_SERVICE, the census
    shows it, and any shortfall is counted.

    Baseline H003 ICU has 12 beds at 85% occupancy, so only 2 are FREE at start: the third is
    a shortfall (the spec says mark what's there, never take an OCCUPIED bed)."""
    hospital = engine.require_world().hospital("H003")
    free_before = {b.bed_id for _, b in hospital.free_beds_in(Department.ICU)}
    occupied_before = {
        b.bed_id
        for w in hospital.wards_in(Department.ICU)
        for b in w.beds_with_status(BedStatus.OCCUPIED)
    }
    engine.inject(
        InjectionType.BEDS_OUT_OF_SERVICE, {"hospitalId": "H003", "department": "ICU", "count": 3}
    )
    oos = {
        b.bed_id
        for w in hospital.wards_in(Department.ICU)
        for b in w.beds_with_status(BedStatus.OUT_OF_SERVICE)
    }
    assert len(oos) == min(3, len(free_before))
    assert oos <= free_before and not (oos & occupied_before)
    assert engine.counters["beds_out_of_service_shortfall"] == 3 - len(oos)
    icu = next(w for w in engine.get_bed_census("H003").wards if w.ward_id == "H003-ICU")
    assert icu.out_of_service_beds == len(oos)


def test_mass_casualty_dispatches_as_ambulances_free_up(engine: Engine) -> None:
    """15 casualties, 4 ambulances: all 4 dispatched, the rest wait; incident drains over time.

    Ambulances only free up after the platform sends them a destination, so this test plays
    the dispatcher: every AWAITING_DESTINATION ambulance is sent to H002 GENERAL."""
    engine.inject(
        InjectionType.MASS_CASUALTY,
        {
            "lat": 53.347,
            "lon": -6.244,
            "casualties": 15,
            "categories": {"TRAUMA": 0.6, "BURNS": 0.4},
        },
    )
    world = engine.require_world()
    (incident,) = world.incidents.values()
    assert len(incident.assigned_vehicle_ids) == 4
    assert incident.unassigned_patients == 11
    assert all(a.status is AmbulanceStatus.EN_ROUTE_TO_SCENE for a in world.ambulances.values())

    sent: set[tuple[str, str]] = set()
    served = 0

    def dispatcher_step() -> bool:
        nonlocal served
        for amb in world.ambulances.values():
            if amb.status is AmbulanceStatus.AWAITING_DESTINATION:
                key = (amb.vehicle_id, amb.patient_ref or "")
                if key not in sent:
                    sent.add(key)
                    served += 1
                    engine.send_crew_message(
                        amb.vehicle_id,
                        CrewMessage(
                            message_id=f"m-{served}",
                            type="DESTINATION",
                            hospital_id="H002",
                            department="GENERAL",
                        ),
                    )
        return not world.incidents

    assert engine.run_until(dispatcher_step, max_seconds=8 * 3600)
    # Baseline's own timeline adds two emergency_calls (+00:02 and +00:07): 15 + 2 patients.
    assert len(engine.require_scenario().injections) == 2
    assert served == 15 + 2
    assert world.check_invariants() == []
