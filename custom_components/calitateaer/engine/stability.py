"""Turn raw detector output into calm, user-facing warnings.

Raw hazards are grouped per phenomenon (one smog episode is one warning,
not four), tagged by how they relate to the monitored point (here, incoming
or distant), and passed through a latch so a value hovering around a limit
does not switch the warning on and off every hour.
"""
from __future__ import annotations

from .context import SEVERITY_RANK

ENTER_POLLS = 2
EXIT_POLLS = 3
DEESCALATE_POLLS = 2
INCOMING_MAX_MINUTES = 6 * 60
INCOMING_MIN_CONFIDENCE = 0.3
DEFAULT_ALERT_RADIUS_KM = 25.0

PARTICLE_KINDS = {"smoke", "dust", "stagnation"}
KIND_GROUPS = {
    "ozone_episode": "ozone",
    "heavy_rain": "rain",
    "rain_area": "rain",
    "wet_ground": "rain",
    "flood_risk": "rain",
    "pressure_drop": "storm",
    "strong_wind": "storm",
    "heat": "heat",
    "extreme_cold": "cold",
    "freezing_rain": "cold",
    "ice_risk": "cold",
    "fog": "fog",
    "drought": "drought",
    "radiation": "radiation",
    "station_silent": "station",
    "stuck_sensor": "station",
}


def group_of(item: dict) -> str:
    """The phenomenon a raw hazard belongs to."""
    kind = item["kind"]
    if kind in PARTICLE_KINDS or (kind == "pollution" and item["key"] in ("pm10", "pm25")):
        return "particles"
    if kind == "pollution":
        return "ozone" if item["key"] == "o3" else f"gas_{item['key']}"
    return KIND_GROUPS.get(kind, kind)


def relevance(item: dict, alert_radius_km: float) -> str:
    """here, incoming or distant, relative to the monitored point."""
    nearest = item.get("nearest_km")
    if nearest is not None and nearest <= alert_radius_km:
        return "here"
    movement = item.get("movement") or {}
    if (
        movement.get("approaching")
        and movement.get("eta_minutes") is not None
        and movement["eta_minutes"] <= INCOMING_MAX_MINUTES
        and (movement.get("confidence") or 0) >= INCOMING_MIN_CONFIDENCE
    ):
        return "incoming"
    return "distant"


RELEVANCE_RANK = {"distant": 0, "incoming": 1, "here": 2}


def build_groups(hazards: list[dict], alert_radius_km: float) -> dict[str, dict]:
    """One record per phenomenon, shaped like a hazard, led by its worst member."""
    grouped: dict[str, list[dict]] = {}
    for item in hazards:
        item["group"] = group_of(item)
        item["relevance"] = relevance(item, alert_radius_km)
        grouped.setdefault(item["group"], []).append(item)
    groups = {}
    for group_id, members in grouped.items():
        members.sort(
            key=lambda item: (
                -RELEVANCE_RANK[item["relevance"]],
                -SEVERITY_RANK.get(item["severity"], 0),
                item.get("nearest_km") if item.get("nearest_km") is not None else 1e9,
            )
        )
        lead = members[0]
        record = {key: value for key, value in lead.items() if key not in ("onsets",)}
        record.update(
            id=group_id,
            group=group_id,
            lead_kind=lead["kind"],
            severity=max((item["severity"] for item in members), key=SEVERITY_RANK.get),
            relevance=lead["relevance"],
            members=[
                {"kind": item["kind"], "key": item["key"], "severity": item["severity"],
                 "value": item.get("value"), "unit": item.get("unit"), "relevance": item["relevance"]}
                for item in members
            ],
        )
        if record["relevance"] == "here" and record.get("movement"):
            record["movement"] = {**record["movement"], "approaching": False, "eta_minutes": 0, "note": "already_here"}
        groups[group_id] = record
    return groups


class Stabilizer:
    """Hysteresis per monitored point and group, persisted between restarts."""

    def __init__(self, data: dict | None = None) -> None:
        self.state: dict[str, dict[str, dict]] = (data or {}).get("state", {})

    def to_dict(self) -> dict:
        """JSON-serialisable snapshot."""
        return {"state": self.state}

    def apply(self, poi_id: str, groups: dict[str, dict]) -> tuple[list[dict], bool]:
        """Return the groups that are active after hysteresis, and whether this is the first run."""
        first_run = poi_id not in self.state
        memory = self.state.setdefault(poi_id, {})
        active = []
        for group_id in set(memory) | set(groups):
            record = groups.get(group_id)
            raw = record["severity"] if record and record["relevance"] != "distant" else None
            slot = memory.setdefault(group_id, {"severity": None, "pending": 0, "missing": 0, "lower": 0})
            if first_run and raw:
                slot.update(severity=raw, pending=0, missing=0, lower=0)
            else:
                _step(slot, raw)
            if slot["severity"] is None:
                if slot["pending"] == 0:
                    memory.pop(group_id, None)
                continue
            if record is None or raw is None:
                held = dict(slot.get("last") or {})
                if not held:
                    continue
                held.update(severity=slot["severity"], held=True)
                active.append(held)
                continue
            shown = {**record, "severity": slot["severity"], "held": False}
            slot["last"] = {key: shown[key] for key in shown if key not in ("details",)}
            active.append(shown)
        return active, first_run


def _step(slot: dict, raw: str | None) -> None:
    """Advance one group's latch by one poll."""
    current = slot["severity"]
    if current is None:
        if raw == "warning":
            slot.update(severity="warning", pending=0)
        elif raw == "watch":
            slot["pending"] += 1
            if slot["pending"] >= ENTER_POLLS:
                slot.update(severity="watch", pending=0)
        else:
            slot["pending"] = 0
        return
    if raw is None:
        slot["missing"] += 1
        slot["lower"] = 0
        if slot["missing"] >= EXIT_POLLS:
            slot.update(severity=None, missing=0, pending=0, last=None)
        return
    slot["missing"] = 0
    if SEVERITY_RANK[raw] > SEVERITY_RANK[current]:
        slot.update(severity=raw, lower=0)
    elif SEVERITY_RANK[raw] < SEVERITY_RANK[current]:
        slot["lower"] += 1
        if slot["lower"] >= DEESCALATE_POLLS:
            slot.update(severity=raw, lower=0)
    else:
        slot["lower"] = 0


def split_distant(groups: dict[str, dict], active: list[dict]) -> list[dict]:
    """Groups seen only far away, for maps and context, never for alerts."""
    active_ids = {item["id"] for item in active}
    return [record for group_id, record in groups.items() if group_id not in active_ids and record["relevance"] == "distant"]
