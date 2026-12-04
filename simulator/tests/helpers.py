"""Small helpers shared by the tests."""

from __future__ import annotations

from typing import Any

from simulator.contracts import AdtEvent, AdtEventType, AmbulanceStatus, InjectionType
from simulator.engine import Engine
from simulator.sinks import InMemorySink
from simulator.world import Ambulance

# Right next to A3's base (53.3200, -6.2500), far from the other bases.
NEAR_A3 = {"lat": 53.3205, "lon": -6.2505, "patientCategory": "TRAUMA"}


def adt_events(sink: InMemorySink, event_type: AdtEventType | None = None) -> list[AdtEvent]:
    events = [e for e in sink.events if isinstance(e, AdtEvent)]
    return [e for e in events if event_type is None or e.event_type is event_type]


def call_near_a3(engine: Engine) -> Ambulance:
    """Inject an emergency call next to A3's base and return A3 (the one dispatched)."""
    engine.inject(InjectionType.EMERGENCY_CALL, dict(NEAR_A3))
    return engine.require_world().ambulance("A3")


def run_until_status(
    engine: Engine, amb: Ambulance, status: AmbulanceStatus, max_seconds: int = 3600
) -> None:
    assert engine.run_until(lambda: amb.status is status, max_seconds), (
        f"{amb.vehicle_id} still {amb.status} after {max_seconds} s, wanted {status}"
    )


def fill_department(engine: Engine, hospital_id: str, department: Any) -> None:
    """Occupy every FREE bed in a department, without emitting events."""
    hospital = engine.require_world().hospital(hospital_id)
    for _, bed in hospital.free_beds_in(department):
        bed.occupy(engine.next_patient_ref(), engine.sim_time)
