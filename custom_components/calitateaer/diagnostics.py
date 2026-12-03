"""Diagnostics download for CalitateAer, with credentials and locations redacted."""
from __future__ import annotations

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_LATITUDE, CONF_LONGITUDE, CONF_PASSWORD, CONF_POIS, CONF_USERNAME, DOMAIN

TO_REDACT = {CONF_USERNAME, CONF_PASSWORD, CONF_LATITUDE, CONF_LONGITUDE, "address", "poi_location"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    """Return a summary of the entry, the last poll and the early-warning state."""
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    data = {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(
                {key: value for key, value in entry.options.items() if key != CONF_POIS}, TO_REDACT
            ),
            "points_of_interest": len(entry.options.get(CONF_POIS, entry.data.get(CONF_POIS)) or []),
        }
    }
    if coordinator is None:
        return data
    data["coordinator"] = {
        "last_update_success": coordinator.last_update_success,
        "update_interval": str(coordinator.update_interval),
        "radius_km": coordinator.radius,
        "national_map": coordinator.national_map,
        "locations_nationwide": len(coordinator.all_locations),
        "stations_in_radius": len(coordinator.nearby_stations),
        "root_network_ids": coordinator.root_network_ids,
        "national_with_data": (coordinator.national_payload or {}).get("with_data_count"),
        "national_updated": (coordinator.national_payload or {}).get("updated"),
    }
    manager = getattr(coordinator, "warnings", None)
    if manager is not None:
        history = manager.history
        data["early_warning"] = {
            "language": manager.language,
            "alert_radius_km": manager.alert_radius_km,
            "radiation_sensors": len(manager.radiation_entities),
            "history_days": manager.history_days(),
            "history_stations": len(history.stations),
            "history_values": sum(len(series) for station in history.hourly.values() for series in station.values()),
            "points": {
                poi_id: {
                    "updated": result.get("updated"),
                    "raw_hazards": [item["id"] for item in result.get("hazards", [])],
                    "warnings": [
                        {"id": item["id"], "severity": item["severity"], "relevance": item.get("relevance"),
                         "held": item.get("held", False)}
                        for item in result.get("warnings", [])
                    ],
                    "distant": [item["id"] for item in result.get("distant", [])],
                }
                for poi_id, result in manager.results.items()
            },
            "stability": manager.stabilizer.to_dict(),
            "recent_log": {poi_id: entries[-20:] for poi_id, entries in manager.log.entries.items()},
        }
    return data
