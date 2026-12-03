"""Local history of station readings, kept beyond the API's 7-day window.

Hourly values are kept for a short window (tracking, trends, rain sums).
Daily aggregates are kept for a long window (drought, heat waves).
Everything is plain JSON so Home Assistant's Store can persist it.
"""
from __future__ import annotations

import bisect
import datetime as dt
from zoneinfo import ZoneInfo

from ..national import classify_parameter, normalize

LOCAL_TZ = ZoneInfo("Europe/Bucharest")
HOUR = 3600
HOURLY_RETENTION_HOURS = 24 * 8
SKIPPED_KEYS = {"no", "nox"}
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
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = value / 1000.0 if value > 1e11 else float(value)
        return int(seconds)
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
        self.hourly: dict[str, dict[str, dict[str, float]]] = _unpack_hourly(data.get("hourly", {}))
        self.daily: dict[str, dict[str, dict[str, float]]] = data.get("daily", {})
        self.first_seen: int | None = data.get("first_seen")
        self._sorted: dict[tuple[str, str], list[tuple[int, float]]] = {}

    def to_dict(self) -> dict:
        """Return a JSON-serialisable snapshot."""
        return {
            "version": 2,
            "first_seen": self.first_seen,
            "stations": self.stations,
            "hourly": _pack_hourly(self.hourly),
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
        self._sorted.pop((str(station_id), key), None)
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
                if key is None or key in SKIPPED_KEYS:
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
        cache_key = (str(station_id), key)
        points = self._sorted.get(cache_key)
        if points is None:
            raw = self.hourly.get(str(station_id), {}).get(key, {})
            points = sorted((int(epoch), value) for epoch, value in raw.items())
            self._sorted[cache_key] = points
        if since is None:
            return list(points)
        start = bisect.bisect_left(points, (int(since), float("-inf")))
        return points[start:]

    def newest(self) -> int | None:
        """Epoch of the newest stored reading across all stations."""
        newest = None
        for station in self.hourly.values():
            for series in station.values():
                if series:
                    top = max(int(epoch) for epoch in series)
                    newest = top if newest is None or top > newest else newest
        return newest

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
        self._sorted.clear()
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


def _pack_hourly(hourly: dict) -> dict:
    """Store each series as a start hour and a list of values, None for gaps."""
    packed = {}
    for station_id, series_by_key in hourly.items():
        station = {}
        for key, series in series_by_key.items():
            if not series:
                continue
            epochs = sorted(int(epoch) for epoch in series)
            start = epochs[0]
            values = [None] * ((epochs[-1] - start) // HOUR + 1)
            for epoch in epochs:
                values[(epoch - start) // HOUR] = round(series[str(epoch)], 3)
            station[key] = {"t": start, "v": values}
        if station:
            packed[station_id] = station
    return packed


def _unpack_hourly(stored: dict) -> dict:
    """Read packed series, and the older epoch-keyed format."""
    hourly = {}
    for station_id, series_by_key in stored.items():
        station = {}
        for key, series in series_by_key.items():
            if isinstance(series, dict) and "t" in series and "v" in series:
                station[key] = {
                    str(series["t"] + index * HOUR): value
                    for index, value in enumerate(series["v"])
                    if value is not None
                }
            else:
                station[key] = dict(series)
        hourly[station_id] = station
    return hourly
