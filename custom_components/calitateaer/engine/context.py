"""Read-only view of the history around one monitored point, used by detectors."""
from __future__ import annotations

import datetime as dt
import statistics
from dataclasses import dataclass

from .geo import bearing_deg, distance_km
from .history import HOUR, LOCAL_TZ, History

SEVERITY_RANK = {"watch": 1, "warning": 2}
ONSET_LOOKBACK_H = 48


@dataclass(frozen=True)
class StationView:
    """A station as seen from the monitored point."""

    id: str
    name: str
    lat: float
    lon: float
    distance_km: float
    bearing_deg: float


class Context:
    """Helpers over the history for one monitored point at one moment."""

    def __init__(self, history: History, poi_lat: float, poi_lon: float, now: int, radius_km: float, external=None):
        self.history = history
        self.poi_lat = poi_lat
        self.poi_lon = poi_lon
        self.now = int(now)
        self.radius_km = radius_km
        self.external = external or {}
        stations = []
        for station_id, meta in history.stations.items():
            if station_id not in history.hourly:
                continue
            distance = distance_km(poi_lat, poi_lon, meta["lat"], meta["lon"])
            if distance > radius_km:
                continue
            stations.append(
                StationView(
                    id=station_id,
                    name=meta.get("name") or station_id,
                    lat=meta["lat"],
                    lon=meta["lon"],
                    distance_km=round(distance, 2),
                    bearing_deg=round(bearing_deg(poi_lat, poi_lon, meta["lat"], meta["lon"]), 1),
                )
            )
        self.stations = sorted(stations, key=lambda station: station.distance_km)

    def stations_with(self, key: str, max_age_h: float = 3) -> list[StationView]:
        """Stations that have a recent value for a key."""
        return [station for station in self.stations if self.latest(station.id, key, max_age_h) is not None]

    def latest(self, station_id: str, key: str, max_age_h: float = 3) -> tuple[int, float] | None:
        """Newest (epoch, value) no older than max_age_h hours."""
        point = self.history.latest(station_id, key)
        if point is None or self.now - point[0] > max_age_h * HOUR:
            return None
        return point

    def series(self, station_id: str, key: str, hours: float) -> list[tuple[int, float]]:
        """Values of the last N hours, oldest first."""
        return self.history.series(station_id, key, since=int(self.now - hours * HOUR))

    def window_sum(self, station_id: str, key: str, hours: float) -> float | None:
        """Sum of the last N hours, or None without data."""
        points = self.series(station_id, key, hours)
        return round(sum(value for _, value in points), 2) if points else None

    def window_max(self, station_id: str, key: str, hours: float) -> float | None:
        """Maximum of the last N hours, or None without data."""
        points = self.series(station_id, key, hours)
        return max(value for _, value in points) if points else None

    def window_mean(self, station_id: str, key: str, hours: float) -> float | None:
        """Mean of the last N hours, or None without data."""
        points = self.series(station_id, key, hours)
        return sum(value for _, value in points) / len(points) if points else None

    def change(self, station_id: str, key: str, hours: float) -> float | None:
        """Latest value minus the value about N hours earlier (within one hour)."""
        latest = self.latest(station_id, key)
        if latest is None:
            return None
        target = latest[0] - hours * HOUR
        earlier = [
            point for point in self.history.series(station_id, key)
            if abs(point[0] - target) <= HOUR
        ]
        if not earlier:
            return None
        closest = min(earlier, key=lambda point: abs(point[0] - target))
        return latest[1] - closest[1]

    def median(self, station_id: str, key: str, days: float = 7) -> float | None:
        """Median of the last N days of hourly values (station baseline)."""
        points = self.series(station_id, key, days * 24)
        if len(points) < 12:
            return None
        return statistics.median(value for _, value in points)

    def onset(self, station_id: str, key: str, threshold: float, hours: float = 12) -> int | None:
        """Time the current episode first reached the threshold.

        Walks back from the newest value while it stays at or above the
        threshold, up to 48 hours, and returns the first hour of that run.
        The result stays fixed while the episode lasts, so it does not slide
        with the window. None when the newest value is below the threshold,
        the run is older than the window, or its start is not in the history.
        """
        points = self.history.series(station_id, key, since=int(self.now - ONSET_LOOKBACK_H * HOUR))
        if not points or points[-1][1] < threshold:
            return None
        start = None
        newer = None
        for epoch, value in reversed(points):
            if value < threshold or (newer is not None and newer - epoch > 1.5 * HOUR):
                break
            start = epoch
            newer = epoch
        if start is None or start == points[0][0] or self.now - start > hours * HOUR:
            return None
        return start

    def stuck(self, station_id: str, key: str, hours: float = 6) -> bool:
        """True when a non-zero value repeats unchanged for N hours."""
        points = self.series(station_id, key, hours)
        if len(points) < max(4, int(hours) - 1):
            return False
        values = {round(value, 4) for _, value in points}
        return len(values) == 1 and next(iter(values)) != 0

    def wind_near(self, station_id: str | None = None) -> dict | None:
        """Latest wind at a station, or at the nearest station that has wind."""
        candidates = self.stations
        if station_id is not None:
            first = [station for station in self.stations if station.id == station_id]
            candidates = first + sorted(
                [station for station in self.stations if station.id != station_id],
                key=lambda station: _gap(station, first[0]) if first else station.distance_km,
            )
        for station in candidates:
            speed = self.latest(station.id, "wind_speed")
            direction = self.latest(station.id, "wind_dir")
            if speed is not None and direction is not None:
                return {"speed_mps": speed[1], "from_deg": direction[1] % 360.0, "station": station.name}
        return None

    def days(self, station_id: str, last: int | None = None) -> list[tuple[str, dict]]:
        """Daily aggregates (rain_sum, temp_max, temp_min, rh_mean, rh_min, wind_max)."""
        return self.history.days(station_id, last)

    def local_time(self) -> dt.datetime:
        """Current local time in Romania."""
        return dt.datetime.fromtimestamp(self.now, LOCAL_TZ)

    def history_days(self) -> float:
        """Days of history collected so far."""
        return self.history.history_days(self.now)


def _gap(station: StationView, other: StationView) -> float:
    """Distance between two stations in kilometres."""
    return distance_km(station.lat, station.lon, other.lat, other.lon)


def hazard(
    category: str,
    kind: str,
    key: str,
    severity: str,
    value: float | None,
    unit: str | None,
    threshold: float | None,
    stations: list[tuple[StationView, float, int]],
    onsets: list[tuple[StationView, int]] | None = None,
    details: dict | None = None,
) -> dict:
    """Build one hazard record in the shape the engine and sensors expect."""
    return {
        "id": f"{kind}:{key}",
        "category": category,
        "kind": kind,
        "key": key,
        "severity": severity,
        "value": None if value is None else round(float(value), 3),
        "unit": unit,
        "threshold": threshold,
        "stations": [
            {
                "id": station.id,
                "name": station.name,
                "distance_km": station.distance_km,
                "bearing_deg": station.bearing_deg,
                "value": None if station_value is None else round(float(station_value), 3),
                "time": epoch,
            }
            for station, station_value, epoch in stations
        ],
        "onsets": [
            {"id": station.id, "lat": station.lat, "lon": station.lon, "onset": epoch}
            for station, epoch in (onsets or [])
            if epoch is not None
        ],
        "details": details or {},
    }
