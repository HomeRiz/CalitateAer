"""Pure data logic: stations, grades, hourly history and daily grades.

No Home Assistant imports, so it can be tested on its own.

Grade codes: 1-6 are the official RNMCA index codes. 0 means the station
reported data but the index is not valid (insufficient data). None means
no data (missing).
"""
from __future__ import annotations

import math
import re
from bisect import bisect_right
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Bucharest")
HOUR_MS = 3_600_000
DAY_HOURS = 24
KEEP_DAYS = 8
HISTORY_DAYS = 7
MISSING_AFTER_HOURS = 3
DAY_COVERAGE = 0.75
INSUFFICIENT = 0

GRADE_KEYS = {
    1: "good",
    2: "acceptable",
    3: "moderate",
    4: "bad",
    5: "very_bad",
    6: "extremely_bad",
}
INSUFFICIENT_KEY = "insufficient"
MISSING_KEY = "missing"
STATES = [*GRADE_KEYS.values(), INSUFFICIENT_KEY, MISSING_KEY]

COLORS = {
    1: "#7fece4",
    2: "#72c8aa",
    3: "#eee461",
    4: "#ec5e58",
    5: "#882037",
    6: "#72307c",
    INSUFFICIENT_KEY: "#4d8fec",
    MISSING_KEY: "#989898",
}

TRENDS = ["improved", "unchanged", "worse", "unknown"]

LABELS = {
    "pm25": "PM2.5",
    "pm10": "PM10",
    "no2": "NO2",
    "o3": "O3",
    "so2": "SO2",
    "co": "CO",
    "c6h6": "C6H6",
}
POLLUTANT_ORDER = ["pm25", "pm10", "so2", "o3", "no2", "co", "c6h6"]



def grade_key(code) -> str:
    """State key for a grade code."""
    if code in GRADE_KEYS:
        return GRADE_KEYS[code]
    if code == INSUFFICIENT:
        return INSUFFICIENT_KEY
    return MISSING_KEY


def grade_color(code) -> str:
    """Legend color for a grade code."""
    if code in GRADE_KEYS:
        return COLORS[code]
    return COLORS[grade_key(code)]


def legend() -> list:
    """Legend entries in display order: 1-6, insufficient, missing."""
    items = [{"key": key, "code": code, "symbol": str(code), "color": COLORS[code]} for code, key in GRADE_KEYS.items()]
    items.append({"key": INSUFFICIENT_KEY, "code": INSUFFICIENT, "symbol": "~", "color": COLORS[INSUFFICIENT_KEY]})
    items.append({"key": MISSING_KEY, "code": None, "symbol": "-", "color": COLORS[MISSING_KEY]})
    return items


def param_key(name) -> str:
    """Stable key for a parameter label: 'PM 2.5' -> 'pm25', 'NO2' -> 'no2'."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def param_label(key: str) -> str:
    return LABELS.get(key, key.upper())


def clean_unit(unit) -> str:
    return str(unit or "").replace("Â", "").strip()


def parse_ts(value) -> int | None:
    """Milliseconds since epoch from an ISO string or an int64 timestamp."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp() * 1000)


def iso(ms: int | None) -> str | None:
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def local_day(ms: int) -> str:
    """Local calendar day an hourly value belongs to.

    Timestamps mark the end of the hour, so the value stamped 00:00 belongs
    to the day before.
    """
    return datetime.fromtimestamp((ms - 1) / 1000, TZ).date().isoformat()


def last_days(now_ms: int, count: int = HISTORY_DAYS) -> list[str]:
    """The last ``count`` local days, oldest first, today last."""
    today = datetime.fromtimestamp(now_ms / 1000, TZ).date()
    return [(today - timedelta(days=offset)).isoformat() for offset in range(count - 1, -1, -1)]


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    lat1, lon1, lat2, lon2 = (math.radians(float(v)) for v in (lat1, lon1, lat2, lon2))
    step = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(step))


def _code(index: dict | None):
    if not index:
        return None
    code = index.get("code", index.get("indexCode"))
    return code if isinstance(code, int) else None



def _find_user_config(data) -> dict:
    """The dict holding 'networks' in the config answer, wherever it sits."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if isinstance(item.get("networks"), list):
                return item
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return {}


def parse_config(data, now_ms: int | None = None) -> dict:
    """Trim the simplified config answer to what the integration uses."""
    conf = _find_user_config(data)
    code_by_id = {}
    for item in conf.get("specificQualityIndexes") or []:
        for interval in item.get("qualityIndexIntervals") or []:
            ref = interval.get("qualityIndexCode")
            if isinstance(ref, dict) and ref.get("id") is not None:
                code_by_id[ref["id"]] = ref
    spec = {}
    for item in conf.get("specificQualityIndexes") or []:
        key = param_key(item.get("parameter"))
        intervals = []
        for interval in item.get("qualityIndexIntervals") or []:
            ref = interval.get("qualityIndexCode")
            code = _code(code_by_id.get(ref) if isinstance(ref, int) else ref)
            if code is None:
                continue
            intervals.append([interval.get("minValue"), interval.get("maxValue"), code])
        intervals.sort(key=lambda row: row[2])
        spec[str(item.get("id"))] = {
            "param": key,
            "name": item.get("name"),
            "unit": clean_unit(item.get("measurementUnit")),
            "intervals": intervals,
        }
    general = {
        str(item.get("id")): int(item.get("minIndicesCount") or 1)
        for item in conf.get("generalQualityIndexes") or []
    }

    stations: dict = {}
    roots = []

    def walk(networks):
        for network in networks or []:
            if not network:
                continue
            for loc in network.get("locations") or []:
                sid = loc.get("id")
                lat, lon = loc.get("latitude"), loc.get("longitude")
                if sid is None or lat is None or lon is None:
                    continue
                end = parse_ts(loc.get("endDate"))
                if end is not None and now_ms is not None and end < now_ms:
                    continue
                params = {}
                for value in loc.get("measurementValues") or []:
                    spec_id = value.get("qualityIndexSpecificId")
                    if spec_id is None or str(spec_id) not in spec:
                        continue
                    params[spec[str(spec_id)]["param"]] = str(spec_id)
                stations[str(sid)] = {
                    "id": str(sid),
                    "code": loc.get("code") or str(sid),
                    "name": loc.get("name") or loc.get("code") or str(sid),
                    "lat": round(float(lat), 6),
                    "lon": round(float(lon), 6),
                    "alt": loc.get("altitude"),
                    "emission": loc.get("emissionSourceType"),
                    "area": loc.get("areaType"),
                    "general_id": str(loc.get("qualityIndexGeneralId")),
                    "params": params,
                }
            walk(network.get("subNetworks"))

    networks = conf.get("networks") or []
    roots = [network.get("id") for network in networks if network and network.get("id") is not None]
    walk(networks)
    return {
        "version": conf.get("version"),
        "stations": stations,
        "spec": spec,
        "general": general,
        "roots": roots,
    }


def spec_name_to_param(config: dict) -> dict:
    return {item.get("name"): item["param"] for item in config.get("spec", {}).values() if item.get("name")}



def empty_history() -> dict:
    return {"stations": {}}


def _station_hist(history: dict, sid: str) -> dict:
    return history.setdefault("stations", {}).setdefault(sid, {"g": {}, "p": {}})


def ingest_recent(history: dict, locations_data, config: dict) -> int:
    """Store hourly general and specific indexes from a simplified recent answer.

    Newer answers overwrite older entries for the same hour. Returns the
    number of hourly general entries written.
    """
    names = spec_name_to_param(config)
    written = 0
    for loc in locations_data or []:
        sid = loc.get("locationId", loc.get("id"))
        if sid is None:
            continue
        hist = _station_hist(history, str(sid))
        for group in loc.get("locationDataForTimestamps") or []:
            ts = parse_ts(group.get("dateTime"))
            if ts is None:
                continue
            general = group.get("hourlyGeneralIndex")
            if general:
                code = _code(general)
                valid = general.get("valid", True) is not False and code in GRADE_KEYS
                dominant = names.get(general.get("specificIndexName")) or (
                    param_key(general.get("specificIndexName")) or None
                )
                hist["g"][str(ts)] = [code if valid else INSUFFICIENT, dominant if valid else None]
                written += 1
            for item in group.get("measurementValuesData") or []:
                specific = item.get("hourlySpecificIndex")
                if not specific:
                    continue
                value = item.get("usedValue")
                if item.get("valid") is False or value is None:
                    continue
                code = _code(specific)
                if specific.get("valid") is False or code not in GRADE_KEYS:
                    code = INSUFFICIENT
                key = param_key(item.get("parameter"))
                hist["p"].setdefault(key, {})[str(ts)] = [round(float(value), 2), code]
    return written


def ingest_index_history(history: dict, locations_data, config: dict) -> int:
    """Fill gaps from the AQI arbitrary-range answer. Never overwrites."""
    spec = config.get("spec", {})
    written = 0
    for loc in locations_data or []:
        sid = loc.get("locationId")
        if sid is None:
            continue
        hist = _station_hist(history, str(sid))
        for item in loc.get("generalIndexHourlyValues") or []:
            ts = item.get("timestamp")
            if ts is None:
                continue
            specific = item.get("specificIndexHourlyValue") or {}
            code = specific.get("code")
            valid = item.get("valid", True) is not False and code in GRADE_KEYS
            dominant = spec.get(str(specific.get("qualityIndexSpecificId")), {}).get("param")
            if str(ts) not in hist["g"]:
                hist["g"][str(ts)] = [code if valid else INSUFFICIENT, dominant if valid else None]
                written += 1
        for wrapper in loc.get("specificIndexHourlyValuesWrappers") or []:
            meta = spec.get(str(wrapper.get("qualityIndexSpecificId")))
            if not meta:
                continue
            series = hist["p"].setdefault(meta["param"], {})
            for value in wrapper.get("specificIndexHourlyValues") or []:
                ts, used = value.get("timestamp"), value.get("usedValue")
                if ts is None or used is None or str(ts) in series:
                    continue
                code = value.get("code")
                if value.get("qualityIndexIntervalId") is None or code not in GRADE_KEYS:
                    code = INSUFFICIENT
                series[str(ts)] = [round(float(used), 2), code]
    return written


def prune(history: dict, now_ms: int, keep_days: int = KEEP_DAYS) -> None:
    cutoff = now_ms - keep_days * DAY_HOURS * HOUR_MS
    ahead = now_ms
    for hist in history.get("stations", {}).values():
        hist["g"] = {ts: v for ts, v in hist.get("g", {}).items() if cutoff <= int(ts) <= ahead}
        for key in list(hist.get("p", {})):
            kept = {ts: v for ts, v in hist["p"][key].items() if cutoff <= int(ts) <= ahead}
            if kept:
                hist["p"][key] = kept
            else:
                del hist["p"][key]


def newest_hour(history: dict) -> int | None:
    newest = None
    for hist in history.get("stations", {}).values():
        for ts in hist.get("g", {}):
            if newest is None or int(ts) > newest:
                newest = int(ts)
    return newest



def grade_for_value(value, intervals) -> int | None:
    """Official grade for a value using the config's index intervals."""
    if value is None or not intervals:
        return None
    for low, high, code in intervals:
        if (low is None or value >= low) and (high is None or value < high):
            return code
    return intervals[-1][2] if value >= (intervals[-1][0] or 0) else intervals[0][2]


def _newest(entries: dict, now_ms: int):
    """Newest (ms, value) within the missing window, or None."""
    if not entries:
        return None
    ts = max(int(key) for key in entries)
    if now_ms - ts > MISSING_AFTER_HOURS * HOUR_MS:
        return None
    return ts, entries[str(ts)]


def station_now(hist: dict | None, now_ms: int) -> dict:
    """Current hourly general grade of a station."""
    hist = hist or {}
    general = hist.get("g", {})
    valid = {ts: entry for ts, entry in general.items() if entry[0] in GRADE_KEYS}
    newest = _newest(valid, now_ms) or _newest(general, now_ms)
    if newest is not None:
        ts, (code, dominant) = newest
        return {"code": code, "time": ts, "dominant": dominant}
    recent = [_newest(series, now_ms) for series in hist.get("p", {}).values()]
    recent = [item for item in recent if item]
    if recent:
        return {"code": INSUFFICIENT, "time": max(ts for ts, _ in recent), "dominant": None}
    return {"code": None, "time": None, "dominant": None}


def pollutant_now(hist: dict | None, key: str, now_ms: int) -> dict | None:
    newest = _newest((hist or {}).get("p", {}).get(key, {}), now_ms)
    if newest is None:
        return None
    ts, (value, code) = newest
    return {"value": value, "code": code, "time": ts}


def _hours_elapsed_today(day: str, now_ms: int) -> int:
    start = datetime.fromisoformat(day).replace(tzinfo=TZ)
    elapsed = (now_ms / 1000 - start.timestamp()) / 3600
    return max(1, min(DAY_HOURS, int(elapsed)))


def daily_pollutant(series: dict, day: str, intervals, now_ms: int) -> dict | None:
    """Daily mean of a pollutant's hourly values and its grade.

    Returns None when there is no value that day, code 0 when there are too
    few hours. This is our own calculation from hourly data, not an RNMCA
    figure; the caller labels it as such.
    """
    values = [entry[0] for ts, entry in series.items() if local_day(int(ts)) == day and entry[0] is not None]
    if not values:
        return None
    today = local_day(now_ms + 1) == day
    expected = _hours_elapsed_today(day, now_ms) if today else DAY_HOURS
    mean = round(sum(values) / len(values), 2)
    if len(values) < max(1, math.ceil(expected * DAY_COVERAGE)):
        return {"value": mean, "code": INSUFFICIENT, "hours": len(values)}
    return {"value": mean, "code": grade_for_value(mean, intervals), "hours": len(values)}


def daily_station(hist: dict | None, station: dict, config: dict, day: str, now_ms: int) -> dict:
    """Daily grades per pollutant and the daily general grade for one station."""
    hist = hist or {}
    spec = config.get("spec", {})
    pollutants = {}
    for key, series in hist.get("p", {}).items():
        spec_id = station.get("params", {}).get(key)
        intervals = spec.get(spec_id, {}).get("intervals") if spec_id else None
        if intervals is None:
            intervals = next((item["intervals"] for item in spec.values() if item["param"] == key), None)
        result = daily_pollutant(series, day, intervals, now_ms)
        if result is not None:
            pollutants[key] = result
    valid = [item["code"] for item in pollutants.values() if item["code"] in GRADE_KEYS]
    minimum = config.get("general", {}).get(station.get("general_id"), 1)
    if valid and len(valid) >= minimum:
        code = max(valid)
    elif pollutants:
        code = INSUFFICIENT
    else:
        code = None
    return {"code": code, "pollutants": pollutants}


def trend(today_code, yesterday_code) -> str:
    if today_code not in GRADE_KEYS or yesterday_code not in GRADE_KEYS:
        return "unknown"
    if today_code < yesterday_code:
        return "improved"
    if today_code > yesterday_code:
        return "worse"
    return "unchanged"


def station_days(hist: dict | None, station: dict, config: dict, now_ms: int) -> list:
    return [
        {"date": day, "code": daily_station(hist, station, config, day, now_ms)["code"]}
        for day in last_days(now_ms)
    ]



def stations_by_distance(config: dict, lat, lon, radius_km) -> list:
    rows = []
    for sid, station in config.get("stations", {}).items():
        distance = haversine_km(lat, lon, station["lat"], station["lon"])
        if distance <= radius_km:
            rows.append((round(distance, 2), sid))
    rows.sort()
    return rows


def place_grade(config: dict, history: dict, lat, lon, radius_km, now_ms: int) -> dict:
    """Grade of a place: the nearest station with a valid grade.

    Falls back to insufficient when a nearby station reports data without a
    valid index, then to missing.
    """
    hist_all = history.get("stations", {})
    nearby = stations_by_distance(config, lat, lon, radius_km)
    fallback = None
    for distance, sid in nearby:
        now = station_now(hist_all.get(sid), now_ms)
        if now["code"] in GRADE_KEYS:
            return {"station": sid, "distance": distance, **now}
        if now["code"] == INSUFFICIENT and fallback is None:
            fallback = {"station": sid, "distance": distance, **now}
    if fallback:
        return fallback
    if nearby:
        distance, sid = nearby[0]
        return {"station": sid, "distance": distance, "code": None, "time": None, "dominant": None}
    return {"station": None, "distance": None, "code": None, "time": None, "dominant": None}


ESTIMATE_STATIONS = 3
ESTIMATE_POWER = 2
ESTIMATE_MIN_KM = 1.0


def continuous_score(value, intervals) -> float | None:
    """Position on the 1-6 scale: grade plus how far into its interval.

    25 µg/m³ PM10 with grade 2 spanning 15-45 gives 2.33. Grade 6 is
    open-ended, so it reports 6.0.
    """
    code = grade_for_value(value, intervals)
    if code is None:
        return None
    for low, high, interval_code in intervals:
        if interval_code != code:
            continue
        if code >= 6 or low is None or high is None or high <= low:
            return float(code)
        return round(code + min(0.99, max(0.0, (value - low) / (high - low))), 2)
    return float(code)


def area_estimate(config: dict, history: dict, lat, lon, radius_km, now_ms: int) -> dict:
    """Approximate air quality at a point from the nearest stations.

    Per pollutant: inverse-distance-weighted mean of the newest valid hourly
    values of the ESTIMATE_STATIONS nearest stations that measure it, graded
    with the official intervals. The general grade is the worst pollutant
    grade, as RNMCA does for a station.
    """
    empty = {"code": None, "score": None, "dominant": None, "time": None, "pollutants": {}, "stations": []}
    if lat is None or lon is None:
        return empty
    hist_all = history.get("stations", {})
    stations = config.get("stations", {})
    nearby = stations_by_distance(config, lat, lon, radius_km)
    pollutants = {}
    used = {}
    for key in pollutants_near(config, lat, lon, radius_km):
        picks = []
        for distance, sid in nearby:
            spec_id = stations[sid].get("params", {}).get(key)
            if not spec_id:
                continue
            reading = pollutant_now(hist_all.get(sid), key, now_ms)
            if not reading or reading["value"] is None or reading["code"] not in GRADE_KEYS:
                continue
            picks.append((distance, sid, reading, spec_id))
            if len(picks) == ESTIMATE_STATIONS:
                break
        if not picks:
            continue
        weights = [1 / max(distance, ESTIMATE_MIN_KM) ** ESTIMATE_POWER for distance, *_ in picks]
        total = sum(weights)
        value = sum(w * reading["value"] for w, (_d, _s, reading, _i) in zip(weights, picks)) / total
        intervals = config.get("spec", {}).get(picks[0][3], {}).get("intervals") or []
        code = grade_for_value(value, intervals)
        if code is None:
            continue
        pollutants[key] = {
            "value": round(value, 2),
            "code": code,
            "score": continuous_score(value, intervals),
            "time": max(reading["time"] for _d, _s, reading, _i in picks),
            "distance": picks[0][0],
            "station": picks[0][1],
            "stations": [
                {"station": sid, "distance": distance, "value": reading["value"], "weight": round(w / total, 3)}
                for w, (distance, sid, reading, _i) in zip(weights, picks)
            ],
        }
        for distance, sid, _r, _i in picks:
            used[sid] = distance
    if not pollutants:
        return empty
    dominant = max(pollutants, key=lambda k: (pollutants[k]["code"], pollutants[k]["score"] or 0))
    worst = pollutants[dominant]
    return {
        "code": worst["code"],
        "score": worst["score"],
        "dominant": dominant,
        "time": max(item["time"] for item in pollutants.values()),
        "pollutants": pollutants,
        "stations": sorted(((d, sid) for sid, d in used.items())),
    }


def score_series(config: dict, history: dict, lat, lon, radius_km, now_ms: int, hours: int = 168) -> list:
    """Hourly area score for the last `hours`, oldest first.

    Same rules as area_estimate, applied at each past hour: per pollutant the
    ESTIMATE_STATIONS nearest stations whose newest reading at that hour is at
    most MISSING_AFTER_HOURS old and valid, blended by inverse distance, graded,
    worst pollutant wins. Hours without any data have score None.
    """
    if lat is None or lon is None:
        return []
    stations = config.get("stations", {})
    hist_all = history.get("stations", {})
    nearby = stations_by_distance(config, lat, lon, radius_km)
    series = {}
    for key in pollutants_near(config, lat, lon, radius_km):
        rows = []
        for distance, sid in nearby:
            spec_id = stations[sid].get("params", {}).get(key)
            entries = (hist_all.get(sid) or {}).get("p", {}).get(key)
            if not spec_id or not entries:
                continue
            times = sorted(int(ts) for ts in entries)
            rows.append((distance, times, [entries[str(ts)] for ts in times], spec_id))
        if rows:
            series[key] = rows
    end = now_ms // HOUR_MS * HOUR_MS
    out = []
    for step in range(hours - 1, -1, -1):
        t = end - step * HOUR_MS
        worst = None
        for key, rows in series.items():
            picks = []
            for distance, times, values, spec_id in rows:
                i = bisect_right(times, t) - 1
                if i < 0 or t - times[i] > MISSING_AFTER_HOURS * HOUR_MS:
                    continue
                value, code = values[i]
                if value is None or code not in GRADE_KEYS:
                    continue
                picks.append((distance, value, spec_id))
                if len(picks) == ESTIMATE_STATIONS:
                    break
            if not picks:
                continue
            weights = [1 / max(d, ESTIMATE_MIN_KM) ** ESTIMATE_POWER for d, _v, _s in picks]
            value = sum(w * v for w, (_d, v, _s) in zip(weights, picks)) / sum(weights)
            intervals = config.get("spec", {}).get(picks[0][2], {}).get("intervals") or []
            code = grade_for_value(value, intervals)
            if code is None:
                continue
            score = continuous_score(value, intervals)
            if worst is None or (code, score or 0) > (worst[0], worst[1] or 0):
                worst = (code, score, key)
        out.append({
            "t": iso(t),
            "score": worst[1] if worst else None,
            "grade": worst[0] if worst else None,
            "dominant": param_label(worst[2]) if worst else None,
        })
    return out


def place_pollutant(config: dict, history: dict, lat, lon, radius_km, key: str, now_ms: int) -> dict | None:
    """Newest value of one pollutant from the nearest station that has it."""
    hist_all = history.get("stations", {})
    for distance, sid in stations_by_distance(config, lat, lon, radius_km):
        reading = pollutant_now(hist_all.get(sid), key, now_ms)
        if reading is not None:
            return {"station": sid, "distance": distance, **reading}
    return None


def pollutants_near(config: dict, lat, lon, radius_km) -> list:
    keys = set()
    for _distance, sid in stations_by_distance(config, lat, lon, radius_km):
        keys.update(config["stations"][sid].get("params", {}))
    return [key for key in POLLUTANT_ORDER if key in keys] + sorted(keys - set(POLLUTANT_ORDER))



def map_payload(config: dict, history: dict, now_ms: int, places: list, attribution: str) -> dict:
    """Every station with its current grade, for the map markers."""
    hist_all = history.get("stations", {})
    stations = []
    newest = None
    for sid, station in config.get("stations", {}).items():
        now = station_now(hist_all.get(sid), now_ms)
        if now["time"] and now["code"] in GRADE_KEYS and (newest is None or now["time"] > newest):
            newest = now["time"]
        stations.append({
            "id": sid,
            "code": station["code"],
            "name": station["name"],
            "lat": station["lat"],
            "lon": station["lon"],
            "grade": now["code"],
            "time": iso(now["time"]),
        })
    return {
        "updated": iso(newest),
        "legend": legend(),
        "stations": stations,
        "places": places,
        "attribution": attribution,
    }


def station_payload(config: dict, history: dict, sid: str, now_ms: int, attribution: str) -> dict | None:
    """Everything the station popup shows."""
    station = config.get("stations", {}).get(str(sid))
    if station is None:
        return None
    hist = history.get("stations", {}).get(str(sid), {"g": {}, "p": {}})
    days = last_days(now_ms)
    today = daily_station(hist, station, config, days[-1], now_ms)
    yesterday = daily_station(hist, station, config, days[-2], now_ms)
    now = station_now(hist, now_ms)
    spec = config.get("spec", {})

    keys = set(hist.get("p", {})) | set(station.get("params", {}))
    ordered = [key for key in POLLUTANT_ORDER if key in keys] + sorted(keys - set(POLLUTANT_ORDER))
    pollutants = []
    series = {}
    bands = {}
    cutoff = now_ms - HISTORY_DAYS * DAY_HOURS * HOUR_MS
    for key in ordered:
        spec_id = station.get("params", {}).get(key)
        meta = spec.get(spec_id) if spec_id else next((m for m in spec.values() if m["param"] == key), None)
        hourly = pollutant_now(hist, key, now_ms)
        pollutants.append({
            "key": key,
            "label": param_label(key),
            "unit": (meta or {}).get("unit") or "µg/m³",
            "hourly": hourly and {**hourly, "time": iso(hourly["time"])},
            "today": today["pollutants"].get(key),
            "yesterday": yesterday["pollutants"].get(key),
        })
        points = sorted(
            [int(ts), entry[0], entry[1]]
            for ts, entry in hist.get("p", {}).get(key, {}).items()
            if int(ts) >= cutoff
        )
        if points:
            series[key] = points
        if meta:
            bands[key] = meta["intervals"]

    days_rows = [
        {"date": day, "code": daily_station(hist, station, config, day, now_ms)["code"]}
        for day in days
    ]
    return {
        "id": station["id"],
        "code": station["code"],
        "name": station["name"],
        "lat": station["lat"],
        "lon": station["lon"],
        "alt": station.get("alt"),
        "emission": station.get("emission"),
        "area": station.get("area"),
        "now": {"code": now["code"], "time": iso(now["time"]), "dominant": now["dominant"]},
        "today": today["code"],
        "yesterday": yesterday["code"],
        "trend": trend(today["code"], yesterday["code"]),
        "days": days_rows,
        "pollutants": pollutants,
        "series": series,
        "bands": bands,
        "legend": legend(),
        "attribution": attribution,
        "calculated_note": True,
    }



def symbol(code) -> str:
    return str(code) if code in GRADE_KEYS else ("~" if code == INSUFFICIENT else "-")


def airing_advice(code, limit, temperature, cold_below, hot_above) -> dict:
    if code not in GRADE_KEYS:
        return {"clean_air": None, "advice": None}
    if code > limit:
        return {"clean_air": False, "advice": "closed"}
    cold_or_hot = (
        isinstance(temperature, (int, float)) and not isinstance(temperature, bool)
        and (temperature < cold_below or temperature > hot_above)
    )
    return {"clean_air": True, "advice": "short" if cold_or_hot else "open"}


def summary(place: dict) -> dict:
    """Score, what drives it and the recent days for an evaluated place."""
    grade = place.get("grade") or {}
    official = place.get("official") or {}
    station = place.get("station") or {}
    code = grade.get("code")
    pollutants = sorted(
        (
            {"key": key, "name": param_label(key), "value": item["value"],
             "unit": "mg/m³" if key == "co" else "µg/m³", "grade": item["code"], "score": item["score"]}
            for key, item in (place.get("pollutants") or {}).items()
        ),
        key=lambda row: (-(row["score"] or 0), row["key"]),
    )
    return {
        "name": place.get("name"),
        "state": grade_key(code),
        "grade": code if code in GRADE_KEYS else None,
        "symbol": symbol(code),
        "color": grade_color(code),
        "score": grade.get("score"),
        "method": grade.get("method"),
        "measured_at": iso(grade.get("time")),
        "station": station.get("name"),
        "station_code": station.get("code"),
        "station_id": station.get("id"),
        "distance_km": grade.get("distance"),
        "dominant_pollutant": param_label(grade["dominant"]) if grade.get("dominant") else None,
        "nearest_station_grade": grade_key(official.get("code")),
        "stations_used": [{"station": item["code"], "distance_km": item["distance"]} for item in place.get("used") or []],
        "pollutants": pollutants,
        "days": [
            {"date": day["date"], "grade": day["code"] if day["code"] in GRADE_KEYS else None, "symbol": symbol(day["code"])}
            for day in (place.get("days") or [])[-4:]
        ],
        "trend": place.get("trend", "unknown"),
    }
