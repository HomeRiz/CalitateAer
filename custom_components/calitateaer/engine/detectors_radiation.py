"""Radiation detector fed by dose-rate sensors the user selects in Home Assistant.

The coordinator stores each selected sensor in the history as its own station
(key "dose", µSv/h), so this detector works like the air-quality ones and its
detections can be tracked across several sensors.
"""
from __future__ import annotations

from .context import SEVERITY_RANK, Context, hazard
from .thresholds import RADIATION

DOSE_UNITS = {
    "µsv/h": 1.0,
    "μsv/h": 1.0,
    "usv/h": 1.0,
    "nsv/h": 0.001,
    "msv/h": 1000.0,
}


def to_usvh(value, unit) -> float | None:
    """Convert a dose rate to µSv/h, or None when the unit is unknown."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    factor = DOSE_UNITS.get(str(unit or "").strip().lower().replace(" ", ""))
    return None if factor is None else number * factor


def detect_radiation(ctx: Context) -> list[dict]:
    """Flag dose rates above an absolute level or well above the sensor's own normal."""
    flagged = []
    onsets = []
    severity = None
    for station in ctx.stations:
        latest = ctx.latest(station.id, "dose", max_age_h=3)
        if latest is None or ctx.stuck(station.id, "dose", 12):
            continue
        epoch, value = latest
        baseline = ctx.median(station.id, "dose", 7)
        level = None
        if value >= RADIATION["warning_usvh"]:
            level = "warning"
        elif value >= RADIATION["watch_usvh"] or (
            baseline and value >= RADIATION["baseline_factor"] * baseline and value >= 0.15
        ):
            level = "watch"
        if level is None:
            continue
        flagged.append((station, value, epoch))
        threshold = RADIATION["watch_usvh"] if not baseline else min(
            RADIATION["watch_usvh"], RADIATION["baseline_factor"] * baseline
        )
        onsets.append((station, ctx.onset(station.id, "dose", threshold, 24)))
        if severity is None or SEVERITY_RANK[level] > SEVERITY_RANK[severity]:
            severity = level
    if not flagged:
        return []
    flagged.sort(key=lambda item: item[0].distance_km)
    worst = max(value for _, value, _ in flagged)
    return [
        hazard(
            "radiation",
            "radiation",
            "dose",
            severity,
            worst,
            "µSv/h",
            RADIATION["warning_usvh"] if severity == "warning" else RADIATION["watch_usvh"],
            flagged,
            onsets,
            {"source": RADIATION["source"], "sensors": len(flagged)},
        )
    ]


ALL_RADIATION_DETECTORS = [detect_radiation]
