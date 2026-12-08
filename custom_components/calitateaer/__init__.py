"""Calitate Aer: RNMCA air quality for Home Assistant locations."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from types import MappingProxyType

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
    ConfigSubentry,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import (
    CARDS_FILE,
    CONF_ENTITY_ID,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SHOW_PANEL,
    DOMAIN,
    PANEL_PATH,
    PANEL_TAG,
    PANEL_TITLE,
    PANEL_FILE,
    PLACE_DOMAINS,
    STATIC_URL,
    SUBENTRY_LOCATION,
)
from . import model
from .coordinator import AirQualityCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
FRONTEND_DIR = Path(__file__).parent / "frontend"
DATA_STATIC = f"{DOMAIN}_static"
DATA_PANEL = f"{DOMAIN}_panel"


async def async_setup(hass: HomeAssistant, config) -> bool:
    for command in (ws_map, ws_station, ws_locations, ws_estimate, ws_history, ws_add_location):
        websocket_api.async_register_command(hass, command)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = AirQualityCoordinator(hass, entry)
    await coordinator.async_load()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.track_places()
    coordinator.track_temperature()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await _register_frontend(hass, entry)
    _reload_on_location_change(hass, entry)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if hass.data.pop(DATA_PANEL, False):
        from homeassistant.components.frontend import async_remove_panel

        async_remove_panel(hass, PANEL_PATH)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _reload_on_location_change(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when a location is added or removed (sensors follow the list).

    Options use OptionsFlowWithReload, which HA does not allow together with an
    update listener, so subentry changes are watched through the dispatcher.
    """
    known = set(entry.subentries)

    @callback
    def _changed(change: ConfigEntryChange, changed: ConfigEntry) -> None:
        if change is not ConfigEntryChange.UPDATED or changed.entry_id != entry.entry_id:
            return
        if set(changed.subentries) != known and changed.state is ConfigEntryState.LOADED:
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _changed))


async def _register_frontend(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Serve the frontend once per run; the sidebar page follows the option."""
    version = await hass.async_add_executor_job(
        lambda: max(path.stat().st_mtime_ns for path in FRONTEND_DIR.glob("*.js"))
    )
    if not hass.data.get(DATA_STATIC):
        hass.data[DATA_STATIC] = version
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths([StaticPathConfig(f"{STATIC_URL}/{version}", str(FRONTEND_DIR), True)])
        add_extra_js_url(hass, f"{STATIC_URL}/{version}/{CARDS_FILE}")

    if entry.options.get(CONF_SHOW_PANEL, True) and not hass.data.get(DATA_PANEL):
        from homeassistant.components import panel_custom

        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_PATH,
            webcomponent_name=PANEL_TAG,
            module_url=f"{STATIC_URL}/{hass.data[DATA_STATIC]}/{PANEL_FILE}",
            sidebar_title=PANEL_TITLE,
            sidebar_icon="mdi:weather-hazy",
            require_admin=False,
            config={"domain": DOMAIN},
        )
        hass.data[DATA_PANEL] = True


def _entry(hass: HomeAssistant) -> ConfigEntry | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry
    return None


def _coordinator(hass: HomeAssistant, connection, msg) -> AirQualityCoordinator | None:
    entry = _entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "Integration not set up")
        return None
    return entry.runtime_data


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/map"})
@callback
def ws_map(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Every station with its current grade, plus the saved locations."""
    if coordinator := _coordinator(hass, connection, msg):
        connection.send_result(msg["id"], coordinator.map_payload())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/station", vol.Required("station_id"): cv.string})
@callback
def ws_station(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Popup details for one station."""
    if not (coordinator := _coordinator(hass, connection, msg)):
        return
    payload = coordinator.station_payload(msg["station_id"])
    if payload is None:
        connection.send_error(msg["id"], "not_found", "Unknown station")
        return
    connection.send_result(msg["id"], payload)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/locations"})
@callback
def ws_locations(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Saved locations, for the card editors."""
    if coordinator := _coordinator(hass, connection, msg):
        connection.send_result(msg["id"], {"locations": [
            {"id": p["id"], "name": p["name"], "entity_id": p["entity_id"], "latitude": p["lat"], "longitude": p["lon"]}
            for p in coordinator.places()
        ]})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/estimate",
    vol.Exclusive("location_id", "where"): cv.string,
    vol.Exclusive("latitude", "where"): cv.latitude,
    vol.Optional("longitude"): cv.longitude,
    vol.Optional("name"): cv.string,
})
@callback
def ws_estimate(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Summary for a saved location or for any coordinates (nothing is saved).

    Uses the data already downloaded; never calls the RNMCA API.
    """
    if not (coordinator := _coordinator(hass, connection, msg)):
        return
    if "location_id" in msg:
        place = (coordinator.data or {}).get("places", {}).get(msg["location_id"])
        if place is None:
            connection.send_error(msg["id"], "not_found", "Unknown location")
            return
    elif "latitude" in msg and "longitude" in msg:
        lat, lon = float(msg["latitude"]), float(msg["longitude"])
        place = {"name": msg.get("name") or f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon, **coordinator.evaluate(lat, lon)}
    else:
        connection.send_error(msg["id"], "invalid_format", "Give location_id or latitude and longitude")
        return
    connection.send_result(msg["id"], {**coordinator.summary(place), "attribution": coordinator.attribution})


@websocket_api.require_admin
@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/locations/add",
    vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=100)),
    vol.Exclusive("entity_id", "where"): cv.entity_domain(PLACE_DOMAINS),
    vol.Exclusive("latitude", "where"): cv.latitude,
    vol.Optional("longitude"): cv.longitude,
})
@callback
def ws_add_location(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Save a new location from a card editor (admins only)."""
    entry = _entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "Integration not set up")
        return
    if "entity_id" in msg:
        data = {CONF_ENTITY_ID: msg["entity_id"]}
        unique_id = msg["entity_id"]
    elif "latitude" in msg and "longitude" in msg:
        data = {CONF_LATITUDE: float(msg["latitude"]), CONF_LONGITUDE: float(msg["longitude"])}
        unique_id = None
    else:
        connection.send_error(msg["id"], "invalid_format", "Give entity_id or latitude and longitude")
        return
    if unique_id and any(sub.unique_id == unique_id for sub in entry.subentries.values()):
        connection.send_error(msg["id"], "already_exists", "This location is already saved")
        return
    subentry = ConfigSubentry(
        data=MappingProxyType(data), subentry_type=SUBENTRY_LOCATION, title=msg["name"], unique_id=unique_id
    )
    hass.config_entries.async_add_subentry(entry, subentry)
    connection.send_result(msg["id"], {"id": subentry.subentry_id})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/history",
    vol.Exclusive("location_id", "where"): cv.string,
    vol.Exclusive("latitude", "where"): cv.latitude,
    vol.Optional("longitude"): cv.longitude,
    vol.Optional("hours", default=168): vol.All(vol.Coerce(int), vol.Range(min=1, max=192)),
})
@callback
def ws_history(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Hourly area score for a location or any coordinates, from stored data."""
    if not (coordinator := _coordinator(hass, connection, msg)):
        return
    if "location_id" in msg:
        place = (coordinator.data or {}).get("places", {}).get(msg["location_id"])
        if place is None:
            connection.send_error(msg["id"], "not_found", "Unknown location")
            return
        lat, lon = place["lat"], place["lon"]
    elif "latitude" in msg and "longitude" in msg:
        lat, lon = float(msg["latitude"]), float(msg["longitude"])
    else:
        connection.send_error(msg["id"], "invalid_format", "Give location_id or latitude and longitude")
        return
    points = model.score_series(
        coordinator.config, coordinator.history, lat, lon, coordinator.radius, int(time.time() * 1000), msg["hours"]
    )
    connection.send_result(msg["id"], {"points": points})
