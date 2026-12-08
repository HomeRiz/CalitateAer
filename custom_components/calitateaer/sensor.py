"""Sensors per place: air quality grade, trend and pollutant values."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import model
from .const import DOMAIN, NAME
from .coordinator import AirQualityCoordinator

POLLUTANT_CLASSES = {
    "pm25": SensorDeviceClass.PM25,
    "pm10": SensorDeviceClass.PM10,
    "no2": SensorDeviceClass.NITROGEN_DIOXIDE,
    "o3": SensorDeviceClass.OZONE,
    "so2": SensorDeviceClass.SULPHUR_DIOXIDE,
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: AirQualityCoordinator = entry.runtime_data
    for place_id, place in (coordinator.data or {}).get("places", {}).items():
        entities: list[SensorEntity] = [
            GradeSensor(coordinator, place_id, place["name"]),
            TrendSensor(coordinator, place_id, place["name"]),
        ]
        keys = list(dict.fromkeys([*model.POLLUTANT_ORDER[:5], *place.get("pollutants", {})]))
        entities += [PollutantSensor(coordinator, place_id, place["name"], key) for key in keys]
        async_add_entities(entities, config_subentry_id=place_id)


class _PlaceEntity(CoordinatorEntity[AirQualityCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: AirQualityCoordinator, zone: str, place_name: str, key: str) -> None:
        super().__init__(coordinator)
        self._place_id = zone
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{zone}_{key}"
        self._attr_attribution = coordinator.attribution
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.entry.entry_id}_{zone}")},
            name=place_name,
            manufacturer="RNMCA data (calitateaer.ro)",
            model=NAME,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def place(self) -> dict:
        return (self.coordinator.data or {}).get("places", {}).get(self._place_id) or {}

    @property
    def available(self) -> bool:
        return super().available and bool(self.place)


class GradeSensor(_PlaceEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = model.STATES
    _attr_translation_key = "grade"
    _attr_icon = "mdi:air-filter"

    def __init__(self, coordinator, zone, place_name) -> None:
        super().__init__(coordinator, zone, place_name, "grade")

    @property
    def native_value(self) -> str:
        return model.grade_key((self.place.get("grade") or {}).get("code"))

    @property
    def extra_state_attributes(self) -> dict:
        attrs = model.summary(self.place)
        attrs.pop("name")
        attrs.pop("state")
        attrs.pop("trend")
        return attrs


class TrendSensor(_PlaceEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = model.TRENDS
    _attr_translation_key = "trend"
    _attr_icon = "mdi:chart-line"

    def __init__(self, coordinator, zone, place_name) -> None:
        super().__init__(coordinator, zone, place_name, "trend")

    @property
    def native_value(self) -> str:
        return self.place.get("trend", "unknown")

    @property
    def extra_state_attributes(self) -> dict:
        days = self.place.get("days") or []
        return {
            "days": [
                {"date": day["date"], "grade": day["code"] if day["code"] in model.GRADE_KEYS else None,
                 "state": model.grade_key(day["code"])}
                for day in days
            ],
            "today": model.grade_key(days[-1]["code"]) if days else None,
            "yesterday": model.grade_key(days[-2]["code"]) if len(days) > 1 else None,
            "station": (self.place.get("station") or {}).get("name"),
            "calculated": True,
        }


class PollutantSensor(_PlaceEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, zone, place_name, key) -> None:
        super().__init__(coordinator, zone, place_name, key)
        self._key = key
        self._attr_translation_key = key if key in model.LABELS else None
        if self._attr_translation_key is None:
            self._attr_name = model.param_label(key)
        self._attr_device_class = POLLUTANT_CLASSES.get(key)
        self._attr_native_unit_of_measurement = "mg/m³" if key == "co" else "µg/m³"
        self._attr_suggested_display_precision = 1

    @property
    def reading(self) -> dict | None:
        return self.place.get("pollutants", {}).get(self._key)

    @property
    def native_value(self):
        reading = self.reading
        return reading["value"] if reading else None

    @property
    def extra_state_attributes(self) -> dict:
        reading = self.reading or {}
        stations = self.coordinator.config.get("stations", {})
        station = stations.get(reading.get("station") or "") or {}
        code = reading.get("code")
        return {
            "grade": code if code in model.GRADE_KEYS else None,
            "stations_used": [
                {"station": (stations.get(item["station"]) or {}).get("code"), "distance_km": item["distance"],
                 "value": item["value"], "weight": item["weight"]}
                for item in reading.get("stations") or []
            ],
            "state": model.grade_key(code) if reading else model.MISSING_KEY,
            "station": station.get("name"),
            "distance_km": reading.get("distance"),
            "measured_at": model.iso(reading.get("time")),
        }
