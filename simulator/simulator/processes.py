"""Background processes and random draws (CLAUDE.md Sections 4.4 and 4.5).

Two layers:
  1. Pure draw functions: take the engine's `Random` and return a number. Easy to unit-test.
  2. Handlers: take the engine, mutate the world, emit events, schedule follow-ups.

Every function that needs randomness takes `rng: Random` explicitly. Never `import random` and
call the module-level functions (determinism, CLAUDE.md 4.1).
"""

from __future__ import annotations

import logging
import math
from random import Random
from typing import TYPE_CHECKING

from simulator import geo
from simulator.contracts import AdtEvent, AdtEventType, AmbulanceStatus, Department

if TYPE_CHECKING:
    from simulator.engine import Engine
    from simulator.world import Ambulance, Bed, Hospital, Incident, Ward

SCENE_MIN_SECONDS = 5 * 60
SCENE_MAX_SECONDS = 15 * 60
CREW_RESPONSE_MIN_SECONDS = 5
CREW_RESPONSE_MAX_SECONDS = 20
HANDOVER_SECONDS = 10 * 60
ARRIVAL_ADMISSION_DELAY_SECONDS = 60  # "after a short delay" (4.6 step 4)
LOS_SIGMA = 0.8  # lognormal shape parameter; spread of length of stay

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- pure draws


def next_arrival_seconds(rng: Random, rate_per_hour: float) -> float:
    """Inter-arrival time of a Poisson process: exponential with mean 3600 / rate seconds.

    Returns float('inf') if rate <= 0 (the arrival never happens).
    """
    if rate_per_hour <= 0:
        return math.inf
    return rng.expovariate(rate_per_hour / 3600)


def lognormal_mu(mean: float, sigma: float) -> float:
    """μ such that a lognormal(μ, σ) has the given mean: μ = ln(mean) − σ²/2."""
    return math.log(mean) - sigma**2 / 2


def draw_length_of_stay_seconds(rng: Random, mean_hours: float, sigma: float = LOS_SIGMA) -> float:
    """Lognormal length of stay with the given mean (hours), returned in seconds."""
    return rng.lognormvariate(lognormal_mu(mean_hours, sigma), sigma) * 3600


def draw_scene_seconds(rng: Random) -> int:
    """Uniform integer in [SCENE_MIN_SECONDS, SCENE_MAX_SECONDS]."""
    return rng.randint(SCENE_MIN_SECONDS, SCENE_MAX_SECONDS)


def draw_crew_response_seconds(rng: Random) -> int:
    """Uniform integer in [CREW_RESPONSE_MIN_SECONDS, CREW_RESPONSE_MAX_SECONDS]."""
    return rng.randint(CREW_RESPONSE_MIN_SECONDS, CREW_RESPONSE_MAX_SECONDS)


def draw_category(rng: Random, weights: dict[str, float]) -> str:
    """Pick a patient category from mass_casualty `categories` weights.

    Keys are sorted so the result doesn't depend on YAML ordering quirks.
    """
    keys = sorted(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


# --------------------------------------------------------------------------- HIS handlers


def schedule_background_admissions(engine: Engine) -> None:
    """Called once after a scenario loads. For every hospital × department with a rate > 0,
    schedule the first arrival via `schedule_next_admission`.

    Hospitals in scenario order, departments in sorted order, so the draws are deterministic.
    """
    rates = engine.require_scenario().background.admissions_per_hour
    for hospital_id in engine.require_world().hospitals:
        for department in sorted(rates):
            if rates[department] > 0:
                schedule_next_admission(engine, hospital_id, department)


def schedule_next_admission(engine: Engine, hospital_id: str, department: Department) -> None:
    """Schedule the next Poisson arrival for (hospital, department).

    Skipped if the hospital has no ward of that department. Each arrival reschedules the next.
    """
    if not engine.require_world().hospital(hospital_id).wards_in(department):
        return
    rate = engine.require_scenario().background.admissions_per_hour.get(department, 0.0)
    delay = next_arrival_seconds(engine.rng, rate)
    if math.isinf(delay):
        return

    def arrive() -> None:
        background_admission(engine, hospital_id, department)
        schedule_next_admission(engine, hospital_id, department)

    engine.schedule_in(delay, f"admission:{hospital_id}:{department}", arrive)


def background_admission(engine: Engine, hospital_id: str, department: Department) -> None:
    """One background arrival (4.4): a random FREE bed in the department, or counted as
    `capacity_full` and dropped."""
    free = engine.require_world().hospital(hospital_id).free_beds_in(department)
    if not free:
        engine.count("capacity_full")
        return
    ward, bed = engine.rng.choice(free)
    admit_patient(
        engine, hospital_id, ward.ward_id, bed.bed_id, engine.next_patient_ref(), placement_id=None
    )


def admit_patient(
    engine: Engine,
    hospital_id: str,
    ward_id: str,
    bed_id: str,
    patient_ref: str,
    placement_id: str | None,
) -> AdtEvent:
    """Occupy the bed, emit A01, schedule the discharge (and maybe an ED→ICU transfer).

    emit_adt drops the event if the HIS feed is offline: the bed still fills, the event is lost.
    """
    hospital = engine.require_world().hospital(hospital_id)
    ward, bed = _find_bed(hospital, ward_id, bed_id)
    bed.occupy(patient_ref, engine.sim_time)
    event = AdtEvent(
        event_id=engine.new_uuid(),
        event_type=AdtEventType.A01,
        hospital_id=hospital_id,
        ward_id=ward.ward_id,
        bed_id=bed.bed_id,
        department=ward.department,
        patient_ref=patient_ref,
        placement_id=placement_id,
        occurred_at=engine.sim_time,
    )
    engine.emit_adt(event)

    background = engine.require_scenario().background
    mean_los = background.mean_length_of_stay_hours.get(ward.department)
    if mean_los is None:
        # OPEN POINT 3: no mean LOS for this department. Matches engine.reset() for now: the
        # patient is never discharged.
        return event
    los = draw_length_of_stay_seconds(engine.rng, mean_los)
    if ward.department is Department.ED and engine.rng.random() < (
        background.ed_to_icu_transfer_probability
    ):
        # OPEN POINTS 1 and 2: when the transfer happens and what follows a failed one.
        raise NotImplementedError("ED→ICU transfer timing is not decided yet (open points 1-2)")
    engine.schedule_in(
        los,
        f"discharge:{patient_ref}",
        lambda: discharge_patient(engine, hospital_id, patient_ref),
    )
    return event


def _find_bed(hospital: Hospital, ward_id: str, bed_id: str) -> tuple[Ward, Bed]:
    for ward in hospital.wards:
        if ward.ward_id == ward_id:
            for bed in ward.beds:
                if bed.bed_id == bed_id:
                    return ward, bed
    raise KeyError(f"{hospital.hospital_id} has no bed {ward_id}/{bed_id}")


def discharge_patient(engine: Engine, hospital_id: str, patient_ref: str) -> None:
    """Free the patient's bed and emit A03.

    The patient is looked up by ref (they may have been transferred meanwhile). If they're not
    in this hospital any more, nothing happens.
    """
    hospital = engine.require_world().hospital(hospital_id)
    found = hospital.find_patient(patient_ref)
    if found is None:
        return
    ward, bed = found
    bed.release()
    engine.emit_adt(
        AdtEvent(
            event_id=engine.new_uuid(),
            event_type=AdtEventType.A03,
            hospital_id=hospital_id,
            ward_id=ward.ward_id,
            bed_id=bed.bed_id,
            department=ward.department,
            patient_ref=patient_ref,
            occurred_at=engine.sim_time,
        )
    )


def transfer_patient(
    engine: Engine, hospital_id: str, patient_ref: str, to_department: Department
) -> None:
    """Internal transfer (A02), e.g. ED → ICU. Off by default.

    TODO: if a FREE bed exists in to_department, release the old bed, occupy the new one,
    emit A02 with fromWardId/fromBedId, and reschedule discharge from the new ward's LOS.
    If no bed, count "transfer_no_free_bed" and leave the patient where they are.
    """
    raise NotImplementedError


# --------------------------------------------------------------------------- ambulance handlers


def on_arrive_at_scene(engine: Engine, vehicle_id: str) -> None:
    """EN_ROUTE_TO_SCENE reached target: AT_SCENE for a random 5-15 sim minutes."""
    engine.require_world().ambulance(vehicle_id).arrive_at_scene()
    engine.schedule_in(
        draw_scene_seconds(engine.rng),
        f"load_patient:{vehicle_id}",
        lambda: load_patient_at_scene(engine, vehicle_id),
    )


def load_patient_at_scene(engine: Engine, vehicle_id: str) -> None:
    """Scene time over: patient on board → AWAITING_DESTINATION. This vehicle's patient is
    removed from the incident; the incident is dropped once nobody is left waiting."""
    world = engine.require_world()
    ambulance = world.ambulance(vehicle_id)
    ambulance.load_patient(engine.next_patient_ref())
    incident = world.incidents.get(ambulance.incident_id or "")
    if incident is None:
        return
    # waiting_categories[k] belongs to assigned_vehicle_ids[k] (see dispatch_to_incident).
    k = incident.assigned_vehicle_ids.index(vehicle_id)
    del incident.assigned_vehicle_ids[k]
    del incident.waiting_categories[k]
    if not incident.waiting_categories:
        del world.incidents[incident.incident_id]


def on_arrive_at_hospital(engine: Engine, vehicle_id: str) -> None:
    """TRANSPORTING reached target (4.6 step 4): staff admit the patient after a short delay,
    and the crew is free again after the handover."""
    engine.require_world().ambulance(vehicle_id).arrive_at_hospital()
    engine.schedule_in(
        ARRIVAL_ADMISSION_DELAY_SECONDS,
        f"arrival_admission:{vehicle_id}",
        lambda: arrival_admission(engine, vehicle_id),
    )
    engine.schedule_in(
        HANDOVER_SECONDS,
        f"handover:{vehicle_id}",
        lambda: handover_complete(engine, vehicle_id),
    )


def arrival_admission(engine: Engine, vehicle_id: str) -> None:
    """Hospital staff admit the ambulance patient (4.6 step 4), carrying the placementId.

    No FREE bed in that department → warn `arrival_no_free_bed`, count it, admit nothing.
    """
    ambulance = engine.require_world().ambulance(vehicle_id)
    hospital_id = ambulance.destination_hospital_id
    department = ambulance.destination_department
    patient_ref = ambulance.patient_ref
    if hospital_id is None or department is None or patient_ref is None:
        return
    free = engine.require_world().hospital(hospital_id).free_beds_in(department)
    if not free:
        log.warning(
            "arrival_no_free_bed",
            extra={
                "simTime": engine.sim_time.isoformat(),
                "hospitalId": hospital_id,
                "department": str(department),
                "vehicleId": vehicle_id,
                "placementId": ambulance.placement_id,
            },
        )
        engine.count("arrival_no_free_bed")
        return
    ward, bed = engine.rng.choice(free)
    admit_patient(
        engine, hospital_id, ward.ward_id, bed.bed_id, patient_ref, ambulance.placement_id
    )


def handover_complete(engine: Engine, vehicle_id: str) -> None:
    """AT_HOSPITAL over: RETURNING to base."""
    engine.require_world().ambulance(vehicle_id).hand_over_and_return()


def on_arrive_at_base(engine: Engine, vehicle_id: str) -> None:
    """RETURNING reached base: AVAILABLE, then serve any incident still waiting."""
    engine.require_world().ambulance(vehicle_id).arrive_at_base()
    engine.dispatch_waiting_incidents()


def dispatch_to_incident(engine: Engine, incident: Incident) -> int:
    """Send AVAILABLE ambulances (nearest first, by haversine) to an incident until every
    waiting patient has one or no ambulance is free. Returns how many were dispatched.

    Equal distances are tie-broken by vehicle_id so it stays deterministic.
    Spec text (CLAUDE.md 6): only AVAILABLE ambulances are candidates (OPEN POINT 4).
    The k-th ambulance assigned takes waiting_categories[k] (OPEN POINT 5).
    """
    world = engine.require_world()

    def distance(amb: Ambulance) -> tuple[float, str]:
        return (geo.haversine_km(amb.lat, amb.lon, incident.lat, incident.lon), amb.vehicle_id)

    candidates = sorted(
        (a for a in world.ambulances.values() if a.status is AmbulanceStatus.AVAILABLE),
        key=distance,
    )
    dispatched = 0
    for amb in candidates:
        if incident.unassigned_patients <= 0:
            break
        category = incident.waiting_categories[len(incident.assigned_vehicle_ids)]
        amb.dispatch_to_scene(incident.incident_id, incident.lat, incident.lon, category)
        incident.assigned_vehicle_ids.append(amb.vehicle_id)
        dispatched += 1
    return dispatched
