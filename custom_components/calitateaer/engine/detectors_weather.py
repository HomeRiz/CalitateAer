"""Weather detectors: rain, storms, heat, cold, fog, drought and station health.

Each detector reads a Context and returns hazard records built with hazard().
Missing data never raises: a detector without the data it needs returns [].
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .context import SEVERITY_RANK, Context, StationView, hazard
from .history import HOUR
from .thresholds import COLD, DROUGHT, FOG, HEAT, RAIN, STATION, STORM, WET_GROUND

RAIN_NOW_HOURS = 2
COMPLETE_DAY_HOURS = 18
ONSET_HOURS = 12
APPROACH_H1_MM = 5.0
FREEZING_RAIN_MM = 0.1
BLACK_ICE_RAIN_6H_MM = 0.5
STUCK_KEYS = ("temp", "wind_speed", "pm10", "no2")



@dataclass(frozen=True)
class _Flag:
    """One station that reached a watch or warning level."""

    station: StationView
    severity: str
    value: float | None
    limit: float | None
    epoch: int
    details: dict = field(default_factory=dict)


def _grade(value: float | None, watch: float, warning: float) -> tuple[str, float] | None:
    """Severity and the limit reached when a value is at or above a threshold."""
    if value is None:
        return None
    if value >= warning:
        return "warning", warning
    if value >= watch:
        return "watch", watch
    return None


def _grade_below(value: float | None, watch: float, warning: float) -> tuple[str, float] | None:
    """Severity and the limit reached when a value is at or below a threshold."""
    if value is None:
        return None
    if value <= warning:
        return "warning", warning
    if value <= watch:
        return "watch", watch
    return None


def _hazard(
    flags: list[_Flag],
    *,
    category: str,
    kind: str,
    key: str,
    unit: str | None,
    worst: Callable = max,
    onsets: list | None = None,
    details: dict | None = None,
) -> dict:
    """Build one hazard from flagged stations: highest severity, worst value and its limit."""
    severity = max((flag.severity for flag in flags), key=SEVERITY_RANK.__getitem__)
    valued = [flag for flag in flags if flag.value is not None]
    at_severity = [flag for flag in valued if flag.severity == severity]
    candidates = at_severity or valued
    top = worst(candidates, key=lambda flag: flag.value) if candidates else None
    per_station = {flag.station.id: {"name": flag.station.name, **flag.details} for flag in flags}
    return hazard(
        category,
        kind,
        key,
        severity,
        top.value if top else None,
        unit,
        top.limit if top else None,
        [(flag.station, flag.value, flag.epoch) for flag in flags],
        onsets,
        {"stations": per_station, **(details or {})},
    )


def _rain_level(
    h1: float | None, s3: float | None, s24: float | None
) -> tuple[str, float, float] | None:
    """Worst (severity, value, limit) over the 1 h, 3 h and 24 h rain windows."""
    windows = (
        (h1, RAIN["hour_watch"], RAIN["hour_warning"]),
        (s3, RAIN["three_h_watch"], RAIN["three_h_warning"]),
        (s24, RAIN["day_watch"], RAIN["day_warning"]),
    )
    best = None
    for value, watch, warning in windows:
        grade = _grade(value, watch, warning)
        if grade and (best is None or SEVERITY_RANK[grade[0]] > SEVERITY_RANK[best[0]]):
            best = (grade[0], value, grade[1])
    return best


def _rain_run(ctx: Context, station_id: str) -> int:
    """Consecutive most recent hours with rain at or above the onset amount."""
    run = 0
    newer = None
    for epoch, value in reversed(ctx.series(station_id, "rain", 24)):
        if value < RAIN["onset_mm"] or (newer is not None and newer - epoch > 1.5 * HOUR):
            break
        run += 1
        newer = epoch
    return run


def _rain_character(ctx: Context, station_id: str, h1: float | None) -> str:
    """Classify the current rain as flash, prolonged or showers."""
    run = _rain_run(ctx, station_id)
    if h1 is not None and h1 >= RAIN["hour_watch"] and run <= RAIN["flash_hours_max"]:
        return "flash"
    if run >= RAIN["prolonged_hours_min"]:
        return "prolonged"
    return "showers"


def _rain_flags(ctx: Context) -> list[_Flag]:
    """Stations whose rain reaches a heavy rain watch or warning, nearest first."""
    flags = []
    for station in ctx.stations:
        latest = ctx.latest(station.id, "rain", RAIN_NOW_HOURS)
        h1 = latest[1] if latest else None
        s3 = ctx.window_sum(station.id, "rain", 3)
        s24 = ctx.window_sum(station.id, "rain", 24)
        level = _rain_level(h1, s3, s24)
        if level is None:
            continue
        severity, value, limit = level
        epoch = latest[0] if latest else ctx.now
        details = {
            "h1": h1,
            "s3": s3,
            "s24": s24,
            "character": _rain_character(ctx, station.id, h1),
        }
        flags.append(_Flag(station, severity, value, limit, epoch, details))
    return flags


def _raining_now(ctx: Context) -> list[StationView]:
    """Stations with any rain at or above the onset amount in the last two hours."""
    return [
        station
        for station in ctx.stations
        if any(value >= RAIN["onset_mm"] for _, value in ctx.series(station.id, "rain", RAIN_NOW_HOURS))
    ]


def _rain_onsets(ctx: Context, stations: list[StationView]) -> list[tuple[StationView, int | None]]:
    """Time each station's rain first reached the onset amount."""
    return [
        (station, ctx.onset(station.id, "rain", RAIN["onset_mm"], ONSET_HOURS))
        for station in stations
    ]


def detect_heavy_rain(ctx: Context) -> list[dict]:
    """Heavy rain watches and warnings, with the rain onsets of every raining station."""
    flags = _rain_flags(ctx)
    if not flags:
        return []
    raining = _raining_now(ctx)
    return [
        _hazard(
            flags,
            category="rain",
            kind="heavy_rain",
            key="rain",
            unit="mm",
            onsets=_rain_onsets(ctx, raining),
            details={"raining_stations": len(raining), "source": RAIN["source"]},
        )
    ]


def detect_rain_approaching(ctx: Context) -> list[dict]:
    """Rain area from two or more raining stations when no heavy rain is flagged."""
    raining = _raining_now(ctx)
    if len(raining) < 2 or _rain_flags(ctx):
        return []
    flags = []
    for station in raining:
        latest = ctx.latest(station.id, "rain", RAIN_NOW_HOURS)
        h1 = latest[1] if latest else 0.0
        epoch = latest[0] if latest else ctx.now
        flags.append(_Flag(station, "watch", h1, APPROACH_H1_MM, epoch))
    if max(flag.value for flag in flags) < APPROACH_H1_MM:
        return []
    return [
        _hazard(
            flags,
            category="rain",
            kind="rain_area",
            key="rain",
            unit="mm",
            onsets=_rain_onsets(ctx, raining),
            details={"raining_stations": len(raining)},
        )
    ]


def _rain_7d(ctx: Context, station_id: str) -> float | None:
    """Rain summed over the last seven daily aggregates, or None without data."""
    values = [row["rain_sum"] for _, row in ctx.days(station_id, 7) if "rain_sum" in row]
    return round(sum(values), 2) if values else None


def detect_wet_ground(ctx: Context) -> list[dict]:
    """Stations whose seven-day rain saturates the ground."""
    flags = []
    for station in ctx.stations:
        total = _rain_7d(ctx, station.id)
        grade = _grade(total, WET_GROUND["week_watch"], WET_GROUND["week_warning"])
        if grade:
            flags.append(_Flag(station, grade[0], total, grade[1], ctx.now, {"rain_7d": total}))
    if not flags:
        return []
    return [
        _hazard(
            flags,
            category="rain",
            kind="wet_ground",
            key="rain_7d",
            unit="mm",
            details={"source": WET_GROUND["source"]},
        )
    ]


def detect_flood_risk(ctx: Context) -> list[dict]:
    """Warning where wet ground and heavy rain are flagged at the same station."""
    heavy_hazards = detect_heavy_rain(ctx)
    wet_hazards = detect_wet_ground(ctx)
    if not heavy_hazards or not wet_hazards:
        return []
    wet_ids = {item["id"] for item in wet_hazards[0]["stations"]}
    by_id = {station.id: station for station in ctx.stations}
    shared = [item for item in heavy_hazards[0]["stations"] if item["id"] in wet_ids]
    if not shared:
        return []
    flags = [
        _Flag(by_id[item["id"]], "warning", item["value"], None, item["time"])
        for item in shared
    ]
    return [
        _hazard(
            flags,
            category="rain",
            kind="flood_risk",
            key="rain",
            unit="mm",
            details={"flood_risk": True},
        )
    ]


def _pressure_flags(ctx: Context) -> list[_Flag]:
    """Stations whose pressure fell fast over three hours."""
    flags = []
    for station in ctx.stations:
        change = ctx.change(station.id, "pressure", 3)
        latest = ctx.latest(station.id, "pressure")
        if change is None or latest is None:
            continue
        drop = -change
        grade = _grade(drop, STORM["pressure_drop_3h_watch"], STORM["pressure_drop_3h_warning"])
        if grade:
            flags.append(_Flag(station, grade[0], round(drop, 2), grade[1], latest[0]))
    return flags


def _wind_flags(ctx: Context) -> list[_Flag]:
    """Stations whose latest wind speed is strong."""
    flags = []
    for station in ctx.stations:
        latest = ctx.latest(station.id, "wind_speed")
        if latest is None:
            continue
        grade = _grade(latest[1], STORM["wind_watch_mps"], STORM["wind_warning_mps"])
        if grade:
            flags.append(_Flag(station, grade[0], latest[1], grade[1], latest[0]))
    return flags


def detect_storm(ctx: Context) -> list[dict]:
    """Pressure drops and strong winds."""
    hazards = []
    pressure = _pressure_flags(ctx)
    if pressure:
        hazards.append(
            _hazard(
                pressure,
                category="storm",
                kind="pressure_drop",
                key="pressure",
                unit="hPa",
                onsets=[(flag.station, flag.epoch) for flag in pressure],
            )
        )
    wind = _wind_flags(ctx)
    if wind:
        hazards.append(
            _hazard(
                wind,
                category="storm",
                kind="strong_wind",
                key="wind_speed",
                unit="m/s",
                onsets=[
                    (
                        flag.station,
                        ctx.onset(flag.station.id, "wind_speed", STORM["wind_watch_mps"], ONSET_HOURS),
                    )
                    for flag in wind
                ],
            )
        )
    return hazards


def _itu(temp_c: float, humidity: float) -> float:
    """Temperature-humidity index from Celsius and relative humidity in percent."""
    fahrenheit = temp_c * 1.8 + 32
    return fahrenheit - (0.55 - 0.0055 * humidity) * (fahrenheit - 58)


def _heatwave_days(ctx: Context, station_id: str) -> int:
    """Consecutive most recent days with a maximum at or above the heatwave limit."""
    count = 0
    today = ctx.local_time().date().isoformat()
    for day, row in reversed(ctx.days(station_id)):
        temp_max = row.get("temp_max")
        if temp_max is None or temp_max < HEAT["tmax_warning"]:
            if day == today:
                continue
            break
        count += 1
    return count


def _tropical_night(ctx: Context, station_id: str) -> bool:
    """True when the minimum over the last 12 hours stays at or above the tropical limit."""
    temps = [value for _, value in ctx.series(station_id, "temp", 12)]
    return bool(temps) and min(temps) >= HEAT["tropical_night"]


def _heat_flags(ctx: Context) -> list[_Flag]:
    """Stations with hot days, high ITU or a heatwave."""
    flags = []
    for station in ctx.stations:
        tmax = ctx.window_max(station.id, "temp", 24)
        temp = ctx.latest(station.id, "temp")
        humidity = ctx.latest(station.id, "humidity")
        itu = _itu(temp[1], humidity[1]) if temp is not None and humidity is not None else None
        tmax_grade = _grade(tmax, HEAT["tmax_watch"], HEAT["tmax_warning"])
        itu_grade = _grade(itu, HEAT["itu_watch"], HEAT["itu_warning"])
        waves = _heatwave_days(ctx, station.id)
        grades = [grade for grade in (tmax_grade, itu_grade) if grade]
        if waves >= HEAT["heatwave_days"]:
            grades.append(("warning", HEAT["tmax_warning"]))
        if not grades:
            continue
        severity = max((grade[0] for grade in grades), key=SEVERITY_RANK.__getitem__)
        epoch = temp[0] if temp is not None else ctx.now
        details = {
            "itu": round(itu, 1) if itu is not None else None,
            "heatwave_days": waves,
            "tropical_night": _tropical_night(ctx, station.id),
        }
        limit = tmax_grade[1] if tmax_grade else None
        flags.append(_Flag(station, severity, tmax, limit, epoch, details))
    return flags


def detect_heat(ctx: Context) -> list[dict]:
    """Heat watches and warnings from daily maximum, ITU and heatwaves."""
    flags = _heat_flags(ctx)
    if not flags:
        return []
    return [
        _hazard(
            flags,
            category="heat",
            kind="heat",
            key="temp",
            unit="°C",
            details={
                "heatwave_days": max(flag.details["heatwave_days"] for flag in flags),
                "tropical_night": any(flag.details["tropical_night"] for flag in flags),
            },
        )
    ]


def _cold_flags(ctx: Context) -> list[_Flag]:
    """Stations whose latest temperature is well below zero."""
    flags = []
    for station in ctx.stations:
        latest = ctx.latest(station.id, "temp")
        if latest is None:
            continue
        grade = _grade_below(latest[1], COLD["watch"], COLD["warning"])
        if grade:
            flags.append(_Flag(station, grade[0], latest[1], grade[1], latest[0]))
    return flags


def _freezing_flags(ctx: Context) -> list[_Flag]:
    """Stations raining at temperatures around zero, where rain can freeze on contact."""
    flags = []
    for station in ctx.stations:
        latest = ctx.latest(station.id, "temp")
        rain = ctx.window_sum(station.id, "rain", RAIN_NOW_HOURS)
        if latest is None or rain is None:
            continue
        in_band = COLD["freezing_rain_min"] <= latest[1] <= COLD["freezing_rain_max"]
        if in_band and rain >= FREEZING_RAIN_MM:
            flags.append(
                _Flag(station, "warning", rain, FREEZING_RAIN_MM, latest[0], {"temp_c": latest[1]})
            )
    return flags


def _ice_flags(ctx: Context, frozen_ids: set[str]) -> list[_Flag]:
    """Stations at or below zero after recent rain, excluding freezing rain stations."""
    flags = []
    for station in ctx.stations:
        latest = ctx.latest(station.id, "temp")
        rain = ctx.window_sum(station.id, "rain", 6)
        if latest is None or rain is None or station.id in frozen_ids:
            continue
        if latest[1] <= 0 and rain >= BLACK_ICE_RAIN_6H_MM:
            flags.append(
                _Flag(station, "watch", rain, BLACK_ICE_RAIN_6H_MM, latest[0], {"temp_c": latest[1]})
            )
    return flags


def detect_cold(ctx: Context) -> list[dict]:
    """Extreme cold, freezing rain and black ice risk."""
    hazards = []
    cold = _cold_flags(ctx)
    if cold:
        hazards.append(
            _hazard(cold, category="cold", kind="extreme_cold", key="temp", unit="°C", worst=min)
        )
    frozen = _freezing_flags(ctx)
    if frozen:
        hazards.append(_hazard(frozen, category="cold", kind="freezing_rain", key="rain", unit="mm"))
    ice = _ice_flags(ctx, {flag.station.id for flag in frozen})
    if ice:
        hazards.append(_hazard(ice, category="cold", kind="ice_risk", key="rain", unit="mm"))
    return hazards


def _wind_speed_near(ctx: Context, station_id: str) -> float | None:
    """Latest wind speed at the station, or at the nearest station that reports wind."""
    latest = ctx.latest(station_id, "wind_speed")
    if latest is not None:
        return latest[1]
    near = ctx.wind_near(station_id)
    return near["speed_mps"] if near else None


def _fog_flags(ctx: Context) -> list[_Flag]:
    """Stations with saturated air and little wind that are not sunny."""
    flags = []
    for station in ctx.stations:
        humidity = ctx.latest(station.id, "humidity")
        if humidity is None or humidity[1] < FOG["rh_min"]:
            continue
        speed = _wind_speed_near(ctx, station.id)
        if speed is None or speed >= FOG["wind_max_mps"]:
            continue
        solar = ctx.latest(station.id, "solar")
        if solar is not None and solar[1] >= FOG["solar_max_wm2"]:
            continue
        flags.append(
            _Flag(station, "watch", humidity[1], FOG["rh_min"], humidity[0], {"wind_mps": speed})
        )
    return flags


def detect_fog(ctx: Context) -> list[dict]:
    """Fog likely: humidity near saturation, calm air and no strong sunshine."""
    flags = _fog_flags(ctx)
    if not flags:
        return []
    return [_hazard(flags, category="fog", kind="fog", key="humidity", unit="%")]


def _dry_streak(rain_mm: list[float]) -> int:
    """Consecutive most recent days below the dry-day amount."""
    streak = 0
    for amount in reversed(rain_mm):
        if amount >= DROUGHT["dry_day_mm"]:
            break
        streak += 1
    return streak


def _fire_weather(ctx: Context, station_id: str) -> bool:
    """Dry air and heat over the last seven days."""
    recent = ctx.days(station_id, 7)
    humidity = [row["rh_mean"] for _, row in recent if "rh_mean" in row]
    temps = [row["temp_max"] for _, row in recent if "temp_max" in row]
    if not humidity or not temps:
        return False
    mean_rh = sum(humidity) / len(humidity)
    return mean_rh < DROUGHT["dry_air_rh"] and max(temps) >= DROUGHT["dry_air_tmax"]


def _drought_flags(ctx: Context) -> list[_Flag]:
    """Stations with long dry streaks, low 30-day rain or fire weather."""
    flags = []
    for station in ctx.stations:
        rain_days = [
            row["rain_sum"]
            for _, row in ctx.days(station.id)
            if "rain_sum" in row
            and (row.get("rain_hours", 24) >= COMPLETE_DAY_HOURS or row["rain_sum"] >= DROUGHT["dry_day_mm"])
        ]
        streak = _dry_streak(rain_days)
        last_30 = [row["rain_sum"] for _, row in ctx.days(station.id, 30) if "rain_sum" in row]
        month = round(sum(last_30), 2) if len(last_30) >= 25 else None
        fire = _fire_weather(ctx, station.id)
        month_low = month is not None and month < DROUGHT["month_rain_watch"]
        grade = _grade(streak, DROUGHT["dry_days_watch"], DROUGHT["dry_days_warning"])
        if grade is None and (month_low or fire):
            grade = ("watch", None)
        if grade is None:
            continue
        details = {"dry_streak_days": streak, "rain_30d_mm": month, "fire_weather": fire}
        flags.append(_Flag(station, grade[0], streak, grade[1], ctx.now, details))
    return flags


def detect_drought(ctx: Context) -> list[dict]:
    """Drought from dry streaks and 30-day rain, once enough history is collected."""
    if ctx.history_days() < DROUGHT["min_history_days"]:
        return []
    flags = _drought_flags(ctx)
    if not flags:
        return []
    return [
        _hazard(
            flags,
            category="drought",
            kind="drought",
            key="rain",
            unit="days",
            details={
                "history_days": round(ctx.history_days(), 1),
                "fire_weather": any(flag.details["fire_weather"] for flag in flags),
                "source": DROUGHT["source"],
            },
        )
    ]


def _last_seen(ctx: Context, station_id: str) -> int | None:
    """Newest reading epoch across all keys of a station."""
    points = [ctx.history.latest(station_id, key) for key in ctx.history.hourly.get(station_id, {})]
    epochs = [point[0] for point in points if point is not None]
    return max(epochs) if epochs else None


def detect_station_health(ctx: Context) -> list[dict]:
    """Silent stations and sensors that repeat the same non-zero value."""
    silent = []
    stuck = []
    for station in ctx.stations:
        last = _last_seen(ctx, station.id)
        if last is None:
            continue
        idle_hours = (ctx.now - last) / HOUR
        if idle_hours > STATION["silent_hours"]:
            silent.append(_Flag(station, "watch", round(idle_hours, 1), STATION["silent_hours"], last))
        keys = [key for key in STUCK_KEYS if ctx.stuck(station.id, key, STATION["stuck_hours"])]
        if keys:
            stuck.append(_Flag(station, "watch", None, None, ctx.now, {"keys": keys}))
    hazards = []
    if silent:
        hazards.append(
            _hazard(silent, category="station", kind="station_silent", key="data", unit="h")
        )
    if stuck:
        hazards.append(
            _hazard(stuck, category="station", kind="stuck_sensor", key="sensor", unit=None)
        )
    return hazards


ALL_WEATHER_DETECTORS: list[Callable[[Context], list[dict]]] = [
    detect_heavy_rain,
    detect_rain_approaching,
    detect_wet_ground,
    detect_flood_risk,
    detect_storm,
    detect_heat,
    detect_cold,
    detect_fog,
    detect_drought,
    detect_station_health,
]
