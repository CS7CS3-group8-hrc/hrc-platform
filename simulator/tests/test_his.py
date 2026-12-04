"""Milestone 3: background ADT and census (CLAUDE.md 4.4, 5.1)."""

from fastapi.testclient import TestClient

from simulator.contracts import AdtEventType, BedCensus, BedStatus, Department
from simulator.engine import Engine
from simulator.processes import background_admission
from simulator.sinks import InMemorySink

from .helpers import adt_events, fill_department


def test_background_admissions_emit_a01(engine: Engine, adt_sink: InMemorySink) -> None:
    """Run 2 sim hours: some A01 events, each into a bed that's now OCCUPIED (unless that
    patient has been discharged since, which a short lognormal stay allows)."""
    engine.run_for(2 * 3600)
    admits = adt_events(adt_sink, AdtEventType.A01)
    assert admits
    discharged = {e.patient_ref for e in adt_events(adt_sink, AdtEventType.A03)}
    world = engine.require_world()
    for event in admits:
        assert event.placement_id is None  # background arrivals aren't platform placements
        if event.patient_ref in discharged:
            continue
        found = world.hospital(event.hospital_id).find_patient(event.patient_ref)
        assert found is not None
        ward, bed = found
        assert (ward.ward_id, bed.bed_id) == (event.ward_id, event.bed_id)
        assert bed.status is BedStatus.OCCUPIED


def test_discharges_emit_a03(engine: Engine, adt_sink: InMemorySink) -> None:
    """Run 12 sim hours: ED LOS mean 4 h, so A03s appear and free their beds."""
    engine.run_for(12 * 3600)
    discharges = adt_events(adt_sink, AdtEventType.A03)
    assert any(e.department is Department.ED for e in discharges)
    world = engine.require_world()
    for event in discharges:
        assert world.hospital(event.hospital_id).find_patient(event.patient_ref) is None


def test_capacity_full_counted_not_invented(engine: Engine, adt_sink: InMemorySink) -> None:
    """Fill a ward, force an admission: counters['capacity_full'] increments, no bed overflow."""
    fill_department(engine, "H001", Department.ICU)
    before = engine.counters["capacity_full"]
    background_admission(engine, "H001", Department.ICU)
    assert engine.counters["capacity_full"] == before + 1
    assert adt_events(adt_sink) == []
    assert engine.require_world().check_invariants() == []


def test_census_endpoint(client: TestClient, engine: Engine) -> None:
    """GET /his/H001/census validates as BedCensus; counts match the world; no patientRef."""
    engine.run_for(600)
    resp = client.get("/his/H001/census")
    assert resp.status_code == 200
    census = BedCensus.model_validate(resp.json())
    assert census.as_of == engine.sim_time
    hospital = engine.require_world().hospital("H001")
    for ward_census, ward in zip(census.wards, hospital.wards, strict=True):
        assert ward_census.ward_id == ward.ward_id
        assert ward_census.total_beds == ward.total_beds
        assert ward_census.occupied_beds == len(ward.beds_with_status(BedStatus.OCCUPIED))
    assert "patientRef" not in resp.text
    assert "SIM-PT-" not in resp.text


def test_census_unknown_hospital_404(client: TestClient) -> None:
    """GET /his/NOPE/census -> 404."""
    assert client.get("/his/NOPE/census").status_code == 404
