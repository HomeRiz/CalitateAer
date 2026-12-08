"""Constants."""
DOMAIN = "calitateaer"
NAME = "Calitate Aer"

STATIC_URL = f"/{DOMAIN}/static"
CARDS_URL = f"{STATIC_URL}/cards.js"
PANEL_URL = f"{STATIC_URL}/panel.js"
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
CONF_LOCATIONS = "locations"
CONF_PINS = "pins"
CONF_ADD_NEW = "add_new"
SUBENTRY_LOCATION = "location"

DEFAULT_RADIUS = 100000
MIN_RADIUS = 5
MAX_RADIUS = 100000
PLACE_DOMAINS = ["zone", "person", "device_tracker"]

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
