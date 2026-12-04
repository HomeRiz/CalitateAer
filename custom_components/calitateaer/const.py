"""Constants for the RNMCA Air Quality integration."""
DOMAIN = "calitateaer"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_RADIUS = "radius"
CONF_LANGUAGE = "language"

# Location Constants
CONF_LOCATION_METHOD = "location_method"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_ADDRESS = "address"
CONF_POIS = "points_of_interest"

# Wording required by the RNMCA API terms (section V): source, obtained free of
# charge through the API, informative and unofficial.
ATTRIBUTION = {
    "ro": "Sursa datelor: RNMCA (calitateaer.ro). Date obținute gratuit prin API-ul RNMCA, cu caracter informativ, neoficial.",
    "en": "Data source: RNMCA (calitateaer.ro). Obtained free of charge through the RNMCA API. Informative, unofficial data.",
    "fr": "Source des données : RNMCA (calitateaer.ro). Obtenues gratuitement via l'API RNMCA. Données informatives, non officielles.",
    "es": "Fuente de los datos: RNMCA (calitateaer.ro). Obtenidos gratuitamente mediante la API de RNMCA. Datos informativos, no oficiales.",
    "it": "Fonte dei dati: RNMCA (calitateaer.ro). Ottenuti gratuitamente tramite l'API RNMCA. Dati informativi, non ufficiali.",
    "de": "Datenquelle: RNMCA (calitateaer.ro). Kostenlos über die RNMCA-API bezogen. Informative, nicht amtliche Daten.",
}


def attribution(language: str) -> str:
    """The RNMCA attribution in the given language, English as fallback."""
    return ATTRIBUTION.get(language, ATTRIBUTION["en"])
CONF_ZONES = "zones"
CONF_POI_NAME = "poi_name"
CONF_POI_COUNTY = "poi_county"
CONF_POI_LOCALITY = "poi_locality"
CONF_POI_LOCATION = "poi_location"
CONF_ADD_MORE = "add_more"

METHOD_HA = "home_assistant"
METHOD_ADDRESS = "address"
METHOD_MANUAL = "manual"

DEFAULT_RADIUS = 100  # Default to 100km for better coverage
MAX_RADIUS = 250      # Allow the user to go up to 250km
RADIUS_ALL = MAX_RADIUS + 1  # The last slider step: every station in Romania
API_BASE_URL = "https://calitateaer.ro:8443/airquality"
DEFAULT_RECENT_INTERVAL_CODE = "3h"
DEFAULT_RECENT_POLL_HOURS = 1
SEED_INTERVAL_CODE = "24h"
CONF_RADIATION_ENTITIES = "radiation_entities"
CONF_ALERT_RADIUS = "alert_radius"
DEFAULT_ALERT_RADIUS = 25

# National map data (for the CalitateAer Map Card).
# When enabled, the coordinator makes ONE root-network request
# (networkId=ROOT_NETWORK_ID) per update so it can expose every RNMCA station
# nationwide via the always-on sensor.rnmca_national_stations entity. The root
# call returns the entire national dataset in a single response, so it is the
# rate-limit-friendly way to cover all stations (one call per poll interval).
CONF_NATIONAL_MAP = "national_map"
DEFAULT_NATIONAL_MAP = True
ROOT_NETWORK_ID = 1

DEFAULT_LANGUAGE = "en"
LANGUAGES = {
    "ro": "Romanian",
    "en": "English",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "de": "German",
}

POI_DONE = "__done__"

ROMANIA_COUNTIES = {
    POI_DONE: "Done adding monitored points",
    "AB": "Alba",
    "AR": "Arad",
    "AG": "Arges",
    "BC": "Bacau",
    "BH": "Bihor",
    "BN": "Bistrita-Nasaud",
    "BT": "Botosani",
    "BR": "Braila",
    "BV": "Brasov",
    "B": "Bucuresti",
    "BZ": "Buzau",
    "CL": "Calarasi",
    "CS": "Caras-Severin",
    "CJ": "Cluj",
    "CT": "Constanta",
    "CV": "Covasna",
    "DB": "Dambovita",
    "DJ": "Dolj",
    "GL": "Galati",
    "GR": "Giurgiu",
    "GJ": "Gorj",
    "HR": "Harghita",
    "HD": "Hunedoara",
    "IL": "Ialomita",
    "IS": "Iasi",
    "IF": "Ilfov",
    "MM": "Maramures",
    "MH": "Mehedinti",
    "MS": "Mures",
    "NT": "Neamt",
    "OT": "Olt",
    "PH": "Prahova",
    "SJ": "Salaj",
    "SM": "Satu Mare",
    "SB": "Sibiu",
    "SV": "Suceava",
    "TR": "Teleorman",
    "TM": "Timis",
    "TL": "Tulcea",
    "VL": "Valcea",
    "VS": "Vaslui",
    "VN": "Vrancea",
}
