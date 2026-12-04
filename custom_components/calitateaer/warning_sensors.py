"""Sensors exposing the early-warning engine per monitored point."""
from __future__ import annotations

import datetime as dt

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfTime
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_LATITUDE, CONF_LONGITUDE, attribution
from .engine.context import SEVERITY_RANK

CATEGORIES = {
    "air": {"icon": "mdi:smog", "en": "Air hazard", "ro": "Pericol aer"},
    "rain": {"icon": "mdi:weather-pouring", "en": "Rain and flood", "ro": "Ploaie si inundatii"},
    "storm": {"icon": "mdi:weather-windy", "en": "Storm", "ro": "Furtuna"},
    "heat": {"icon": "mdi:thermometer-high", "en": "Heat", "ro": "Canicula"},
    "cold": {"icon": "mdi:snowflake-alert", "en": "Cold and ice", "ro": "Ger si polei"},
    "fog": {"icon": "mdi:weather-fog", "en": "Fog", "ro": "Ceata"},
    "drought": {"icon": "mdi:water-off", "en": "Drought", "ro": "Seceta"},
    "radiation": {"icon": "mdi:radioactive", "en": "Radiation", "ro": "Radiatie"},
    "station": {"icon": "mdi:access-point-network-off", "en": "Station health", "ro": "Stare statii"},
}
STATES = ["clear", "watch", "warning"]


def overall_state(hazards: list[dict]) -> str:
    """Worst severity among hazards, or clear."""
    worst = max((SEVERITY_RANK.get(item["severity"], 0) for item in hazards), default=0)
    return STATES[worst]


def compact(item: dict) -> dict:
    """The parts of a warning worth keeping in state attributes."""
    movement = item.get("movement") or {}
    return {
        "id": item["id"],
        "category": item["category"],
        "kind": item.get("lead_kind") or item["kind"],
        "severity": item["severity"],
        "relevance": item.get("relevance"),
        "summary": item.get("summary"),
        "advice": item.get("advice"),
        "members": list(dict.fromkeys(member["kind"] for member in item.get("members", []))),
        "value": item.get("value"),
        "unit": item.get("unit"),
        "threshold": item.get("threshold"),
        "direction": item.get("direction"),
        "bearing_deg": item.get("bearing_deg"),
        "nearest_km": item.get("nearest_km"),
        "approaching": bool(movement.get("approaching")),
        "eta_minutes": movement.get("eta_minutes"),
        "arrival": _iso(movement.get("arrival_epoch")),
        "speed_kmh": movement.get("speed_kmh"),
        "heading_deg": movement.get("heading_deg"),
        "tracking_method": movement.get("method"),
        "confidence": movement.get("confidence"),
        "stations": [station["name"] for station in item.get("stations", [])[:5]],
    }


def _iso(epoch):
    """ISO timestamp for an epoch, or None."""
    if epoch is None:
        return None
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat()


class _WarningBase(CoordinatorEntity, SensorEntity):
    """Shared plumbing for early-warning sensors of one monitored point."""

    _attr_has_entity_name = False

    def __init__(self, coordinator, poi, device_info, unique_prefix, poi_name, language):
        super().__init__(coordinator)
        self.poi = poi
        self._device_info = device_info
        self._prefix = unique_prefix
        self._poi_name = poi_name
        self.language = "ro" if language == "ro" else "en"
        self._attr_attribution = attribution(language)

    @property
    def device_info(self):
        """Attach to the monitored point device."""
        return self._device_info

    @property
    def available(self):
        """Available once the engine has evaluated this point, even during API hiccups."""
        return self._result() is not None

    def _result(self):
        manager = getattr(self.coordinator, "warnings", None)
        return manager.result(self.poi) if manager else None

    def _hazards(self):
        """Active warnings after grouping and hysteresis."""
        result = self._result()
        return result.get("warnings", []) if result else []

    def _distant(self):
        """Warnings seen only far away, for context."""
        result = self._result()
        return result.get("distant", []) if result else []

    def _stale(self):
        """True while the last API update failed."""
        return not getattr(self.coordinator, "last_update_success", True)


class CategoryWarningSensor(_WarningBase):
    """Worst hazard of one category for a monitored point."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATES
    _unrecorded_attributes = frozenset({"warnings", "distant"})

    def __init__(self, coordinator, poi, device_info, unique_prefix, poi_name, language, category):
        super().__init__(coordinator, poi, device_info, unique_prefix, poi_name, language)
        self.category = category
        meta = CATEGORIES[category]
        self._attr_name = f"RNMCA {poi_name} {meta[self.language]}"
        self._attr_unique_id = f"{unique_prefix}_hazard_{category}"
        self._attr_icon = meta["icon"]
        if category == "station":
            self._attr_entity_registry_enabled_default = False

    def _mine(self):
        return [item for item in self._hazards() if item["category"] == self.category]

    @property
    def native_value(self):
        """clear, watch or warning."""
        return overall_state(self._mine())

    @property
    def extra_state_attributes(self):
        """Top hazard fields for notifications, plus every hazard of the category."""
        items = [compact(item) for item in self._mine()]
        top = items[0] if items else {}
        return {
            "summary": top.get("summary"),
            "advice": top.get("advice"),
            "relevance": top.get("relevance"),
            "direction": top.get("direction"),
            "nearest_km": top.get("nearest_km"),
            "eta_minutes": top.get("eta_minutes"),
            "approaching": top.get("approaching", False),
            "stale": self._stale(),
            "warnings": items,
            "distant": [
                compact(item) for item in self._distant() if item["category"] == self.category
            ],
        }


class NextArrivalSensor(_WarningBase):
    """Minutes until the soonest hazard heading toward the monitored point."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:timer-alert-outline"

    def __init__(self, coordinator, poi, device_info, unique_prefix, poi_name, language):
        super().__init__(coordinator, poi, device_info, unique_prefix, poi_name, language)
        self._attr_name = f"RNMCA {poi_name} " + ("Sosire pericol" if self.language == "ro" else "Hazard arrival")
        self._attr_unique_id = f"{unique_prefix}_hazard_eta"

    def _next(self):
        coming = [
            item for item in self._hazards()
            if (item.get("movement") or {}).get("approaching")
            and (item.get("movement") or {}).get("eta_minutes") is not None
        ]
        return min(coming, key=lambda item: item["movement"]["eta_minutes"], default=None)

    @property
    def native_value(self):
        """ETA in minutes, unknown when nothing is heading this way."""
        item = self._next()
        return item["movement"]["eta_minutes"] if item else None

    @property
    def extra_state_attributes(self):
        """What is coming and from where."""
        item = self._next()
        return compact(item) if item else {"summary": None}


class WarningLogSensor(_WarningBase):
    """The latest log message, with recent entries as an attribute."""

    _unrecorded_attributes = frozenset({"entries"})
    _attr_icon = "mdi:text-box-outline"

    def __init__(self, coordinator, poi, device_info, unique_prefix, poi_name, language):
        super().__init__(coordinator, poi, device_info, unique_prefix, poi_name, language)
        self._attr_name = f"RNMCA {poi_name} " + ("Jurnal avertizari" if self.language == "ro" else "Warning log")
        self._attr_unique_id = f"{unique_prefix}_warning_log"

    def _entries(self):
        manager = getattr(self.coordinator, "warnings", None)
        return manager.recent_log(self.poi, 30) if manager else []

    @property
    def available(self):
        """Available as soon as the engine is running."""
        return getattr(self.coordinator, "warnings", None) is not None

    @property
    def native_value(self):
        """Most recent message, truncated to the state length limit."""
        entries = self._entries()
        if not entries:
            return "-"
        return entries[0]["message"][:250]

    @property
    def extra_state_attributes(self):
        """Recent entries newest first, with readable times."""
        manager = getattr(self.coordinator, "warnings", None)
        return {
            "entries": [{**entry, "time": _iso(entry["time"])} for entry in self._entries()],
            "history_days": manager.history_days() if manager else 0,
            "latitude": self.poi.get(CONF_LATITUDE),
            "longitude": self.poi.get(CONF_LONGITUDE),
        }


def build_warning_sensors(coordinator, poi, device_info, unique_prefix, poi_name, language):
    """Every early-warning sensor for one monitored point.

    The radiation sensor is only created when dose-rate sensors were selected.
    """
    manager = getattr(coordinator, "warnings", None)
    categories = [
        category for category in CATEGORIES
        if category != "radiation" or (manager is not None and manager.radiation_entities)
    ]
    sensors = [
        CategoryWarningSensor(coordinator, poi, device_info, unique_prefix, poi_name, language, category)
        for category in categories
    ]
    sensors.append(NextArrivalSensor(coordinator, poi, device_info, unique_prefix, poi_name, language))
    sensors.append(WarningLogSensor(coordinator, poi, device_info, unique_prefix, poi_name, language))
    return sensors
