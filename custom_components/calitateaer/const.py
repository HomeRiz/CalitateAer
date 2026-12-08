"""Constants."""
DOMAIN = "calitateaer"
NAME = "Calitate Aer"

STATIC_URL = f"/{DOMAIN}/static"
CARDS_FILE = "cards.js"
PANEL_FILE = "panel.js"
PANEL_TAG = "calitateaer-panel"
PANEL_PATH = "calitate-aer"
PANEL_TITLE = "Calitate Aer"

API_BASE_URL = "https://calitateaer.ro:8443/airquality"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_RADIUS = "radius"
CONF_SHOW_PANEL = "show_panel"
CONF_NAME = "name"
CONF_ENTITY_ID = "entity_id"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_LOCATION = "location"
CONF_CLEAN_LIMIT = "clean_limit"
CONF_TEMPERATURE_ENTITY = "temperature_entity"
CONF_COLD_BELOW = "cold_below"
CONF_HOT_ABOVE = "hot_above"
CONF_LOCATIONS = "locations"
CONF_PINS = "pins"
CONF_ADD_NEW = "add_new"
SUBENTRY_LOCATION = "location"

DEFAULT_RADIUS = 100000
MIN_RADIUS = 5
MAX_RADIUS = 100000
PLACE_DOMAINS = ["zone", "person", "device_tracker"]
DEFAULT_CLEAN_LIMIT = 3
DEFAULT_COLD_BELOW = 10
DEFAULT_HOT_ABOVE = 28
MIN_TEMPERATURE = -30
MAX_TEMPERATURE = 45
ADVICE_STATES = ["open", "short", "closed"]

POLL_SECONDS = 3600
MIN_FETCH_SECONDS = 55 * 60
CONFIG_MAX_AGE_SECONDS = 24 * 3600
SEED_RETRY_SECONDS = 24 * 3600

ATTRIBUTION = {
    "ro": "Sursa datelor: RNMCA (calitateaer.ro). Date obținute gratuit prin API-ul RNMCA, cu caracter informativ, neoficial. Indicii zilnici sunt calculați de această integrare din valorile orare.",
    "en": "Data source: RNMCA (calitateaer.ro). Obtained free of charge through the RNMCA API. Informative, unofficial data. Daily indices are calculated by this integration from hourly values.",
}


def attribution(language: str | None) -> str:
    return ATTRIBUTION["ro"] if str(language or "").lower().startswith("ro") else ATTRIBUTION["en"]
