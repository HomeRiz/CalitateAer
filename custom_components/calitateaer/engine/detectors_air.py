"""Air quality detectors: pollutant levels, smoke, dust, ozone episodes and stagnation.

Every detector takes a Context and returns hazard records built with hazard().
Missing data never raises; a station without a fresh reading is simply skipped.
"""
from __future__ import annotations

import itertools
import math

from .context import SEVERITY_RANK, Context, StationView, hazard
from .geo import distance_km
from .thresholds import (
    AIR,
    ANOMALY_FACTOR,
    ANOMALY_MIN_FRACTION,
    DUST,
    LOCAL_RADIUS_KM,
    OZONE_SETUP,
    REGIONAL_MIN_SPREAD_KM,
    REGIONAL_MIN_STATIONS,
    SMOKE,
    STAGNATION,
)

DAILY_KEYS = ("pm10", "pm25")
DAILY_WINDOW_H = 24
DAILY_MIN_POINTS = 18
ONSET_WINDOW_H = 12
STAGNATION_POLLUTANTS = ("pm10", "no2")
STAGNATION_LEVEL = 0.6
STAGNATION_RISE_H = 3


def detect_pollutants(ctx: Context) -> list[dict]:
    """One hazard per pollutant with stations above a watch or warning level, anomalous, or over its daily mean."""
    hazards = []
    for key, limits in AIR.items():
        flagged = [
            flag
            for flag in (_flag_station(ctx, station, key, limits) for station in ctx.stations)
            if flag is not None
        ]
        if flagged:
            hazards.append(_pollutant_hazard(ctx, key, limits, flagged))
    return hazards


def _flag_station(ctx: Context, station: StationView, key: str, limits: dict) -> dict | None:
    """Return the flag record of one station for one pollutant, or None when it is not flagged."""
    latest = ctx.latest(station.id, key)
    if latest is None or ctx.stuck(station.id, key):
        return None
    epoch, value = latest
    severity = None
    if value >= limits["warning"]:
        severity = "warning"
    elif value >= limits["watch"]:
        severity = "watch"
    anomaly = _is_anomaly(ctx, station.id, key, value, limits)
    daily = key in DAILY_KEYS and _daily_exceeded(ctx, station.id, key, limits)
    if severity is None and (anomaly or daily):
        severity = "watch"
    if severity is None:
        return None
    return {
        "station": station,
        "value": value,
        "epoch": epoch,
        "severity": severity,
        "anomaly": anomaly,
        "anomaly_only": anomaly and value < limits["watch"],
    }


def _is_anomaly(ctx: Context, station_id: str, key: str, value: float, limits: dict) -> bool:
    """True when the value is far above the station's own 7-day median."""
    baseline = ctx.median(station_id, key, 7)
    if not baseline or baseline <= 0:
        return False
    level = ANOMALY_FACTOR * baseline
    if value < level or value < ANOMALY_MIN_FRACTION * limits["watch"]:
        return False
    recent = ctx.series(station_id, key, 2.5)
    return len(recent) >= 2 and recent[-2][1] >= level


def _daily_exceeded(ctx: Context, station_id: str, key: str, limits: dict) -> bool:
    """True when the last 24 hours have enough points and their mean is above the daily guideline."""
    if len(ctx.series(station_id, key, DAILY_WINDOW_H)) < DAILY_MIN_POINTS:
        return False
    mean = ctx.window_mean(station_id, key, DAILY_WINDOW_H)
    return mean is not None and mean > limits["daily"]


def _pollutant_hazard(ctx: Context, key: str, limits: dict, flagged: list[dict]) -> dict:
    """Group the flagged stations of one pollutant into a single hazard."""
    severity = max((flag["severity"] for flag in flagged), key=SEVERITY_RANK.__getitem__)
    peak = max(flag["value"] for flag in flagged)
    alert_exceeded = peak >= limits.get("alert", math.inf)
    if alert_exceeded:
        severity = "warning"
    threshold = limits["warning"] if severity == "warning" else limits["watch"]
    stations = [flag["station"] for flag in flagged]
    onsets = [
        (
            flag["station"],
            ctx.onset(flag["station"].id, key, _onset_threshold(limits, flag), ONSET_WINDOW_H),
        )
        for flag in flagged
    ]
    return hazard(
        "air",
        "pollution",
        key,
        severity,
        peak,
        limits["unit"],
        threshold,
        [(flag["station"], flag["value"], flag["epoch"]) for flag in flagged],
        onsets,
        {
            "scope": _scope(stations),
            "anomaly_stations": [flag["station"].name for flag in flagged if flag["anomaly"]],
            "alert_threshold_exceeded": alert_exceeded,
            "source": limits["source"],
        },
    )


def _onset_threshold(limits: dict, flag: dict) -> float:
    """Level whose first crossing marks the onset: lower for anomaly-only stations."""
    if flag["anomaly_only"]:
        return ANOMALY_MIN_FRACTION * limits["watch"]
    return limits["watch"]


def _scope(stations: list[StationView]) -> str:
    """Regional when spread over several stations, local when close together, otherwise multi-station."""
    spread = _max_spread_km(stations)
    if len(stations) >= REGIONAL_MIN_STATIONS and spread >= REGIONAL_MIN_SPREAD_KM:
        return "regional"
    if len(stations) == 1 or spread <= LOCAL_RADIUS_KM:
        return "local"
    return "multi_station"


def _max_spread_km(stations: list[StationView]) -> float:
    """Largest distance between any two of the stations, in kilometres."""
    return max(
        (distance_km(first.lat, first.lon, second.lat, second.lon) for first, second in itertools.combinations(stations, 2)),
        default=0.0,
    )


def detect_ozone_setup(ctx: Context) -> list[dict]:
    """Ozone episode: strong sunshine, hot air and high ozone at the same station."""
    stations = []
    for station in ctx.stations:
        solar = ctx.latest(station.id, "solar")
        temp = ctx.latest(station.id, "temp")
        o3 = ctx.latest(station.id, "o3")
        if solar is None or temp is None or o3 is None:
            continue
        if solar[1] >= OZONE_SETUP["solar_wm2"] and temp[1] >= OZONE_SETUP["temp_c"] and o3[1] >= OZONE_SETUP["o3"]:
            stations.append((station, o3[1], o3[0]))
    if not stations:
        return []
    onsets = [(station, ctx.onset(station.id, "o3", OZONE_SETUP["o3"])) for station, _, _ in stations]
    return [
        hazard(
            "air",
            "ozone_episode",
            "o3",
            "watch",
            max(value for _, value, _ in stations),
            AIR["o3"]["unit"],
            OZONE_SETUP["o3"],
            stations,
            onsets,
        )
    ]


def detect_smoke_or_dust(ctx: Context) -> list[dict]:
    """Smoke from fine particles dominating the PM mix, and regional dust dominated by coarse particles."""
    smoke_rows = []
    dust_rows = []
    for station in ctx.stations:
        pm25 = ctx.latest(station.id, "pm25")
        pm10 = ctx.latest(station.id, "pm10")
        if pm25 is None or pm10 is None or pm10[1] <= 0:
            continue
        ratio = pm25[1] / pm10[1]
        if pm25[1] >= SMOKE["pm25_min"] and ratio >= SMOKE["ratio_min"]:
            smoke_rows.append((station, pm25, pm10))
        elif pm10[1] >= DUST["pm10_min"] and ratio <= DUST["ratio_max"]:
            dust_rows.append((station, pm25, pm10))
    hazards = []
    if smoke_rows:
        hazards.append(_smoke_hazard(ctx, smoke_rows))
    if len(dust_rows) >= DUST["stations_min"]:
        hazards.append(_dust_hazard(ctx, dust_rows))
    return hazards


def _ratio_details(rows: list[tuple]) -> dict:
    """Per-station PM2.5 to PM10 ratio for the qualifying stations."""
    return {
        "ratio": [
            {"station": station.name, "value": round(pm25[1] / pm10[1], 2)}
            for station, pm25, pm10 in rows
        ]
    }


def _smoke_hazard(ctx: Context, rows: list[tuple]) -> dict:
    """Smoke hazard for stations with high fine-particle levels relative to PM10."""
    peak = max(pm25[1] for _, pm25, _ in rows)
    severity = "warning" if peak >= 2 * SMOKE["pm25_min"] else "watch"
    details = _ratio_details(rows)
    co_readings = []
    for station, _, _ in rows:
        co = ctx.latest(station.id, "co")
        if co is not None:
            co_readings.append({"station": station.name, "value": co[1]})
    if co_readings:
        details["co"] = co_readings
    return hazard(
        "air",
        "smoke",
        "pm25",
        severity,
        peak,
        AIR["pm25"]["unit"],
        SMOKE["pm25_min"],
        [(station, pm25[1], pm25[0]) for station, pm25, _ in rows],
        [(station, ctx.onset(station.id, "pm25", SMOKE["pm25_min"])) for station, _, _ in rows],
        details,
    )


def _dust_hazard(ctx: Context, rows: list[tuple]) -> dict:
    """Regional dust hazard for several stations with coarse-dominated PM10."""
    peak = max(pm10[1] for _, _, pm10 in rows)
    severity = "warning" if peak >= AIR["pm10"]["warning"] else "watch"
    return hazard(
        "air",
        "dust",
        "pm10",
        severity,
        peak,
        AIR["pm10"]["unit"],
        DUST["pm10_min"],
        [(station, pm10[1], pm10[0]) for station, _, pm10 in rows],
        [(station, ctx.onset(station.id, "pm10", DUST["pm10_min"])) for station, _, _ in rows],
        _ratio_details([(station, pm25, pm10) for station, pm25, pm10 in rows]),
    )


def detect_stagnation(ctx: Context) -> list[dict]:
    """Night-time calm air where pollutants are building up, a sign of a surface inversion."""
    hour = ctx.local_time().hour
    if not (hour >= STAGNATION["night_start"] or hour < STAGNATION["night_end"]):
        return []
    stations = []
    for station in ctx.stations:
        wind = ctx.latest(station.id, "wind_speed")
        if wind is None or wind[1] >= STAGNATION["wind_mps"]:
            continue
        trapped = _building_pollutant(ctx, station.id)
        if trapped is not None:
            stations.append((station, trapped[1], trapped[0]))
    if not stations:
        return []
    return [
        hazard(
            "air",
            "stagnation",
            "inversion",
            "watch",
            max(value for _, value, _ in stations),
            AIR["pm10"]["unit"],
            None,
            stations,
            None,
            {"stations": len(stations)},
        )
    ]


def _building_pollutant(ctx: Context, station_id: str) -> tuple[int, float] | None:
    """Latest (epoch, value) of a pollutant that is rising and already at a meaningful level."""
    candidates = []
    for key in STAGNATION_POLLUTANTS:
        latest = ctx.latest(station_id, key)
        if latest is None:
            continue
        rise = ctx.change(station_id, key, STAGNATION_RISE_H) or 0
        if rise > 0 and latest[1] >= STAGNATION_LEVEL * AIR[key]["watch"]:
            candidates.append(latest)
    return max(candidates, key=lambda point: point[1], default=None)


ALL_AIR_DETECTORS = [detect_pollutants, detect_ozone_setup, detect_smoke_or_dust, detect_stagnation]
