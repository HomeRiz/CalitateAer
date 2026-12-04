"""Use Home Assistant zones as monitored points."""
from __future__ import annotations

import math

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .const import CONF_LATITUDE, CONF_LONGITUDE, CONF_POIS, DOMAIN

SAME_PLACE_KM = 0.5
ISSUE_PREFIX = "new_zone_"


def _distance_km(lat1, lon1, lat2, lon2) -> float:
    """Great-circle distance in km."""
    lat1, lon1, lat2, lon2 = (math.radians(float(value)) for value in (lat1, lon1, lat2, lon2))
    step = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(step))


def zone_poi(hass: HomeAssistant, entity_id: str) -> dict | None:
    """A monitored point built from a zone's current state, or None."""
    state = hass.states.get(entity_id)
    if state is None:
        return None
    latitude = state.attributes.get("latitude")
    longitude = state.attributes.get("longitude")
    if latitude is None or longitude is None:
        return None
    return {
        "id": f"zone_{entity_id.split('.', 1)[1]}",
        "name": state.attributes.get("friendly_name") or state.name,
        CONF_LATITUDE: latitude,
        CONF_LONGITUDE: longitude,
        "source": "zone",
        "zone": entity_id,
    }


def configured_zones(pois: list[dict]) -> list[str]:
    """Zone entity ids already used as monitored points."""
    return [poi["zone"] for poi in pois if poi.get("source") == "zone" and poi.get("zone")]


def covered(pois: list[dict], latitude, longitude) -> bool:
    """True when a point other than a zone already sits at these coordinates."""
    return any(
        poi.get("source") != "zone"
        and poi.get(CONF_LATITUDE) is not None
        and _distance_km(poi[CONF_LATITUDE], poi[CONF_LONGITUDE], latitude, longitude) < SAME_PLACE_KM
        for poi in pois
    )


def sync_zone_pois(hass: HomeAssistant, pois: list[dict], selected: list[str]) -> list[dict]:
    """Keep other points, add selected zones and drop zones that were deselected.

    Zones keep their place in the list so station sensors stay owned by the same
    point; new zones go last. A zone at the same spot as an existing point is
    skipped, so the home zone does not duplicate the Home Assistant location.
    """
    result = [poi for poi in pois if poi.get("source") != "zone" or poi.get("zone") in selected]
    present = set(configured_zones(result))
    for entity_id in selected:
        if entity_id in present:
            continue
        poi = zone_poi(hass, entity_id)
        if poi is None or covered(result, poi[CONF_LATITUDE], poi[CONF_LONGITUDE]):
            continue
        result.append(poi)
    return result


def refresh_zone_coordinates(hass: HomeAssistant, pois: list[dict]) -> list[dict]:
    """Follow zones that were moved or renamed; a deleted zone keeps its last place."""
    refreshed = []
    for poi in pois:
        if poi.get("source") == "zone" and poi.get("zone"):
            current = zone_poi(hass, poi["zone"])
            if current is not None:
                poi = {**poi, CONF_LATITUDE: current[CONF_LATITUDE], CONF_LONGITUDE: current[CONF_LONGITUDE],
                       "name": current["name"]}
        refreshed.append(poi)
    return refreshed


@callback
def async_watch_zones(hass: HomeAssistant, entry: ConfigEntry):
    """Offer each newly created zone as a monitored point through a repair."""

    @callback
    def handle(event: Event) -> None:
        entity_id = event.data.get("entity_id", "")
        if not entity_id.startswith("zone."):
            return
        issue_id = f"{ISSUE_PREFIX}{entry.entry_id}_{entity_id.split('.', 1)[1]}"
        if event.data.get("action") == "remove":
            ir.async_delete_issue(hass, DOMAIN, issue_id)
            return
        if event.data.get("action") != "create":
            return
        hass.loop.call_later(2, offer, entity_id, issue_id)

    @callback
    def offer(entity_id: str, issue_id: str) -> None:
        pois = entry.options.get(CONF_POIS, entry.data.get(CONF_POIS)) or []
        poi = zone_poi(hass, entity_id)
        if poi is None or entity_id in configured_zones(pois) or covered(pois, poi[CONF_LATITUDE], poi[CONF_LONGITUDE]):
            return
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="new_zone",
            translation_placeholders={"zone": poi["name"]},
            data={"entry_id": entry.entry_id, "zone": entity_id},
        )

    return hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, handle)
