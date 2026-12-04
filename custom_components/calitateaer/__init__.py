"""The RNMCA Air Quality integration."""
import logging
import math
import re
import time
from datetime import timedelta
from pathlib import Path
import aiohttp
import async_timeout

from homeassistant.config_entries import ConfigEntry
import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from .zones import async_watch_zones, refresh_zone_coordinates
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.const import Platform

from .const import (
    API_BASE_URL,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_NATIONAL_MAP,
    CONF_PASSWORD,
    CONF_POIS,
    CONF_RADIUS,
    RADIUS_ALL,
    CONF_LANGUAGE,
    DEFAULT_LANGUAGE,
    attribution,
    CONF_USERNAME,
    DEFAULT_NATIONAL_MAP,
    DEFAULT_RECENT_INTERVAL_CODE,
    DEFAULT_RECENT_POLL_HOURS,
    DOMAIN,
    ROOT_NETWORK_ID,
    SEED_INTERVAL_CODE,
)
from .early_warning import EarlyWarningManager
from .national import build_national_payload

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = "/calitateaer/calitateaer-warning-map.js"
MIN_FETCH_SECONDS = 55 * 60
BACKFILL_AFTER_HOURS = 4
CARD_FILE = Path(__file__).parent / "frontend" / "calitateaer-warning-map.js"

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate the great circle distance in kilometers."""
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return float('inf')
    try:
        lat1 = float(lat1)
        lon1 = float(lon1)
        lat2 = float(lat2)
        lon2 = float(lon2)
    except (TypeError, ValueError):
        return float('inf')
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) * math.sin(dlat / 2) +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) * math.sin(dlon / 2))
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the warning map card and load it in the frontend once."""
    if hass.data.get(f"{DOMAIN}_card") or not CARD_FILE.exists():
        return
    hass.data[f"{DOMAIN}_card"] = True
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(CARD_FILE), True)])
        version = CARD_FILE.stat().st_mtime_ns
        add_extra_js_url(hass, f"{CARD_URL}?v={version}")
    except Exception:
        _LOGGER.warning("Could not register the CalitateAer warning map card", exc_info=True)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Turn on the station sensors that older versions created disabled."""
    if entry.version == 1 and entry.minor_version < 2:
        registry = er.async_get(hass)
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
            if entity.disabled_by is not er.RegistryEntryDisabler.INTEGRATION:
                continue
            if "mobil" in (entity.original_name or "").lower():
                continue
            if "_hazard_" in entity.unique_id:
                continue
            registry.async_update_entity(entity.entity_id, disabled_by=None)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    if entry.version == 1 and entry.minor_version < 3:
        _relabel_irradiance_statistics(hass, entry)
        hass.config_entries.async_update_entry(entry, minor_version=3)
    return True


def _relabel_irradiance_statistics(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Relabel stored solar statistics from W/m2 to W/m², the same unit spelled the HA way.

    Without this, Home Assistant asks every user to fix the unit by hand after 1.6.0.
    """
    if "recorder" not in hass.config.components:
        return
    try:
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder import statistics as recorder_statistics
    except ImportError:
        return
    unit = "W/m²"
    converter = getattr(recorder_statistics, "STATISTIC_UNIT_TO_UNIT_CONVERTER", {}).get(unit)
    unit_class = converter.UNIT_CLASS if converter is not None else None
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == "sensor" and entity.original_device_class == "irradiance":
            try:
                try:
                    recorder_statistics.async_update_statistics_metadata(
                        hass, entity.entity_id, new_unit_class=unit_class, new_unit_of_measurement=unit
                    )
                except TypeError:
                    get_instance(hass).async_update_statistics_metadata(
                        entity.entity_id, new_unit_of_measurement=unit
                    )
            except Exception as err:  # noqa: BLE001 - never block setup over statistics
                _LOGGER.debug("Could not relabel statistics of %s: %s", entity.entity_id, err)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up RNMCA Air Quality from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    await _async_register_card(hass)

    coordinator = CalitateAerCoordinator(hass, entry)
    coordinator.warnings = EarlyWarningManager(hass, entry, coordinator.pois, coordinator.radius)
    await coordinator.warnings.async_load()
    await coordinator.async_load_cache()
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Set up listener for option updates (Radius changes)
    entry.async_on_unload(entry.add_update_listener(update_listener))
    entry.async_on_unload(async_watch_zones(hass, entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

SERVICE_SCHEMA_ACK = vol.Schema({vol.Optional("group"): cv.string, vol.Optional("monitored_point"): cv.string})
SERVICE_SCHEMA_SNOOZE = vol.Schema({vol.Required("hours"): vol.All(vol.Coerce(float), vol.Range(min=0, max=72))})


def _managers(hass: HomeAssistant):
    """Every early-warning manager of the loaded entries."""
    return [
        coordinator.warnings
        for coordinator in hass.data.get(DOMAIN, {}).values()
        if getattr(coordinator, "warnings", None) is not None
    ]


async def async_setup(hass: HomeAssistant, config) -> bool:
    """Register the integration services once."""

    async def get_summary(call: ServiceCall) -> ServiceResponse:
        summary = {"points": {}, "snoozed_until": None}
        for manager in _managers(hass):
            part = manager.summary()
            summary["points"].update(part["points"])
            summary["snoozed_until"] = part["snoozed_until"] or summary["snoozed_until"]
        return summary

    async def acknowledge(call: ServiceCall) -> ServiceResponse:
        muted = []
        for manager in _managers(hass):
            muted.extend(manager.acknowledge(call.data.get("group"), call.data.get("monitored_point")))
        return {"acknowledged": muted}

    async def snooze(call: ServiceCall) -> ServiceResponse:
        until = 0
        for manager in _managers(hass):
            until = manager.snooze(call.data["hours"])
        return {"snoozed_until": until or None}

    hass.services.async_register(DOMAIN, "get_summary", get_summary, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(
        DOMAIN, "acknowledge", acknowledge, schema=SERVICE_SCHEMA_ACK, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(
        DOMAIN, "snooze", snooze, schema=SERVICE_SCHEMA_SNOOZE, supports_response=SupportsResponse.OPTIONAL
    )
    return True


async def update_listener(hass: HomeAssistant, entry: ConfigEntry):
    """Handle options update."""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the stored early-warning history of a removed entry."""
    await EarlyWarningManager(hass, entry, [], 0).async_remove()

class CalitateAerCoordinator(DataUpdateCoordinator):
    """Class to manage fetching data from the API."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize."""
        self.hass = hass
        self.entry = entry
        self.language = entry.options.get(CONF_LANGUAGE, entry.data.get(CONF_LANGUAGE, DEFAULT_LANGUAGE))
        self.username = entry.data[CONF_USERNAME]
        self.password = entry.data[CONF_PASSWORD]

        # Pull radius from options (Configure button) or initial data
        self.radius = entry.options.get(CONF_RADIUS, entry.data.get(CONF_RADIUS, 100))
        if self.radius >= RADIUS_ALL:
            self.radius = 10_000
        # National map mode: when on, one root-network call per poll exposes
        # every RNMCA station nationwide (see _update_national).
        self.national_map = entry.options.get(
            CONF_NATIONAL_MAP, entry.data.get(CONF_NATIONAL_MAP, DEFAULT_NATIONAL_MAP)
        )
        self.home_lat = entry.data.get(CONF_LATITUDE)
        self.home_lon = entry.data.get(CONF_LONGITUDE)
        self.pois = self._get_configured_pois()

        self.nearby_stations = {}
        self.all_locations = {}
        self.national_payload = {}
        self.root_network_ids = []
        self._config_loaded = False
        self.warnings = None
        self.last_locations_data = []
        self.fetch_time = 0
        self._cache_store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.last_fetch")
        self._cache = None

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=DEFAULT_RECENT_POLL_HOURS),
        )

    def _get_configured_pois(self):
        """Return monitored points from the entry, with legacy fallback."""
        pois = self.entry.options.get(CONF_POIS, self.entry.data.get(CONF_POIS))
        if pois:
            return refresh_zone_coordinates(self.hass, pois)

        return [{
            "id": "primary",
            "name": "Configured location",
            CONF_LATITUDE: self.home_lat,
            CONF_LONGITUDE: self.home_lon,
            "source": "legacy",
        }]

    async def _fetch_and_parse_config(self, session, auth):
        """Fetch the full API config to find stations."""
        self.nearby_stations = {}
        self.all_locations = {}
        memo = self.hass.data.setdefault(f"{DOMAIN}_config", {})
        held = memo.get(self.username)
        if held and time.time() - held[0] < MIN_FETCH_SECONDS:
            data = held[1]
        else:
            config_url = f"{API_BASE_URL}/simplified/config/all?lastReceivedVersion=-1"
            async with session.get(config_url, auth=auth) as response:
                response.raise_for_status()
                data = await response.json()
            memo[self.username] = (time.time(), data)
        networks = self._network_roots(data)
        self.root_network_ids = [
            network.get("id") for network in networks if network.get("id") is not None
        ]
        if networks:
            self._extract_locations_recursive(networks)
        self._config_loaded = bool(self.all_locations)
        _LOGGER.info(
            "Found %s stations within %skm (%s locations nationwide)",
            len(self.nearby_stations),
            self.radius,
            len(self.all_locations),
        )

    @staticmethod
    def _network_roots(data):
        """Return network roots from known API configuration shapes."""
        if not isinstance(data, dict):
            return []

        configuration = data.get("configuration") or {}
        user_configuration = data.get("userConfiguration") or {}
        if not user_configuration:
            user_configuration = data.get("data", {}).get("userConfiguration", {})
        networks = user_configuration.get("networks")
        if networks:
            return networks

        configuration_network = configuration.get("configurationNetwork") or {}
        networks = configuration_network.get("networks") or data.get("networks")
        if networks:
            return networks

        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                candidate = item.get("networks")
                if isinstance(candidate, list):
                    return candidate
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
        return []

    def _extract_locations_recursive(self, networks, parent_network_id=None):
        """Recursively search for locations."""
        for network in networks:
            network_id = network.get("id", parent_network_id)
            for loc in network.get("locations") or network.get("currentLocations") or []:
                loc_id = loc.get("id")
                if loc_id is None:
                    continue

                # Keep every location nationwide for the national map sensor.
                # The card needs coordinates for stations outside the POI radius,
                # so we retain the full catalogue here (cheap: already downloaded).
                if loc.get("networkId") is None:
                    loc["networkId"] = network_id
                self.all_locations[loc_id] = loc

                for poi in self.pois:
                    distance = haversine_distance(
                        poi.get(CONF_LATITUDE),
                        poi.get(CONF_LONGITUDE),
                        loc.get("latitude"),
                        loc.get("longitude"),
                    )
                    if distance <= self.radius:
                        poi_id = _slugify(str(poi.get("id") or poi.get("name") or "poi"))
                        key = f"{poi_id}_{loc_id}"
                        self.nearby_stations[key] = {
                            "station_id": loc_id,
                            "network_id": loc.get("networkId", network_id),
                            "info": loc,
                            "distance": round(distance, 2),
                            "poi": poi,
                        }
            subs = [sn for sn in network.get("subNetworks", []) if sn]
            if subs:
                self._extract_locations_recursive(subs, network_id)

    def _build_empty_station_data(self):
        """Create station records even before live values are available."""
        return {
            key: {
                "station_id": station["station_id"],
                "network_id": station.get("network_id"),
                "live_data": {},
                "config": station,
            }
            for key, station in self.nearby_stations.items()
        }

    async def async_load_cache(self):
        """Load the trimmed copy of the last API answer."""
        self._cache = await self._cache_store.async_load()

    def _fresh_cache(self):
        """The cached answer when the last real fetch is under 55 minutes old."""
        cache, self._cache = self._cache, None
        if not cache or time.time() - cache.get("time", 0) >= MIN_FETCH_SECONDS:
            return None
        wanted = {str(station["station_id"]) for station in self.nearby_stations.values()}
        if "stations" in cache and not wanted <= set(cache["stations"]):
            return None
        return cache

    def _save_cache(self):
        """Keep the newest value of each series for the stations in use."""
        wanted = {station["station_id"] for station in self.nearby_stations.values()}
        nearby = [
            _trim_location(loc)
            for loc in self.last_locations_data
            if loc.get("locationId", loc.get("id")) in wanted
        ]
        self._cache_store.async_delay_save(
            lambda: {
                "time": int(time.time()),
                "stations": sorted(str(station_id) for station_id in wanted),
                "national": self.national_payload,
                "nearby": nearby,
            },
            5,
        )

    def _interval_code(self):
        """Ask for a full day when the history is empty or has a gap, else for 3 hours."""
        if self.warnings is not None and self.warnings.hours_since_newest() > BACKFILL_AFTER_HOURS:
            return SEED_INTERVAL_CODE
        return DEFAULT_RECENT_INTERVAL_CODE

    async def _fetch_live_data_for_network(self, session, auth, network_id):
        """Fetch recent live data for one RNMCA network."""
        data_url = (
            f"{API_BASE_URL}/simplified/data/recent/network"
            f"?networkId={network_id}&intervalCode={self._interval_code()}"
        )
        async with session.get(data_url, auth=auth) as response:
            response.raise_for_status()
            return await response.json()

    @staticmethod
    def _locations_data(raw_data):
        """Return location data wrappers from known API response shapes."""
        if not raw_data:
            return []
        if "locationsData" in raw_data:
            return raw_data["locationsData"]
        if "data" in raw_data and isinstance(raw_data["data"], dict):
            return raw_data["data"].get("locationsData", [])
        return []

    async def _async_update_data(self):
        """Fetch live air quality data."""
        auth = aiohttp.BasicAuth(self.username, self.password)
        try:
            async with async_timeout.timeout(90):
                async with aiohttp.ClientSession() as session:
                    if not self._config_loaded:
                        await self._fetch_and_parse_config(session, auth)

                    cache = self._fresh_cache()
                    if cache is not None:
                        _LOGGER.debug("Using the API answer from %s s ago", int(time.time() - cache["time"]))
                        filtered_data = self._build_empty_station_data()
                        self._apply_live_data(filtered_data, {"locationsData": cache.get("nearby", [])})
                        self.national_payload = cache.get("national") or {}
                        self.last_locations_data = []
                    elif self.national_map:
                        filtered_data = await self._update_national(session, auth)
                    else:
                        self.national_payload = {}
                        filtered_data = {}
                        self.last_locations_data = []
                        if self.nearby_stations:
                            filtered_data = self._build_empty_station_data()
                            self.last_locations_data = await self._fetch_nearby_networks(
                                session, auth, filtered_data
                            )
                    if cache is None:
                        self.fetch_time = int(time.time())
                        self._save_cache()
                        self.update_interval = timedelta(hours=DEFAULT_RECENT_POLL_HOURS)
                    else:
                        self.fetch_time = int(cache.get("time", 0))
                        due = self.fetch_time + DEFAULT_RECENT_POLL_HOURS * 3600 - time.time()
                        self.update_interval = timedelta(seconds=max(300, due))
        except ConfigEntryAuthFailed:
            raise
        except aiohttp.ClientResponseError as err:
            if err.status in (401, 403):
                raise ConfigEntryAuthFailed("RNMCA rejected the credentials") from err
            raise UpdateFailed(f"Error communicating with API: {err}")
        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}")

        if self.warnings is not None:
            try:
                await self.warnings.async_process(self.last_locations_data, self.all_locations)
            except Exception:
                _LOGGER.exception("Early-warning evaluation failed")
        return filtered_data

    async def _fetch_nearby_networks(self, session, auth, filtered_data):
        """Fetch recent data for each network that holds a nearby station."""
        locations_data = []
        network_ids = {
            station.get("network_id")
            for station in self.nearby_stations.values()
            if station.get("network_id") is not None
        }
        for network_id in sorted(network_ids):
            try:
                raw_data = await self._fetch_live_data_for_network(session, auth, network_id)
            except aiohttp.ClientResponseError as err:
                if err.status in (401, 403):
                    raise
                _LOGGER.warning("Failed to fetch RNMCA live data for network %s: %s", network_id, err)
                continue
            self._apply_live_data(filtered_data, raw_data)
            locations_data.extend(self._locations_data(raw_data))
        return locations_data

    async def _update_national(self, session, auth):
        """Fetch the national dataset for the map, falling back to nearby networks.

        The root network ids come from the configuration. If the API refuses
        the root request, the nearby networks are fetched instead so the
        station sensors keep working and the map shows the stations it has.
        """
        filtered_data = self._build_empty_station_data()
        locations_data = []
        for network_id in self.root_network_ids or [ROOT_NETWORK_ID]:
            try:
                raw_data = await self._fetch_live_data_for_network(session, auth, network_id)
            except aiohttp.ClientResponseError as err:
                if err.status in (401, 403):
                    raise
                _LOGGER.warning("Failed to fetch RNMCA national data for network %s: %s", network_id, err)
                continue
            self._apply_live_data(filtered_data, raw_data)
            locations_data.extend(self._locations_data(raw_data))

        if not locations_data:
            locations_data = await self._fetch_nearby_networks(session, auth, filtered_data)

        self.last_locations_data = locations_data
        self.national_payload = build_national_payload(
            self.all_locations, locations_data, attribution(self.language)
        )
        _LOGGER.debug(
            "National map payload: %s/%s stations have data",
            self.national_payload.get("with_data_count"),
            self.national_payload.get("station_count"),
        )
        return filtered_data

    def _apply_live_data(self, filtered_data, raw_data):
        """Match a recent-data response onto the nearby station records."""
        for loc_data in self._locations_data(raw_data):
            loc_id = loc_data.get("locationId", loc_data.get("id"))
            for key, station in self.nearby_stations.items():
                if station["station_id"] == loc_id:
                    filtered_data[key]["live_data"] = loc_data


def _slugify(value):
    """Convert values to stable entity key fragments."""
    value = value.lower()
    value = re.sub(r"[^a-z0-9_]+", "_", value)
    return value.strip("_") or "poi"


def _trim_location(location_data):
    """Drop readings that a newer timestamp group already has a valid value for."""
    groups = sorted(
        location_data.get("locationDataForTimestamps") or [],
        key=lambda group: str(group.get("dateTime") or ""),
        reverse=True,
    )
    seen = set()
    trimmed = []
    for group in groups:
        kept = []
        for item in group.get("measurementValuesData") or []:
            identity = (
                item.get("parameter"),
                item.get("measurementName"),
                item.get("measurementValueName"),
                item.get("measurementUnit"),
            )
            if identity in seen:
                continue
            kept.append(item)
            if item.get("valid", True) and item.get("usedValue", item.get("value")) is not None:
                seen.add(identity)
        if kept:
            trimmed.append({**group, "measurementValuesData": kept})
    return {**location_data, "locationDataForTimestamps": trimmed}
