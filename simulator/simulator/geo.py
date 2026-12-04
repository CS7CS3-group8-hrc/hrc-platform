"""Pure geometry helpers (CLAUDE.md Sections 4.5 and 5.3).

Everything here is a pure function of its inputs: no RNG, no clock, no state.
That makes this the easiest module to start with and to unit-test.
"""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0088
ARRIVAL_RADIUS_KM = 0.05  # "within 50 m" counts as arrived
PATH_SAMPLE_KM = 0.2  # Route.path is sampled every ~200 m

LatLonPair = tuple[float, float]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres.

    Steps:
      - convert degrees to radians (math.radians)
      - a = sin²(Δφ/2) + cos φ1 · cos φ2 · sin²(Δλ/2)
      - return 2 · R · asin(√a)
    Sanity check: Dublin Spire (53.3498, -6.2603) to Dublin Airport (53.4264, -6.2499) ≈ 8.5 km.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def initial_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compass heading from point 1 towards point 2, in degrees [0, 360). 0 = north, 90 = east.

    Steps:
      - θ = atan2(sin Δλ · cos φ2, cos φ1 · sin φ2 − sin φ1 · cos φ2 · cos Δλ)
      - return (degrees(θ) + 360) % 360
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    theta = math.atan2(
        math.sin(dlam) * math.cos(phi2),
        math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam),
    )
    return (math.degrees(theta) + 360) % 360


def interpolate(a: LatLonPair, b: LatLonPair, fraction: float) -> LatLonPair:
    """Point a `fraction` (0..1) of the way from a to b.

    Linear interpolation of lat/lon is fine at city scale (a few km); no need for slerp.
    Clamps fraction to [0, 1] and lerps each coordinate.
    """
    f = min(max(fraction, 0.0), 1.0)
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def move_towards(
    current: LatLonPair, target: LatLonPair, step_km: float
) -> tuple[LatLonPair, bool]:
    """Advance from `current` towards `target` by `step_km` along the straight line.

    Returns (new_position, arrived). `arrived` is True when the remaining distance after the
    step is within ARRIVAL_RADIUS_KM, or the step would overshoot; in that case snap to `target`.

    Steps:
      - remaining = haversine_km(current, target)
      - if remaining - step_km <= ARRIVAL_RADIUS_KM: return target, True
      - else: return interpolate(current, target, step_km / remaining), False
    """
    remaining = haversine_km(*current, *target)
    if remaining - step_km <= ARRIVAL_RADIUS_KM:
        return target, True
    return interpolate(current, target, step_km / remaining), False


def sample_path(a: LatLonPair, b: LatLonPair, every_km: float = PATH_SAMPLE_KM) -> list[LatLonPair]:
    """Straight-line path from a to b, sampled every ~`every_km`. Includes both endpoints.

    Steps:
      - n = max(1, ceil(distance / every_km))
      - return [interpolate(a, b, i / n) for i in range(n + 1)]
    """
    n = max(1, math.ceil(haversine_km(*a, *b) / every_km))
    return [interpolate(a, b, i / n) for i in range(n + 1)]


def travel_duration_seconds(
    distance_km: float,
    speed_kmh: float,
    road_distance_factor: float,
    congestion_factor: float = 1.0,
) -> int:
    """Estimated duration (CLAUDE.md 5.3):

        distance × road_distance_factor ÷ speed × congestion_factor   (in hours → seconds)

    Rounded to an int number of seconds.
    """
    hours = distance_km * road_distance_factor / speed_kmh * congestion_factor
    return round(hours * 3600)
