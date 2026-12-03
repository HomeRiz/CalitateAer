"""Local history of station readings, kept beyond the API's 7-day window.

Hourly values are kept for a short window (tracking, trends, rain sums).
Daily aggregates are kept for a long window (drought, heat waves).
Everything is plain JSON so Home Assistant's Store can persist it.
"""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from ..national import classify_parameter, normalize

LOCAL_TZ = ZoneInfo("Europe/Bucharest")
HOUR = 3600
HOURLY_RETENTION_HOURS = 24 * 10
DAILY_RETENTION_DAYS = 400

_EXTRA_KEYS = {
    "toluen": "toluene",
    "toluene": "toluene",
    "etilbenzen": "ethylbenzene",
    "ethylbenzene": "ethylbenzene",
    "o xilen": "xylene",
    "m xilen": "xylene",
    "p xilen": "xylene",
    "o xylene": "xylene",
    "m xylene": "xylene",
    "p xylene": "xylene",
}


def reading_key(parameter: str | None) -> str | None:
    """Map an RNMCA parameter label to an engine key."""
    key = classify_parameter(parameter)
    if key:
        return key
    return _EXTRA_KEYS.get(normalize(parameter))


MG_KEYS = {"co"}


def to_engine_unit(key: str, value: float, unit) -> float:
    """Convert concentrations so CO is in mg/m³ and other gases in µg/m³."""
    text = normalize(unit)
    is_mg = text.startswith("mg")
    is_ug = text.startswith(("µg", "μg", "ug"))
    if key in MG_KEYS and is_ug:
        return value / 1000.0
    if key not in MG_KEYS and is_mg:
        return value * 1000.0
    return value


def parse_time(value) -> int | None:
    """Return epoch seconds for an API dateTime string, or None."""
    if not value:
        return None
    try:
        moment = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    return int(moment.timestamp())


def local_day(epoch: int) -> str:
    """Return the local calendar day an hourly value belongs to.

    API timestamps mark the end of the measured hour, so one second is
    subtracted before converting.
    """
    return dt.datetime.fromtimestamp(epoch - 1, LOCAL_TZ).date().isoformat()


class History:
    """Hourly and daily readings per station."""

    def __init__(self, data: dict | None = None) -> None:
        data = data or {}
        self.stations: dict[str, dict] = data.get("stations", {})
        self.hourly: dict[str, dict[str, dict[str, float]]] = data.get("hourly", {})
        self.daily: dict[str, dict[str, dict[str, float]]] = data.get("daily", {})
        self.first_seen: int | None = data.get("first_seen")

    def to_dict(self) -> dict:
        """Return a JSON-serialisable snapshot."""
        return {
            "version": 1,
            "first_seen": self.first_seen,
            "stations": self.stations,
            "hourly": self.hourly,
            "daily": self.daily,
        }

    def set_station(self, station_id, name, lat, lon, code=None) -> None:
        """Record or refresh station metadata."""
        if lat is None or lon is None:
            return
        self.stations[str(station_id)] = {
            "name": name or code or str(station_id),
            "code": code,
            "lat": float(lat),
            "lon": float(lon),
        }

    def add(self, station_id, key: str, epoch: int, value: float) -> None:
        """Store one hourly value."""
        series = self.hourly.setdefault(str(station_id), {}).setdefault(key, {})
        series[str(int(epoch))] = float(value)
        if self.first_seen is None or epoch < self.first_seen:
            self.first_seen = int(epoch)

    def ingest_location(self, station_id, location_data: dict) -> int:
        """Store every valid reading of one API location payload.

        Moving-average series are skipped so each key holds plain hourly values.
        Returns the number of values stored.
        """
        stored = 0
        touched_days: set[str] = set()
        for group in (location_data or {}).get("locationDataForTimestamps") or []:
            epoch = parse_time(group.get("dateTime"))
            if epoch is None:
                continue
            for item in group.get("measurementValuesData") or []:
                if not item.get("valid", True):
                    continue
                if "mobil" in normalize(item.get("measurementValueName")):
                    continue
                key = reading_key(item.get("parameter"))
                if key is None:
                    continue
                try:
                    value = float(item.get("usedValue", item.get("value")))
                except (TypeError, ValueError):
                    continue
                value = to_engine_unit(key, value, item.get("measurementUnit"))
                self.add(station_id, key, epoch, value)
                touched_days.add(local_day(epoch))
                stored += 1
        for day in touched_days:
            self._aggregate_day(str(station_id), day)
        return stored

    def series(self, station_id, key: str, since: int | None = None) -> list[tuple[int, float]]:
        """Return (epoch, value) pairs in time order, optionally from a start time."""
        raw = self.hourly.get(str(station_id), {}).get(key, {})
        points = sorted((int(epoch), value) for epoch, value in raw.items())
        if since is not None:
            points = [point for point in points if point[0] >= since]
        return points

    def latest(self, station_id, key: str) -> tuple[int, float] | None:
        """Return the newest (epoch, value) pair for a station key."""
        points = self.series(station_id, key)
        return points[-1] if points else None

    def days(self, station_id, last: int | None = None) -> list[tuple[str, dict]]:
        """Return (day, aggregates) pairs in date order."""
        items = sorted(self.daily.get(str(station_id), {}).items())
        return items[-last:] if last else items

    def history_days(self, now: int) -> float:
        """Return how many days of history have been collected."""
        if self.first_seen is None:
            return 0.0
        return max(0.0, (now - self.first_seen) / 86400.0)

    def prune(self, now: int) -> None:
        """Drop hourly values and daily aggregates past their retention."""
        hourly_cutoff = now - HOURLY_RETENTION_HOURS * HOUR
        for station in self.hourly.values():
            for key in list(station):
                station[key] = {
                    epoch: value for epoch, value in station[key].items() if int(epoch) >= hourly_cutoff
                }
                if not station[key]:
                    del station[key]
        day_cutoff = (
            dt.datetime.fromtimestamp(now, LOCAL_TZ).date() - dt.timedelta(days=DAILY_RETENTION_DAYS)
        ).isoformat()
        for station in self.daily.values():
            for day in [day for day in station if day < day_cutoff]:
                del station[day]

    def _aggregate_day(self, station_id: str, day: str) -> None:
        """Recompute the daily aggregates of one station day from hourly values."""
        hourly = self.hourly.get(station_id, {})
        values: dict[str, list[float]] = {}
        for key in ("rain", "temp", "humidity", "wind_speed"):
            values[key] = [
                value for epoch, value in hourly.get(key, {}).items() if local_day(int(epoch)) == day
            ]
        summary: dict[str, float] = {}
        if values["rain"]:
            summary["rain_sum"] = round(sum(values["rain"]), 2)
            summary["rain_hours"] = len(values["rain"])
        if values["temp"]:
            summary["temp_max"] = round(max(values["temp"]), 2)
            summary["temp_min"] = round(min(values["temp"]), 2)
            summary["temp_hours"] = len(values["temp"])
        if values["humidity"]:
            summary["rh_mean"] = round(sum(values["humidity"]) / len(values["humidity"]), 1)
            summary["rh_min"] = round(min(values["humidity"]), 1)
        if values["wind_speed"]:
            summary["wind_max"] = round(max(values["wind_speed"]), 2)
        if summary:
            self.daily.setdefault(station_id, {})[day] = summary
