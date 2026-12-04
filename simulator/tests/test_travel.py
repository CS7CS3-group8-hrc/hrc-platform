"""Milestone 5: travel-time source (CLAUDE.md 5.3)."""

from fastapi.testclient import TestClient

from simulator import geo
from simulator.contracts import TRAVEL_SOURCE, Route, TravelTime
from simulator.engine import Engine

CENTRE = {"lat": 53.3498, "lon": -6.2603}
HOSPITALS = [
    {"id": "H001", "lat": 53.3900, "lon": -6.2230},
    {"id": "H002", "lat": 53.3440, "lon": -6.3000},
    {"id": "H003", "lat": 53.3000, "lon": -6.2150},
]


def _times(client: TestClient) -> list[TravelTime]:
    resp = client.post("/travel/times", json={"origin": CENTRE, "destinations": HOSPITALS})
    assert resp.status_code == 200
    return [TravelTime.model_validate(t) for t in resp.json()]


def test_travel_times_ranked_by_distance(client: TestClient) -> None:
    """POST /travel/times from the city centre to H001, H002, H003: one TravelTime each, source
    SIMULATED_ESTIMATE, durations consistent with geo.travel_duration_seconds."""
    times = _times(client)
    assert [t.destination_id for t in times] == ["H001", "H002", "H003"]
    for t, h in zip(times, HOSPITALS, strict=True):
        km = geo.haversine_km(CENTRE["lat"], CENTRE["lon"], h["lat"], h["lon"])
        assert t.source == TRAVEL_SOURCE
        assert t.distance_km == round(km * 1.3, 3)
        assert t.duration_seconds == geo.travel_duration_seconds(km, 60, 1.3)
    by_distance = sorted(times, key=lambda t: t.distance_km)
    assert by_distance == sorted(times, key=lambda t: t.duration_seconds)


def test_route_path_sampled(client: TestClient) -> None:
    """POST /travel/route: path starts at origin, ends at destination, points <= ~200 m apart."""
    dest = {"lat": HOSPITALS[0]["lat"], "lon": HOSPITALS[0]["lon"]}
    resp = client.post("/travel/route", json={"origin": CENTRE, "destination": dest})
    assert resp.status_code == 200
    route = Route.model_validate(resp.json())
    assert route.path[0] == (CENTRE["lat"], CENTRE["lon"])
    assert route.path[-1] == (dest["lat"], dest["lon"])
    for a, b in zip(route.path, route.path[1:], strict=False):
        assert geo.haversine_km(*a, *b) <= geo.PATH_SAMPLE_KM + 1e-6


def test_road_condition_slows_estimates(client: TestClient, engine: Engine) -> None:
    """Inject road_condition factor 2.0: duration doubles; GET /travel/conditions/dublin lists it;
    after durationMinutes it's gone."""
    before = _times(client)
    resp = client.post(
        "/sim/inject",
        json={
            "type": "road_condition",
            "params": {"areaId": "dublin", "factor": 2.0, "durationMinutes": 10},
        },
    )
    assert resp.status_code == 200
    during = _times(client)
    for b, d in zip(before, during, strict=True):
        assert abs(d.duration_seconds - 2 * b.duration_seconds) <= 1  # rounding
        assert d.distance_km == b.distance_km
    conditions = client.get("/travel/conditions/dublin").json()
    assert [(c["areaId"], c["factor"]) for c in conditions] == [("dublin", 2.0)]
    assert client.get("/travel/conditions/elsewhere").json() == []

    engine.run_for(10 * 60)
    assert client.get("/travel/conditions/dublin").json() == []
    assert _times(client) == before
