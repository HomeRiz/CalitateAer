"""Shared base for the entities of one saved place."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import AirQualityCoordinator


class PlaceEntity(CoordinatorEntity[AirQualityCoordinator]):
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
