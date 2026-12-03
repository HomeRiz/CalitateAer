"""Connects the early-warning engine to Home Assistant: storage, evaluation and events."""
from __future__ import annotations

import logging
import time

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    CONF_ALERT_RADIUS,
    CONF_LANGUAGE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIATION_ENTITIES,
    DEFAULT_ALERT_RADIUS,
    DEFAULT_LANGUAGE,
    DOMAIN,
)
from .engine.detectors_radiation import to_usvh
from .engine.events import EventLog, should_notify
from .engine.geo import distance_km
from .engine.history import History
from .engine.messages import advice, summary
from .engine.runner import evaluate
from .engine.stability import Stabilizer, build_groups, split_distant

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY_SECONDS = 120
HISTORY_MARGIN_KM = 50
EVENT_TYPE = f"{DOMAIN}_warning"
ENGINE_LANGUAGES = {"en", "ro"}


class EarlyWarningManager:
    """Keeps local history, evaluates hazards per monitored point and logs changes."""

    def __init__(self, hass: HomeAssistant, entry, pois: list[dict], radius_km: float) -> None:
        self.hass = hass
        self.entry = entry
        self.pois = pois
        self.radius_km = float(radius_km)
        language = entry.options.get(CONF_LANGUAGE, entry.data.get(CONF_LANGUAGE, DEFAULT_LANGUAGE))
        self.language = language if language in ENGINE_LANGUAGES else "en"
        self.alert_radius_km = float(
            entry.options.get(CONF_ALERT_RADIUS, entry.data.get(CONF_ALERT_RADIUS, DEFAULT_ALERT_RADIUS))
        )
        self.radiation_entities = list(
            entry.options.get(CONF_RADIATION_ENTITIES, entry.data.get(CONF_RADIATION_ENTITIES, [])) or []
        )
        self.history = History()
        self.log = EventLog()
        self.stabilizer = Stabilizer()
        self.results: dict[str, dict] = {}
        self._store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.early_warning")

    @property
    def has_history(self) -> bool:
        """True once at least one reading was stored."""
        return self.history.first_seen is not None

    async def async_load(self) -> None:
        """Restore history and the event log from Home Assistant storage."""
        stored = await self._store.async_load()
        if stored:
            self.history = History(stored.get("history"))
            self.log = EventLog(stored.get("log"))
            self.stabilizer = Stabilizer(stored.get("stability"))

    async def async_process(self, locations_data: list[dict], all_locations: dict) -> None:
        """Store new readings, evaluate every monitored point and announce changes."""
        now = int(time.time())
        radiation = self._radiation_readings(now)
        new_entries = await self.hass.async_add_executor_job(
            self._process, locations_data, all_locations, radiation, now
        )
        for poi_id, entry in new_entries:
            if should_notify(entry):
                self.hass.bus.async_fire(EVENT_TYPE, {"monitored_point": poi_id, **entry})
        self._store.async_delay_save(self._data_to_save, SAVE_DELAY_SECONDS)

    def _process(self, locations_data, all_locations, radiation, now):
        """Blocking part of the update, run in the executor."""
        for location_data in locations_data or []:
            location_id = location_data.get("locationId", location_data.get("id"))
            info = all_locations.get(location_id) or {}
            if not self._is_relevant(info.get("latitude"), info.get("longitude")):
                continue
            self.history.set_station(
                location_id,
                info.get("name") or info.get("label"),
                info.get("latitude"),
                info.get("longitude"),
                info.get("code") or info.get("name"),
            )
            self.history.ingest_location(location_id, location_data)

        for station_id, name, lat, lon, value in radiation:
            self.history.set_station(station_id, name, lat, lon)
            self.history.add(station_id, "dose", now - now % 3600, value)

        self.history.prune(now)

        new_entries = []
        for poi_id, poi in self._poi_items():
            hazards = evaluate(
                self.history,
                float(poi[CONF_LATITUDE]),
                float(poi[CONF_LONGITUDE]),
                now,
                self.radius_km,
                self.language,
            )
            groups = build_groups(hazards, self.alert_radius_km)
            for record in groups.values():
                record["summary"] = summary(record, self.language)
                record["advice"] = advice(record, self.language)
            warnings, first_run = self.stabilizer.apply(poi_id, groups)
            entries = self.log.update(poi_id, warnings, now, self.language, initial=first_run)
            self.results[poi_id] = {
                "hazards": hazards,
                "warnings": warnings,
                "distant": split_distant(groups, warnings),
                "updated": now,
            }
            new_entries.extend((poi_id, entry) for entry in entries)
        return new_entries

    def result(self, poi: dict) -> dict | None:
        """Latest evaluation for a monitored point, or None before the first run."""
        return self.results.get(poi_key(poi))

    def recent_log(self, poi: dict, limit: int = 30) -> list[dict]:
        """Newest log entries for a monitored point."""
        return self.log.recent(poi_key(poi), limit)

    def history_days(self) -> float:
        """Days of local history collected."""
        return round(self.history.history_days(int(time.time())), 2)

    def _poi_items(self):
        """Monitored points that have coordinates."""
        for poi in self.pois:
            if poi.get(CONF_LATITUDE) is None or poi.get(CONF_LONGITUDE) is None:
                continue
            yield poi_key(poi), poi

    def _is_relevant(self, lat, lon) -> bool:
        """Keep history only for stations near some monitored point."""
        if lat is None or lon is None:
            return False
        limit = self.radius_km + HISTORY_MARGIN_KM
        return any(
            distance_km(float(poi[CONF_LATITUDE]), float(poi[CONF_LONGITUDE]), float(lat), float(lon)) <= limit
            for _, poi in self._poi_items()
        )

    def _radiation_readings(self, now):
        """Read the dose-rate sensors the user selected, converted to µSv/h."""
        readings = []
        for entity_id in self.radiation_entities:
            state = self.hass.states.get(entity_id)
            if state is None:
                continue
            value = to_usvh(state.state, state.attributes.get("unit_of_measurement"))
            if value is None:
                continue
            lat = state.attributes.get("latitude", self.hass.config.latitude)
            lon = state.attributes.get("longitude", self.hass.config.longitude)
            name = state.attributes.get("friendly_name") or entity_id
            readings.append((f"rad:{entity_id}", name, lat, lon, value))
        return readings

    def _data_to_save(self) -> dict:
        """Snapshot written to storage."""
        return {
            "history": self.history.to_dict(),
            "log": self.log.to_dict(),
            "stability": self.stabilizer.to_dict(),
        }

    async def async_remove(self) -> None:
        """Delete stored history when the integration is removed."""
        await self._store.async_remove()


def poi_key(poi: dict) -> str:
    """Stable identifier of a monitored point inside the engine."""
    return str(poi.get("id") or poi.get("name") or "primary")
