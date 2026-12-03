"""Geographic helpers shared by the early-warning engine."""
from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0
COMPASS_8 = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
COMPASS_16 = (
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
)


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance between two points in kilometres."""
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2.0) ** 2
    )
    return EARTH_RADIUS_KM * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the initial bearing in degrees from point one to point two."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    y = math.sin(dlon) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def to_local_xy(lat: float, lon: float, ref_lat: float, ref_lon: float) -> tuple[float, float]:
    """Project a point to kilometres east (x) and north (y) of a reference point."""
    x = math.radians(lon - ref_lon) * EARTH_RADIUS_KM * math.cos(math.radians(ref_lat))
    y = math.radians(lat - ref_lat) * EARTH_RADIUS_KM
    return x, y


def heading_of(dx: float, dy: float) -> float:
    """Return the compass heading of a vector given in east/north components."""
    return (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0


def angular_difference(first: float, second: float) -> float:
    """Return the smallest absolute difference between two bearings."""
    return abs((first - second + 180.0) % 360.0 - 180.0)


def compass8(bearing: float | None) -> str | None:
    """Return the 8-point compass label for a bearing."""
    if bearing is None:
        return None
    return COMPASS_8[int((bearing % 360.0 + 22.5) / 45.0) % 8]


def compass16(bearing: float | None) -> str | None:
    """Return the 16-point compass label for a bearing."""
    if bearing is None:
        return None
    return COMPASS_16[int((bearing % 360.0 + 11.25) / 22.5) % 16]
