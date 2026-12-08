"""Hourly polling, history storage and the snapshot the sensors read."""
from __future__ import annotations

import logging
import math
import time
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util.unit_conversion import TemperatureConverter

from . import model
from .api import ApiError, AuthError, RnmcaApi, locations_data
from .const import (
    CONF_PASSWORD,
    CONF_RADIUS,
    CONF_USERNAME,
    CONF_CLEAN_LIMIT,
    CONF_COLD_BELOW,
    CONF_HOT_ABOVE,
    CONF_TEMPERATURE_ENTITY,
    CONF_ENTITY_ID,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    SUBENTRY_LOCATION,
    CONFIG_MAX_AGE_SECONDS,
    DEFAULT_CLEAN_LIMIT,
    DEFAULT_COLD_BELOW,
    DEFAULT_HOT_ABOVE,
    DEFAULT_RADIUS,
    DOMAIN,
    MIN_FETCH_SECONDS,
    POLL_SECONDS,
    SEED_RETRY_SECONDS,
    attribution,
)

_LOGGER = logging.getLogger(__name__)
STORE_VERSION = 1


class AirQualityCoordinator(DataUpdateCoordinator):
    """Fetches once an hour and keeps 8 days of hourly indexes per station."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.api = RnmcaApi(hass, entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD])
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.config: dict = {}
        self.config_time = 0.0
        self.history: dict = model.empty_history()
        self.last_fetch = 0.0
        self.seed_attempt = 0.0
        self.seeded = False
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=POLL_SECONDS))

    @property
    def radius(self) -> float:
        return float(self.entry.options.get(CONF_RADIUS, self.entry.data.get(CONF_RADIUS, DEFAULT_RADIUS)))

    @property
    def attribution(self) -> str:
        return attribution(self.hass.config.language)

    def _option_number(self, key: str, default: int) -> int:
        try:
            return int(self.entry.options.get(key, default))
        except (TypeError, ValueError):
            return default

    def clean_limit(self) -> int:
        return min(max(self._option_number(CONF_CLEAN_LIMIT, DEFAULT_CLEAN_LIMIT), 1), 3)

    def cold_below(self) -> int:
        return self._option_number(CONF_COLD_BELOW, DEFAULT_COLD_BELOW)

    def hot_above(self) -> int:
        return self._option_number(CONF_HOT_ABOVE, DEFAULT_HOT_ABOVE)

    def outdoor_temperature(self) -> float | None:
        entity_id = self.entry.options.get(CONF_TEMPERATURE_ENTITY)
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is None:
            return None
        if entity_id.startswith("weather."):
            raw, unit = state.attributes.get("temperature"), state.attributes.get("temperature_unit")
        else:
            raw, unit = state.state, state.attributes.get("unit_of_measurement")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(value):
            return None
        if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
            value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        return round(value, 1)

    def advice(self, place: dict) -> dict:
        temperature = self.outdoor_temperature()
        result = model.airing_advice(
            (place.get("grade") or {}).get("code"),
            self.clean_limit(), temperature, self.cold_below(), self.hot_above(),
        )
        return {**result, "outdoor_temperature": temperature}

    def locations(self) -> list:
        """Saved locations (config subentries) in the order they were added."""
        return [sub for sub in self.entry.subentries.values() if sub.subentry_type == SUBENTRY_LOCATION]

    def places(self) -> list[dict]:
        """Saved locations with their current coordinates.

        A location is a zone, person or phone (follows its state) or a fixed pin.
        A person or phone without GPS right now still gets its sensors.
        """
        out = []
        for sub in self.locations():
            entity_id = sub.data.get(CONF_ENTITY_ID)
            lat, lon = sub.data.get(CONF_LATITUDE), sub.data.get(CONF_LONGITUDE)
            if entity_id:
                state = self.hass.states.get(entity_id)
                attrs = state.attributes if state else {}
                lat, lon = attrs.get("latitude"), attrs.get("longitude")
            out.append({
                "id": sub.subentry_id,
                "name": sub.title,
                "entity_id": entity_id,
                "lat": float(lat) if lat is not None else None,
                "lon": float(lon) if lon is not None else None,
            })
        return out

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        self.config = stored.get("config") or {}
        self.config_time = stored.get("config_time", 0)
        self.history = stored.get("history") or model.empty_history()
        self.last_fetch = stored.get("last_fetch", 0)
        self.seed_attempt = stored.get("seed_attempt", 0)
        self.seeded = stored.get("seeded", False)

    def _save(self) -> None:
        self._store.async_delay_save(
            lambda: {
                "config": self.config,
                "config_time": self.config_time,
                "history": self.history,
                "last_fetch": self.last_fetch,
                "seed_attempt": self.seed_attempt,
                "seeded": self.seeded,
            },
            10,
        )

    async def _async_update_data(self) -> dict:
        now = time.time()
        try:
            if not self.config or now - self.config_time > CONFIG_MAX_AGE_SECONDS:
                raw = await self.api.config()
                parsed = model.parse_config(raw, int(now * 1000))
                if parsed["stations"]:
                    self.config, self.config_time = parsed, now
            if not self.config:
                raise UpdateFailed("RNMCA configuration has no stations")

            if now - self.last_fetch >= MIN_FETCH_SECONDS:
                await self._fetch_recent(now)
                self.last_fetch = now
            else:
                _LOGGER.debug("Last answer is %s s old, not calling the API", int(now - self.last_fetch))

            if not self.seeded and now - self.seed_attempt >= SEED_RETRY_SECONDS:
                await self._seed(now)
        except AuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ApiError as err:
            if not self.history.get("stations"):
                raise UpdateFailed(str(err)) from err
            _LOGGER.warning("RNMCA request failed, showing stored data: %s", err)

        model.prune(self.history, int(now * 1000))
        self._save()
        due = self.last_fetch + POLL_SECONDS - time.time()
        self.update_interval = timedelta(seconds=max(300, due))
        return self.snapshot()

    async def _fetch_recent(self, now: float) -> None:
        newest = model.newest_hour(self.history)
        gap_hours = (now * 1000 - newest) / model.HOUR_MS if newest else None
        interval = "3h" if gap_hours is not None and gap_hours < 3 else "24h"
        for root in self.config.get("roots") or []:
            raw = await self.api.recent(root, interval)
            written = model.ingest_recent(self.history, locations_data(raw), self.config)
            _LOGGER.debug("Network %s (%s): %s hourly entries", root, interval, written)

    async def _seed(self, now: float) -> None:
        """Fill the last 7 days once from the AQI history endpoint (about 2 calls)."""
        self.seed_attempt = now
        end_ms = int(now * 1000) // model.HOUR_MS * model.HOUR_MS
        start_ms = end_ms - model.HISTORY_DAYS * model.DAY_HOURS * model.HOUR_MS
        try:
            data = await self.api.index_history(list(self.config["stations"]), start_ms, end_ms)
        except ApiError as err:
            _LOGGER.warning("Could not load 7 days of history, will retry tomorrow: %s", err)
            return
        written = model.ingest_index_history(self.history, data, self.config)
        self.seeded = written > 0
        _LOGGER.info("Loaded %s hourly entries of 7-day history", written)

    def evaluate(self, lat, lon, now_ms: int | None = None) -> dict:
        """Area estimate, nearest station state and recent days for a point."""
        now_ms = now_ms or int(time.time() * 1000)
        stations = self.config.get("stations", {})
        estimate = model.area_estimate(self.config, self.history, lat, lon, self.radius, now_ms)
        official = (
            model.place_grade(self.config, self.history, lat, lon, self.radius, now_ms)
            if lat is not None else {"station": None, "distance": None, "code": None, "time": None, "dominant": None}
        )
        if estimate["code"] is not None:
            nearest_distance, nearest = estimate["stations"][0]
            grade = {
                "code": estimate["code"],
                "score": estimate["score"],
                "time": estimate["time"],
                "dominant": estimate["dominant"],
                "station": nearest,
                "distance": nearest_distance,
                "method": "estimate",
            }
        else:
            grade = {**official, "score": None, "method": "nearest"}
        station = stations.get(grade["station"] or "")
        hist = self.history.get("stations", {}).get(grade["station"] or "")
        days = model.station_days(hist, station, self.config, now_ms) if station else []
        return {
            "grade": grade,
            "official": official,
            "used": [
                {"code": stations[sid]["code"], "name": stations[sid]["name"], "distance": d}
                for d, sid in estimate["stations"] if sid in stations
            ],
            "station": station,
            "days": days,
            "trend": model.trend(days[-1]["code"], days[-2]["code"]) if len(days) >= 2 else "unknown",
            "pollutants": estimate["pollutants"],
        }

    def snapshot(self) -> dict:
        now_ms = int(time.time() * 1000)
        places = {place["id"]: {**place, **self.evaluate(place["lat"], place["lon"], now_ms)} for place in self.places()}
        return {"time": now_ms, "places": places}

    def summary(self, place: dict) -> dict:
        """What the summary card and the grade sensor show for a place."""
        return {**model.summary(place), **self.advice(place)}

    def track_temperature(self) -> None:
        """Refresh the advice when the outdoor temperature entity changes (no API call)."""
        entity_id = self.entry.options.get(CONF_TEMPERATURE_ENTITY)
        if not entity_id:
            return

        @callback
        def _changed(event) -> None:
            self.async_update_listeners()

        self.entry.async_on_unload(async_track_state_change_event(self.hass, [entity_id], _changed))

    def track_places(self) -> None:
        """Recompute (no API call) when a tracked person or phone moves."""
        movers = [
            sub.data[CONF_ENTITY_ID] for sub in self.locations()
            if sub.data.get(CONF_ENTITY_ID) and not sub.data[CONF_ENTITY_ID].startswith("zone.")
        ]
        if not movers:
            return
        self._positions = {}

        @callback
        def _moved(event) -> None:
            new = event.data.get("new_state")
            if new is None or not self.config:
                return
            pos = (new.attributes.get("latitude"), new.attributes.get("longitude"))
            old = self._positions.get(new.entity_id)
            if old and None not in old and None not in pos and model.haversine_km(*old, *pos) < 0.2:
                return
            self._positions[new.entity_id] = pos
            self.data = self.snapshot()
            self.async_update_listeners()

        self.entry.async_on_unload(async_track_state_change_event(self.hass, movers, _moved))

    def map_payload(self) -> dict:
        places = [
            {"id": p["id"], "name": p["name"], "lat": p["lat"], "lon": p["lon"],
             "station": (p["grade"] or {}).get("station")}
            for p in (self.data or {}).get("places", {}).values() if p["lat"] is not None
        ]
        return model.map_payload(self.config, self.history, int(time.time() * 1000), places, self.attribution)

    def station_payload(self, station_id: str) -> dict | None:
        return model.station_payload(self.config, self.history, station_id, int(time.time() * 1000), self.attribution)
