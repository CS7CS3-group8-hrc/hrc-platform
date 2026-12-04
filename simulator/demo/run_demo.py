#!/usr/bin/env python3
"""Demo: one emergency call taken all the way through the simulator (see README.md here).

This script plays the ambulance dispatcher, the part the platform's agents will do later.
It only uses the simulator's public HTTP APIs, the same ones the platform will call:

    HIS (EXT-01)               GET  /his/{hospitalId}/census
    Ambulance Tracking (EXT-02) GET  /tracking/vehicles
                               POST /tracking/vehicles/{vehicleId}/messages
                               GET  /tracking/messages/{messageId}/response
    Travel-Time (EXT-04)       POST /travel/times

Meanwhile the simulator publishes to Kafka: PositionUpdate and CrewResponse on
hrc.ambulance.events, A01/A03 on hrc.his.adt.

Standard library only:  python3 demo/run_demo.py [--url http://localhost:8200]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

PLACEMENT_ID = "PL-DEMO-001"
MESSAGE_ID = "MSG-DEMO-001"
CORRELATION_ID = "demo-correlation-001"
DEPARTMENT = "ED"


class Api:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def call(
        self,
        method: str,
        path: str,
        body: Any = None,
        headers: dict[str, str] | None = None,
        ok_404: bool = False,
    ) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base_url + path, data=data, method=method)
        request.add_header("Content-Type", "application/json")
        for name, value in (headers or {}).items():
            request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            if ok_404 and exc.code == 404:
                return None
            sys.exit(f"\n{method} {path} failed: HTTP {exc.code} {exc.read().decode()}")
        except urllib.error.URLError as exc:
            sys.exit(f"\nCannot reach the simulator at {self.base_url}: {exc.reason}")

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.call("GET", path, **kwargs)

    def post(self, path: str, body: Any = None, **kwargs: Any) -> Any:
        return self.call("POST", path, body, **kwargs)


def step(title: str) -> None:
    print(f"\n=== {title}")


def wait_for(description: str, check: Any, timeout_s: float = 300, every_s: float = 0.5) -> Any:
    """Poll check() until it returns something truthy; show a dot per poll."""
    print(f"    waiting for {description} ", end="", flush=True)
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        result = check()
        if result:
            print(" done")
            return result
        print(".", end="", flush=True)
        time.sleep(every_s)
    sys.exit(f"\nTimed out after {timeout_s:.0f} s waiting for {description}.")


def free_beds(census: dict[str, Any], department: str) -> tuple[int, int]:
    wards = [w for w in census["wards"] if w["department"] == department]
    total = sum(w["totalBeds"] for w in wards)
    used = sum(w["occupiedBeds"] + w["outOfServiceBeds"] for w in wards)
    return total - used, total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://localhost:8200", help="simulator base URL")
    parser.add_argument("--speed", type=float, default=10.0, help="sim seconds per real second")
    parser.add_argument(
        "--no-reset", action="store_true", help="don't reload the demo scenario first"
    )
    args = parser.parse_args()
    api = Api(args.url)

    step("1. Simulator control: load the demo scenario and start the clock")
    if not args.no_reset:
        api.post("/sim/scenario/load", {"name": "demo"})
    api.post("/sim/speed", {"multiplier": args.speed})
    ack = api.post("/sim/start")
    print(f"    {ack['status']} at sim time {ack['simTime']}, speed x{ack['speed']:g}")

    state = api.get("/sim/state")
    hospitals = {h["hospitalId"]: h for h in state["hospitals"]}
    print(
        f"    scenario '{state['scenario']}': hospitals {', '.join(hospitals)}, "
        f"ambulances {', '.join(a['vehicleId'] for a in state['ambulances'])}"
    )

    step("2. HIS (EXT-01): bed census before the call")
    before = {}
    for hospital_id in hospitals:
        census = api.get(f"/his/{hospital_id}/census")
        before[hospital_id] = census
        free, total = free_beds(census, DEPARTMENT)
        print(
            f"    {hospital_id} {hospitals[hospital_id]['name']:<30} {DEPARTMENT} free {free}/{total}"
        )

    step("3. Emergency call (scenario timeline, +1 sim minute): nearest ambulance is dispatched")

    def dispatched() -> dict[str, Any] | None:
        vehicles = api.get("/tracking/vehicles")
        return next((v for v in vehicles if v["status"] == "EN_ROUTE_TO_SCENE"), None)

    vehicle = wait_for("an ambulance to be dispatched", dispatched)
    vehicle_id = vehicle["vehicleId"]
    print(
        f"    {vehicle_id} EN_ROUTE_TO_SCENE, patient category {vehicle['patientCategory']}, "
        f"at ({vehicle['lat']:.4f}, {vehicle['lon']:.4f}) heading {vehicle['heading']:.0f}°"
    )
    print("    (every sim second a PositionUpdate for each ambulance goes to hrc.ambulance.events)")

    step("4. Ambulance Tracking (EXT-02): at the scene, patient loaded, waiting for a destination")

    def vehicle_status(wanted: str) -> Any:
        def check() -> dict[str, Any] | None:
            v = api.get(f"/tracking/vehicles/{vehicle_id}")
            return v if v["status"] == wanted else None

        return check

    wait_for(f"{vehicle_id} to reach the scene", vehicle_status("AT_SCENE"))
    vehicle = wait_for(
        f"{vehicle_id} to load the patient (5-15 sim minutes)",
        vehicle_status("AWAITING_DESTINATION"),
    )
    ambulance_state = next(
        a for a in api.get("/sim/state")["ambulances"] if a["vehicleId"] == vehicle_id
    )
    patient_ref = ambulance_state["patientRef"]
    print(f"    {vehicle_id} AWAITING_DESTINATION with synthetic patient {patient_ref}")

    step("5. Travel-Time (EXT-04) + HIS: choose the destination (dispatcher's decision)")
    times = api.post(
        "/travel/times",
        {
            "origin": {"lat": vehicle["lat"], "lon": vehicle["lon"]},
            "destinations": [
                {"id": h["hospitalId"], "lat": h["lat"], "lon": h["lon"]}
                for h in hospitals.values()
            ],
            "vehicleType": "AMBULANCE",
        },
    )
    destination = None
    for t in sorted(times, key=lambda t: t["durationSeconds"]):
        free, total = free_beds(api.get(f"/his/{t['destinationId']}/census"), DEPARTMENT)
        print(
            f"    {t['destinationId']}: {t['distanceKm']:.1f} km, "
            f"{t['durationSeconds'] / 60:.1f} min, {DEPARTMENT} free {free}/{total}"
        )
        if destination is None and free > 0:
            destination = t["destinationId"]
    if destination is None:
        sys.exit(f"No hospital has a free {DEPARTMENT} bed.")
    print(f"    -> nearest with a free {DEPARTMENT} bed: {destination}")

    step(f"6. Ambulance Tracking (EXT-02): send the crew to {destination}")
    receipt = api.post(
        f"/tracking/vehicles/{vehicle_id}/messages",
        {
            "messageId": MESSAGE_ID,
            "type": "DESTINATION",
            "hospitalId": destination,
            "placementId": PLACEMENT_ID,
            "department": DEPARTMENT,
        },
        headers={"X-Correlation-Id": CORRELATION_ID},
    )
    print(
        f"    sendCrewMessage -> {receipt['status']} "
        f"(messageId {MESSAGE_ID}, placementId {PLACEMENT_ID})"
    )
    response = wait_for(
        "the crew's answer (5-20 sim seconds)",
        lambda: api.get(f"/tracking/messages/{MESSAGE_ID}/response", ok_404=True),
    )
    print(f"    crew: {response['response']} at {response['respondedAt']}")
    print(f"    (CrewResponse event on hrc.ambulance.events, correlationId {CORRELATION_ID})")
    if response["response"] != "ACKNOWLEDGED":
        sys.exit(f"Crew rejected the message: {response['reason']}")

    step(f"7. Transport to {destination}, then the hospital admits the patient")
    wait_for(f"{vehicle_id} to arrive at {destination}", vehicle_status("AT_HOSPITAL"))

    def admitted() -> tuple[str, str] | None:
        for hospital in api.get("/sim/state")["hospitals"]:
            if hospital["hospitalId"] != destination:
                continue
            for ward in hospital["wards"]:
                for bed in ward["beds"]:
                    if bed["patientRef"] == patient_ref:
                        return ward["wardId"], bed["bedId"]
        return None

    ward_id, bed_id = wait_for("the admission (A01)", admitted)
    print(f"    {patient_ref} admitted to {ward_id} bed {bed_id}")
    print(f"    (A01 on hrc.his.adt with placementId {PLACEMENT_ID})")

    step("8. HIS (EXT-01): bed census after")
    free_after, total = free_beds(api.get(f"/his/{destination}/census"), DEPARTMENT)
    free_before, _ = free_beds(before[destination], DEPARTMENT)
    print(
        f"    {destination} {DEPARTMENT} free: {free_before}/{total} before -> "
        f"{free_after}/{total} now (background admissions/discharges also move this)"
    )

    counters = api.get("/sim/state")["counters"]
    shown = {k: v for k, v in sorted(counters.items()) if k != "ticks"}
    print(f"\n    events so far: {json.dumps(shown)}")
    print(f"""
Now show the same events in Kafka UI (http://localhost:8090), topics:
  hrc.his.adt           -> the A01 with "placementId": "{PLACEMENT_ID}", key {destination}
  hrc.ambulance.events  -> the CrewResponse for {MESSAGE_ID} (header correlationId
                           {CORRELATION_ID}) and PositionUpdates, key {vehicle_id}""")


if __name__ == "__main__":
    main()
