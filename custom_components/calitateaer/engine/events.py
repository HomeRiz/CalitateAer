"""Event log: compares each evaluation with the previous one and explains changes.

Every entry carries an importance so automations can stay quiet:
major  - a warning starts or escalates, something arrives within 3 hours,
         or a warning is over (all clear)
minor  - a watch starts, eases or ends
info   - ETA, course and other context changes
"""
from __future__ import annotations

from .context import SEVERITY_RANK
from .geo import angular_difference, compass8
from .messages import LOG, REASONS, advice, eta_text, pick, severity_label, title

MAX_ENTRIES = 200
LOG_VERSION = 2
HEADING_CHANGE_DEG = 45.0
SPEED_CHANGE_FRACTION = 0.25
MAJOR_ETA_MINUTES = 180
ETA_BANDS = (60, 180, 360)
IMPORTANCE_RANK = {"info": 0, "minor": 1, "major": 2}


def eta_band(minutes) -> int | None:
    """0 = within an hour, 1 = 1-3 h, 2 = 3-6 h, 3 = later; None when unknown."""
    if minutes is None:
        return None
    for index, limit in enumerate(ETA_BANDS):
        if minutes <= limit:
            return index
    return len(ETA_BANDS)


class EventLog:
    """Active warnings and a rolling log of what changed, per monitored point."""

    def __init__(self, data: dict | None = None) -> None:
        data = data or {}
        current = data.get("version") == LOG_VERSION
        self.active: dict[str, dict[str, dict]] = data.get("active", {}) if current else {}
        self.entries: dict[str, list[dict]] = data.get("entries", {})

    def to_dict(self) -> dict:
        """Return a JSON-serialisable snapshot."""
        return {"version": LOG_VERSION, "active": self.active, "entries": self.entries}

    def recent(self, poi_id: str, limit: int = 50) -> list[dict]:
        """Newest entries first."""
        return list(reversed(self.entries.get(poi_id, [])[-limit:]))

    def update(self, poi_id: str, warnings: list[dict], now: int, language: str = "en", initial: bool = False) -> list[dict]:
        """Record what changed since the previous evaluation and return the new entries."""
        previous = self.active.get(poi_id, {})
        current = {item["id"]: _snapshot(item, now, language) for item in warnings}
        new_entries: list[dict] = []

        for hazard_id, snap in current.items():
            old = previous.get(hazard_id)
            if old is None:
                new_entries.extend(_started(now, snap, language))
            else:
                new_entries.extend(_compare(now, old, snap, language))

        for hazard_id, old in previous.items():
            if hazard_id not in current:
                kind = "all_clear" if old["severity"] == "warning" else "ended"
                importance = "major" if kind == "all_clear" else "minor"
                new_entries.append(_entry(now, old, kind, language, importance, title=old["title"]))

        for entry in new_entries:
            entry["initial"] = initial
        self.active[poi_id] = current
        log = self.entries.setdefault(poi_id, [])
        log.extend(new_entries)
        del log[:-MAX_ENTRIES]
        return new_entries


def _snapshot(item: dict, now: int, language: str) -> dict:
    """The fields of a warning that the log compares between runs."""
    movement = item.get("movement") or {}
    return {
        "id": item["id"],
        "kind": item["kind"],
        "key": item["key"],
        "group": item.get("group"),
        "category": item["category"],
        "severity": item["severity"],
        "relevance": item.get("relevance", "distant"),
        "value": item.get("value"),
        "unit": item.get("unit"),
        "direction": item.get("direction"),
        "summary": item.get("summary"),
        "stations": [station["name"] for station in item.get("stations", [])],
        "approaching": bool(movement.get("approaching")),
        "eta_minutes": movement.get("eta_minutes"),
        "heading_deg": movement.get("heading_deg"),
        "speed_kmh": movement.get("speed_kmh"),
        "confidence": movement.get("confidence"),
        "method": movement.get("method"),
        "note": movement.get("note"),
        "time": int(now),
        "title": title(item, language),
        "advice": advice(item, language),
    }


def _entry(now: int, snap: dict, kind: str, language: str, importance: str, **fields) -> dict:
    """Build one log entry with its localized message."""
    fields.setdefault("severity", severity_label(snap["severity"], language))
    return {
        "time": int(now),
        "hazard": snap["id"],
        "group": snap.get("group"),
        "category": snap["category"],
        "event": kind,
        "importance": importance,
        "severity": snap["severity"],
        "relevance": snap.get("relevance"),
        "eta_minutes": snap.get("eta_minutes"),
        "summary": snap.get("summary"),
        "advice": snap.get("advice"),
        "message": pick(LOG[kind], language).format(**fields),
    }


def _started(now: int, snap: dict, language: str) -> list[dict]:
    """Entries for a warning that was not active before."""
    importance = "major" if snap["severity"] == "warning" else "minor"
    if snap["category"] == "station":
        importance = "info"
    if snap["relevance"] == "here":
        return [_entry(now, snap, "here", language, importance, title=snap["title"], detail=_detail(snap))]
    entries = [
        _entry(now, snap, "started", language, importance, title=snap["title"],
               stations=", ".join(snap["stations"][:3]) or "-")
    ]
    if snap["approaching"]:
        entries.append(_approaching(now, snap, language))
    return entries


def _detail(snap: dict) -> str:
    """Short 'value at stations' text for a warning."""
    parts = []
    if snap.get("value") is not None and snap.get("unit"):
        parts.append(f"{snap['value']:g} {snap['unit']}")
    if snap["stations"]:
        parts.append(", ".join(snap["stations"][:3]))
    return ", ".join(parts) or "-"


def _approach_importance(snap: dict) -> str:
    """Major when the warning is close in time and the estimate is reasonably sure."""
    eta = snap.get("eta_minutes")
    if eta is not None and eta <= MAJOR_ETA_MINUTES and (snap.get("confidence") or 0) >= 0.4:
        return "major" if snap["severity"] == "warning" else "minor"
    return "info"


def _approaching(now: int, snap: dict, language: str) -> dict:
    """Entry announcing that a warning is heading toward the monitored point."""
    origin = (snap["heading_deg"] + 180.0) % 360.0 if snap.get("heading_deg") is not None else None
    return _entry(
        now,
        snap,
        "approaching",
        language,
        _approach_importance(snap),
        title=snap["title"],
        direction=compass8(origin) or snap.get("direction") or "?",
        speed=f"{snap['speed_kmh']:.0f}" if snap.get("speed_kmh") is not None else "?",
        eta=eta_text(snap.get("eta_minutes"), language),
    )


def _compare(now: int, old: dict, new: dict, language: str) -> list[dict]:
    """Entries describing how one warning changed."""
    name = new["title"]
    entries = []
    if new["severity"] != old["severity"]:
        up = SEVERITY_RANK[new["severity"]] > SEVERITY_RANK[old["severity"]]
        importance = "major" if up and new["severity"] == "warning" else "minor"
        entries.append(_entry(now, new, "escalated" if up else "eased", language, importance, title=name))

    if new["relevance"] == "here" and old["relevance"] != "here":
        entries.append(_entry(now, new, "here", language, "major" if new["severity"] == "warning" else "minor",
                              title=name, detail=_detail(new)))
        return entries
    if new["relevance"] == "here":
        return entries

    turn = None
    if old.get("heading_deg") is not None and new.get("heading_deg") is not None:
        turn = angular_difference(old["heading_deg"], new["heading_deg"])

    if new["approaching"] and not old["approaching"]:
        entries.append(_approaching(now, new, language))
        return entries
    if old["approaching"] and not new["approaching"]:
        entries.append(_entry(now, new, "not_approaching", language, "info", title=name,
                              reason=_reason_lost(new, turn, language)))
        return entries

    if turn is not None and turn >= HEADING_CHANGE_DEG and not new["approaching"]:
        entries.append(
            _entry(now, new, "direction_changed", language, "info", title=name,
                   heading=compass8(new["heading_deg"]), old_heading=compass8(old["heading_deg"]))
        )

    if new["approaching"]:
        expected = None
        if old.get("eta_minutes") is not None:
            elapsed = max(0, (new["time"] - old.get("time", new["time"])) / 60.0)
            expected = max(0, old["eta_minutes"] - elapsed)
        old_band, new_band = eta_band(expected), eta_band(new.get("eta_minutes"))
        if old_band != new_band:
            closer = new_band is not None and (old_band is None or new_band < old_band)
            importance = _approach_importance(new) if closer else "info"
            entries.append(
                _entry(now, new, "eta_changed", language, importance, title=name,
                       old_eta=eta_text(expected, language), eta=eta_text(new.get("eta_minutes"), language),
                       reason=_reason_eta(old, new, turn, language))
            )
    return entries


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
    """Explain why a warning stopped heading toward the monitored point."""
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


def should_notify(entry: dict, minimum: str = "minor") -> bool:
    """True when an entry is important enough to fire as an event."""
    if entry.get("initial") or entry.get("category") == "station":
        return False
    return IMPORTANCE_RANK.get(entry.get("importance"), 0) >= IMPORTANCE_RANK[minimum]
