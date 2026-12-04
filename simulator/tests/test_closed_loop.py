"""Milestone 6: the thin slice end to end, driven through the HTTP API (CLAUDE.md 4.6, 10)."""

from typing import Any

from fastapi.testclient import TestClient

from simulator.contracts import (
    AdtEventType,
    AmbulanceStatus,
    BedStatus,
    CrewResponseEvent,
    Department,
)
from simulator.engine import Engine
from simulator.processes import (
    ARRIVAL_ADMISSION_DELAY_SECONDS,
    CREW_RESPONSE_MAX_SECONDS,
    HANDOVER_SECONDS,
    SCENE_MAX_SECONDS,
)
from simulator.sinks import InMemorySink

from .helpers import NEAR_A3, adt_events, call_near_a3, fill_department, run_until_status


def _vehicles(client: TestClient) -> dict[str, dict[str, Any]]:
    return {v["vehicleId"]: v for v in client.get("/tracking/vehicles").json()}


def _run_to_awaiting(client: TestClient, engine: Engine) -> str:
    """Inject a call over HTTP and step until a vehicle (seen over HTTP) awaits a destination."""
    resp = client.post("/sim/inject", json={"type": "emergency_call", "params": NEAR_A3})
    assert resp.status_code == 200
    for _ in range(SCENE_MAX_SECONDS + 600):
        engine.step()
        waiting = [v for v, s in _vehicles(client).items() if s["status"] == "AWAITING_DESTINATION"]
        if waiting:
            return waiting[0]
    raise AssertionError("no vehicle reached AWAITING_DESTINATION")


def _send(client: TestClient, vehicle_id: str, message_id: str, **fields: Any) -> dict[str, Any]:
    body = {"messageId": message_id, "type": "DESTINATION", "department": "ED", **fields}
    resp = client.post(
        f"/tracking/vehicles/{vehicle_id}/messages",
        json=body,
        headers={"X-Correlation-Id": f"corr-{message_id}"},
    )
    assert resp.status_code == 200, resp.text
    result: dict[str, Any] = resp.json()
    return result


def _occupied(engine: Engine, hospital_id: str, department: Department) -> int:
    hospital = engine.require_world().hospital(hospital_id)
    return sum(len(w.beds_with_status(BedStatus.OCCUPIED)) for w in hospital.wards_in(department))


def test_closed_loop(
    client: TestClient, engine: Engine, adt_sink: InMemorySink, ambulance_sink: InMemorySink
) -> None:
    """
    1. POST /sim/inject emergency_call
    2. step until some vehicle is AWAITING_DESTINATION (check via GET /tracking/vehicles)
    3. POST /tracking/vehicles/{id}/messages {type: DESTINATION, hospitalId: H002,
       placementId: PL-TEST, department: ED} -> DELIVERED
    4. GET /tracking/messages/{messageId}/response -> 404, then step 20 s -> ACKNOWLEDGED
    5. a CrewResponse event is on ambulance_sink
    6. step until AT_HOSPITAL, then past the admission delay
    7. adt_sink has an A01 at H002/ED with placementId == "PL-TEST"; H002 ED occupied count +1
    """
    vid = _run_to_awaiting(client, engine)
    receipt = _send(client, vid, "m-1", hospitalId="H002", placementId="PL-TEST")
    assert receipt == {"messageId": "m-1", "vehicleId": vid, "status": "DELIVERED"}

    assert client.get("/tracking/messages/m-1/response").status_code == 404
    engine.step(CREW_RESPONSE_MAX_SECONDS)
    resp = client.get("/tracking/messages/m-1/response")
    assert resp.status_code == 200
    assert resp.json()["response"] == "ACKNOWLEDGED"

    crew_events = [e for e in ambulance_sink.envelopes if isinstance(e.event, CrewResponseEvent)]
    assert len(crew_events) == 1
    assert crew_events[0].key == vid
    assert crew_events[0].headers["correlationId"] == "corr-m-1"

    status = _vehicles(client)[vid]
    assert (status["status"], status["destinationHospitalId"], status["placementId"]) == (
        "TRANSPORTING",
        "H002",
        "PL-TEST",
    )

    amb = engine.require_world().ambulance(vid)
    run_until_status(engine, amb, AmbulanceStatus.AT_HOSPITAL)
    adt_sink.clear()
    occupied_before = _occupied(engine, "H002", Department.ED)
    engine.step(ARRIVAL_ADMISSION_DELAY_SECONDS)

    placed = [e for e in adt_events(adt_sink, AdtEventType.A01) if e.placement_id == "PL-TEST"]
    assert len(placed) == 1
    assert (placed[0].hospital_id, placed[0].department) == ("H002", Department.ED)
    assert placed[0].patient_ref == amb.patient_ref
    assert _occupied(engine, "H002", Department.ED) == occupied_before + 1

    # Handover, then back to base and AVAILABLE again.
    engine.step(HANDOVER_SECONDS)
    assert amb.status is AmbulanceStatus.RETURNING and amb.patient_ref is None
    run_until_status(engine, amb, AmbulanceStatus.AVAILABLE)
    assert (amb.lat, amb.lon) == (amb.base_lat, amb.base_lon)


def test_crew_reject_next(client: TestClient, engine: Engine) -> None:
    """Arm crew_reject_next for the vehicle: response REJECTED with the reason; vehicle stays
    AWAITING_DESTINATION; the following message is ACKNOWLEDGED."""
    vid = _run_to_awaiting(client, engine)
    resp = client.post(
        "/sim/inject",
        json={"type": "crew_reject_next", "params": {"vehicleId": vid, "reason": "crew busy"}},
    )
    assert resp.status_code == 200

    _send(client, vid, "m-1", hospitalId="H002")
    engine.step(CREW_RESPONSE_MAX_SECONDS)
    first = client.get("/tracking/messages/m-1/response").json()
    assert (first["response"], first["reason"]) == ("REJECTED", "crew busy")
    assert _vehicles(client)[vid]["status"] == "AWAITING_DESTINATION"

    _send(client, vid, "m-2", hospitalId="H002")
    engine.step(CREW_RESPONSE_MAX_SECONDS)
    assert client.get("/tracking/messages/m-2/response").json()["response"] == "ACKNOWLEDGED"


def test_arrival_no_free_bed(engine: Engine, adt_sink: InMemorySink) -> None:
    """Fill H002 ED, complete a transport there: no A01, counters['arrival_no_free_bed'] == 1."""
    from simulator.contracts import CrewMessage

    amb = call_near_a3(engine)
    run_until_status(engine, amb, AmbulanceStatus.AWAITING_DESTINATION)
    engine.send_crew_message(
        amb.vehicle_id,
        CrewMessage(message_id="m-1", type="DESTINATION", hospital_id="H002", department="ED"),
    )
    run_until_status(engine, amb, AmbulanceStatus.AT_HOSPITAL)
    fill_department(engine, "H002", Department.ED)
    adt_sink.clear()
    engine.step(ARRIVAL_ADMISSION_DELAY_SECONDS)
    assert [e for e in adt_events(adt_sink, AdtEventType.A01) if e.hospital_id == "H002"] == []
    assert engine.counters["arrival_no_free_bed"] == 1
    assert engine.require_world().check_invariants() == []


def test_reroute_while_transporting(client: TestClient, engine: Engine) -> None:
    """REROUTE to H003 while TRANSPORTING to H002 -> after ACK, destination is H003 and it
    arrives there."""
    vid = _run_to_awaiting(client, engine)
    _send(client, vid, "m-1", hospitalId="H002", placementId="PL-1")
    engine.step(CREW_RESPONSE_MAX_SECONDS)
    assert _vehicles(client)[vid]["destinationHospitalId"] == "H002"

    _send(client, vid, "m-2", type="REROUTE", hospitalId="H003", placementId="PL-2")
    engine.step(CREW_RESPONSE_MAX_SECONDS)
    assert client.get("/tracking/messages/m-2/response").json()["response"] == "ACKNOWLEDGED"
    status = _vehicles(client)[vid]
    assert (status["destinationHospitalId"], status["placementId"]) == ("H003", "PL-2")

    amb = engine.require_world().ambulance(vid)
    run_until_status(engine, amb, AmbulanceStatus.AT_HOSPITAL)
    h003 = engine.require_world().hospital("H003")
    assert (amb.lat, amb.lon) == (h003.lat, h003.lon)
