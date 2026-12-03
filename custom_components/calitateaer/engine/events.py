"""Event log: compares each evaluation with the previous one and explains changes."""
from __future__ import annotations

from .context import SEVERITY_RANK
from .geo import angular_difference, compass8
from .messages import LOG, REASONS, eta_text, pick, severity_label, title

MAX_ENTRIES = 200
ETA_CHANGE_FRACTION = 0.3
ETA_CHANGE_MIN_MINUTES = 30
HEADING_CHANGE_DEG = 45.0
SPEED_CHANGE_FRACTION = 0.25


class EventLog:
    """Active hazards and a rolling log of what changed, per monitored point."""

    def __init__(self, data: dict | None = None) -> None:
        data = data or {}
        self.active: dict[str, dict[str, dict]] = data.get("active", {})
        self.entries: dict[str, list[dict]] = data.get("entries", {})

    def to_dict(self) -> dict:
        """Return a JSON-serialisable snapshot."""
        return {"active": self.active, "entries": self.entries}

    def recent(self, poi_id: str, limit: int = 50) -> list[dict]:
        """Newest entries first."""
        return list(reversed(self.entries.get(poi_id, [])[-limit:]))

    def update(self, poi_id: str, hazards: list[dict], now: int, language: str = "en") -> list[dict]:
        """Record what changed since the previous evaluation and return the new entries."""
        previous = self.active.get(poi_id, {})
        current = {item["id"]: _snapshot(item) for item in hazards}
        names = {item["id"]: title(item, language) for item in hazards}
        new_entries: list[dict] = []

        for hazard_id, snap in current.items():
            old = previous.get(hazard_id)
            name = names[hazard_id]
            if old is None:
                stations = ", ".join(snap["stations"][:3]) or "-"
                new_entries.append(_entry(now, snap, "started", language, title=name, stations=stations))
                if snap["approaching"]:
                    new_entries.append(_approaching(now, snap, language, name))
                continue
            new_entries.extend(_compare(now, old, snap, language, name))

        for hazard_id, old in previous.items():
            if hazard_id not in current:
                new_entries.append(_entry(now, old, "ended", language, title=old.get("title", hazard_id)))

        for hazard_id, snap in current.items():
            snap["title"] = names[hazard_id]
        self.active[poi_id] = current
        log = self.entries.setdefault(poi_id, [])
        log.extend(new_entries)
        del log[:-MAX_ENTRIES]
        return new_entries


def _snapshot(item: dict) -> dict:
    """The fields of a hazard that the log compares between runs."""
    movement = item.get("movement") or {}
    return {
        "id": item["id"],
        "kind": item["kind"],
        "key": item["key"],
        "category": item["category"],
        "severity": item["severity"],
        "value": item.get("value"),
        "unit": item.get("unit"),
        "direction": item.get("direction"),
        "stations": [station["name"] for station in item.get("stations", [])],
        "approaching": bool(movement.get("approaching")),
        "eta_minutes": movement.get("eta_minutes"),
        "heading_deg": movement.get("heading_deg"),
        "speed_kmh": movement.get("speed_kmh"),
        "method": movement.get("method"),
        "note": movement.get("note"),
    }


def _entry(now: int, snap: dict, kind: str, language: str, **fields) -> dict:
    """Build one log entry with its localized message."""
    fields.setdefault("severity", severity_label(snap["severity"], language))
    return {
        "time": int(now),
        "hazard": snap["id"],
        "category": snap["category"],
        "event": kind,
        "severity": snap["severity"],
        "eta_minutes": snap.get("eta_minutes"),
        "message": pick(LOG[kind], language).format(**fields),
    }


def _approaching(now: int, snap: dict, language: str, name: str) -> dict:
    """Entry announcing that a hazard is heading toward the monitored point."""
    origin = (snap["heading_deg"] + 180.0) % 360.0 if snap.get("heading_deg") is not None else None
    return _entry(
        now,
        snap,
        "approaching",
        language,
        title=name,
        direction=compass8(origin) or snap.get("direction") or "?",
        speed=f"{snap['speed_kmh']:.0f}" if snap.get("speed_kmh") is not None else "?",
        eta=eta_text(snap.get("eta_minutes"), language),
    )


def _compare(now: int, old: dict, new: dict, language: str, name: str) -> list[dict]:
    """Entries describing how one hazard changed."""
    entries = []
    if new["severity"] != old["severity"]:
        kind = "escalated" if SEVERITY_RANK[new["severity"]] > SEVERITY_RANK[old["severity"]] else "eased"
        entries.append(_entry(now, new, kind, language, title=name))

    turn = None
    if old.get("heading_deg") is not None and new.get("heading_deg") is not None:
        turn = angular_difference(old["heading_deg"], new["heading_deg"])

    if new["approaching"] and not old["approaching"]:
        entries.append(_approaching(now, new, language, name))
        return entries
    if old["approaching"] and not new["approaching"]:
        reason = _reason_lost(new, turn, language)
        entries.append(_entry(now, new, "not_approaching", language, title=name, reason=reason))
        return entries

    if turn is not None and turn >= HEADING_CHANGE_DEG and not new["approaching"]:
        entries.append(
            _entry(
                now, new, "direction_changed", language, title=name,
                heading=compass8(new["heading_deg"]), old_heading=compass8(old["heading_deg"]),
            )
        )

    old_eta, new_eta = old.get("eta_minutes"), new.get("eta_minutes")
    if new["approaching"] and _eta_moved(old_eta, new_eta):
        entries.append(
            _entry(
                now, new, "eta_changed", language, title=name,
                old_eta=eta_text(old_eta, language), eta=eta_text(new_eta, language),
                reason=_reason_eta(old, new, turn, language),
            )
        )
    return entries


def _eta_moved(old_eta, new_eta) -> bool:
    """True when the ETA changed enough to be worth a log line."""
    if (old_eta is None) != (new_eta is None):
        return True
    if old_eta is None or new_eta is None:
        return False
    expected = old_eta
    difference = abs(new_eta - expected)
    return difference >= ETA_CHANGE_MIN_MINUTES and difference >= ETA_CHANGE_FRACTION * max(expected, 1)


def _reason_eta(old: dict, new: dict, turn, language: str) -> str:
    """Explain an ETA change by speed or direction, else new measurements."""
    old_speed, speed = old.get("speed_kmh"), new.get("speed_kmh")
    if old_speed and speed and abs(speed - old_speed) >= SPEED_CHANGE_FRACTION * old_speed:
        key = "slowed" if speed < old_speed else "sped_up"
        return pick(REASONS[key], language).format(old_speed=f"{old_speed:.0f}", speed=f"{speed:.0f}")
    if turn is not None and turn >= 20:
        if new.get("method") == "wind":
            return pick(REASONS["wind_shift"], language)
        return pick(REASONS["turned"], language).format(turn=f"{turn:.0f}")
    return pick(REASONS["new_data"], language)


def _reason_lost(new: dict, turn, language: str) -> str:
    """Explain why a hazard stopped heading toward the monitored point."""
    note = new.get("note")
    if note == "calm_wind":
        return pick(REASONS["calm_wind"], language)
    if note == "arrival_time_passed":
        return pick(REASONS["passed"], language)
    if note == "wind_not_toward_point" or (turn is not None and turn >= 20):
        if new.get("method") == "wind":
            return pick(REASONS["wind_shift"], language)
        return pick(REASONS["turned"], language).format(turn=f"{turn or 0:.0f}")
    return pick(REASONS["unknown"], language)
