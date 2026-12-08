"""Clean air yes or no per place, with the grade and limit as attributes."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import model
from .coordinator import AirQualityCoordinator
from .entity import PlaceEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coordinator: AirQualityCoordinator = entry.runtime_data
    for place_id, place in (coordinator.data or {}).get("places", {}).items():
        async_add_entities([CleanAirBinarySensor(coordinator, place_id, place["name"])], config_subentry_id=place_id)


class CleanAirBinarySensor(PlaceEntity, BinarySensorEntity):
    _attr_translation_key = "clean_air"

    def __init__(self, coordinator, zone, place_name) -> None:
        super().__init__(coordinator, zone, place_name, "clean_air")

    @property
    def current(self) -> dict:
        return self.coordinator.advice(self.place)

    @property
    def is_on(self) -> bool | None:
        return self.current["clean_air"]

    @property
    def available(self) -> bool:
        return super().available and self.current["clean_air"] is not None

    @property
    def icon(self) -> str:
        return "mdi:window-open-variant" if self.is_on else "mdi:window-closed-variant"

    @property
    def extra_state_attributes(self) -> dict:
        code = (self.place.get("grade") or {}).get("code")
        return {
            "grade": code if code in model.GRADE_KEYS else None,
            "clean_limit": self.coordinator.clean_limit(),
        }
