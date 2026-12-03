"""Run every detector for one monitored point and attach direction, distance and ETA."""
from __future__ import annotations

import logging

from .context import SEVERITY_RANK, Context
from .geo import compass8
from .messages import summary
from .tracking import estimate_movement

_LOGGER = logging.getLogger(__name__)

TRACKED_CATEGORIES = {"air", "rain", "storm", "radiation"}


def _detectors():
    """Collect the detector lists, skipping any module that is not available."""
    found = []
    for module_name, attribute in (
        ("detectors_air", "ALL_AIR_DETECTORS"),
        ("detectors_weather", "ALL_WEATHER_DETECTORS"),
        ("detectors_radiation", "ALL_RADIATION_DETECTORS"),
    ):
        try:
            module = __import__(f"{__package__}.{module_name}", fromlist=[attribute])
        except ImportError:
            continue
        found.extend(getattr(module, attribute, []))
    return found


DETECTORS = _detectors()


def evaluate(history, poi_lat, poi_lon, now, radius_km, language="en", detectors=None) -> list[dict]:
    """Return the hazards affecting one point, worst first."""
    ctx = Context(history, poi_lat, poi_lon, now, radius_km)
    hazards: list[dict] = []
    for detector in detectors if detectors is not None else DETECTORS:
        try:
            hazards.extend(detector(ctx))
        except Exception:
            _LOGGER.exception("Detector %s failed", getattr(detector, "__name__", detector))
    for item in hazards:
        _locate(ctx, item)
        item["summary"] = summary(item, language)
    hazards.sort(
        key=lambda item: (
            -SEVERITY_RANK.get(item["severity"], 0),
            not (item.get("movement") or {}).get("approaching"),
            item.get("nearest_km") if item.get("nearest_km") is not None else 1e9,
        )
    )
    return hazards


def _locate(ctx: Context, item: dict) -> None:
    """Add where the hazard is relative to the point and how it is moving."""
    stations = item.get("stations") or []
    if stations:
        nearest = min(stations, key=lambda station: station["distance_km"])
        item["nearest_km"] = nearest["distance_km"]
        item["bearing_deg"] = nearest["bearing_deg"]
        item["direction"] = compass8(nearest["bearing_deg"])
    else:
        item["nearest_km"] = item["bearing_deg"] = item["direction"] = None
    item["movement"] = None
    if item["category"] not in TRACKED_CATEGORIES or not item.get("onsets"):
        return
    nearest_id = stations[0]["id"] if stations else None
    wind = ctx.wind_near(nearest_id)
    item["movement"] = estimate_movement(item["onsets"], ctx.poi_lat, ctx.poi_lon, ctx.now, wind)
    if item["movement"] is not None and wind is not None:
        item["movement"]["wind"] = wind
    if item.get("nearest_km") is not None and item["nearest_km"] < 5 and item["movement"]:
        item["movement"].update(approaching=True, eta_minutes=0, note="already_here")
