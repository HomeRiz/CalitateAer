"""Estimate how a hazard moves from the times it reached different stations.

With three or more stations a plane t = a + b*x + c*y is fitted through the
onset times (x, y in km around the monitored point, t in hours from now).
The gradient (b, c) is the slowness vector: its direction is where the front
travels, its inverse length is the speed, and a is the predicted arrival time
at the monitored point. With two stations the line between them is used, and
with one station the local wind carries the hazard (advection).
"""
from __future__ import annotations

import math

from .geo import angular_difference, distance_km, bearing_deg, heading_of, to_local_xy

MIN_SPEED_KMH = 1.0
MAX_SPEED_KMH = 150.0
MIN_WIND_MPS = 0.5
ARRIVING_GRACE_HOURS = 1.0
APPROACH_CONE_DEG = 60.0


def estimate_movement(detections, poi_lat, poi_lon, now, wind=None):
    """Return a movement estimate for one hazard, or None when nothing can be said.

    detections: list of dicts with lat, lon and onset (epoch seconds).
    wind: optional dict with speed_mps and from_deg (meteorological direction)
    measured near the detections, used for the single-station fallback and as
    a cross-check of the fitted direction.
    """
    points = [
        (
            *to_local_xy(item["lat"], item["lon"], poi_lat, poi_lon),
            (item["onset"] - now) / 3600.0,
        )
        for item in detections
        if item.get("lat") is not None and item.get("lon") is not None and item.get("onset") is not None
    ]
    result = None
    if len(points) >= 3:
        result = _fit_plane(points)
    if result is None and len(points) >= 2:
        result = _fit_pair(points)
    if result is None and points:
        result = _advect(points, wind)
    if result is None:
        return None

    if wind and wind.get("speed_mps") and wind.get("from_deg") is not None and result["method"] != "wind":
        wind_heading = (wind["from_deg"] + 180.0) % 360.0
        result["wind_agreement_deg"] = round(angular_difference(result["heading_deg"], wind_heading), 1)
    return _finish(result, now)


def _finish(result, now):
    """Turn an arrival time (hours from now) into ETA fields."""
    arrival_h = result.pop("arrival_h", None)
    if arrival_h is None:
        result.update(approaching=False, eta_minutes=None, arrival_epoch=None)
    elif arrival_h >= 0:
        result.update(approaching=True, eta_minutes=int(round(arrival_h * 60)), arrival_epoch=int(now + arrival_h * 3600))
    elif arrival_h >= -ARRIVING_GRACE_HOURS:
        result.update(approaching=True, eta_minutes=0, arrival_epoch=int(now))
    else:
        result.update(approaching=False, eta_minutes=None, arrival_epoch=None, note="arrival_time_passed")
    result["speed_kmh"] = round(result["speed_kmh"], 1) if result.get("speed_kmh") is not None else None
    result["heading_deg"] = round(result["heading_deg"], 1) if result.get("heading_deg") is not None else None
    result["confidence"] = round(max(0.0, min(1.0, result.get("confidence", 0.0))), 2)
    return result


def _fit_plane(points):
    """Least-squares plane through (x, y, t); None when degenerate or implausible."""
    n = len(points)
    sx = sum(p[0] for p in points)
    sy = sum(p[1] for p in points)
    st = sum(p[2] for p in points)
    sxx = sum(p[0] * p[0] for p in points)
    syy = sum(p[1] * p[1] for p in points)
    sxy = sum(p[0] * p[1] for p in points)
    sxt = sum(p[0] * p[2] for p in points)
    syt = sum(p[1] * p[2] for p in points)
    matrix = [[n, sx, sy], [sx, sxx, sxy], [sy, sxy, syy]]
    rhs = [st, sxt, syt]
    solution = _solve3(matrix, rhs)
    if solution is None:
        return None
    a, b, c = solution
    slowness = math.hypot(b, c)
    if slowness <= 0:
        return None
    speed = 1.0 / slowness
    if not MIN_SPEED_KMH <= speed <= MAX_SPEED_KMH:
        return None
    mean_t = st / n
    ss_tot = sum((p[2] - mean_t) ** 2 for p in points)
    ss_res = sum((p[2] - (a + b * p[0] + c * p[1])) ** 2 for p in points)
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return {
        "method": "front",
        "stations_used": n,
        "speed_kmh": speed,
        "heading_deg": heading_of(b, c),
        "arrival_h": a,
        "fit_r2": round(r2, 3),
        "confidence": max(0.0, r2) * min(1.0, n / 5.0) + 0.2,
    }


def _fit_pair(points):
    """Direction and speed from the earliest and latest of the detections."""
    ordered = sorted(points, key=lambda p: p[2])
    first, last = ordered[0], ordered[-1]
    dt_h = last[2] - first[2]
    if dt_h < 0.5:
        return None
    dx, dy = last[0] - first[0], last[1] - first[1]
    length = math.hypot(dx, dy)
    if length <= 0:
        return None
    speed = length / dt_h
    if not MIN_SPEED_KMH <= speed <= MAX_SPEED_KMH:
        return None
    ux, uy = dx / length, dy / length
    along = -(last[0] * ux + last[1] * uy)
    return {
        "method": "pair",
        "stations_used": 2,
        "speed_kmh": speed,
        "heading_deg": heading_of(dx, dy),
        "arrival_h": last[2] + along / speed,
        "confidence": 0.35,
    }


def _advect(points, wind):
    """Carry the hazard from its nearest detection with the measured wind."""
    if not wind or wind.get("speed_mps") is None or wind.get("from_deg") is None:
        return None
    speed_kmh = wind["speed_mps"] * 3.6
    heading = (wind["from_deg"] + 180.0) % 360.0
    nearest = min(points, key=lambda p: math.hypot(p[0], p[1]))
    distance = math.hypot(nearest[0], nearest[1])
    if wind["speed_mps"] < MIN_WIND_MPS:
        return {
            "method": "wind",
            "stations_used": 1,
            "speed_kmh": speed_kmh,
            "heading_deg": heading,
            "arrival_h": None,
            "confidence": 0.1,
            "note": "calm_wind",
        }
    to_poi = heading_of(-nearest[0], -nearest[1])
    offset = angular_difference(heading, to_poi)
    if offset > APPROACH_CONE_DEG:
        return {
            "method": "wind",
            "stations_used": 1,
            "speed_kmh": speed_kmh,
            "heading_deg": heading,
            "arrival_h": None,
            "confidence": 0.2,
            "note": "wind_not_toward_point",
        }
    along = distance * math.cos(math.radians(offset))
    return {
        "method": "wind",
        "stations_used": 1,
        "speed_kmh": speed_kmh,
        "heading_deg": heading,
        "arrival_h": nearest[2] + along / speed_kmh,
        "confidence": 0.25 * math.cos(math.radians(offset)),
    }


def _solve3(matrix, rhs):
    """Solve a 3x3 linear system with Cramer's rule; None when singular."""
    def det(m):
        return (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
        )

    base = det(matrix)
    if abs(base) < 1e-9:
        return None
    solution = []
    for column in range(3):
        replaced = [row[:] for row in matrix]
        for row in range(3):
            replaced[row][column] = rhs[row]
        solution.append(det(replaced) / base)
    return solution


def distance_and_bearing(poi_lat, poi_lon, lat, lon):
    """Return (distance_km, bearing from the monitored point) for a location."""
    return distance_km(poi_lat, poi_lon, lat, lon), bearing_deg(poi_lat, poi_lon, lat, lon)
