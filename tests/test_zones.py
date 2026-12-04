import importlib.util
import sys
import types

from conftest import PACKAGE_DIR


def _stub(name, **attrs):
    module = sys.modules.get(name) or types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


_stub("homeassistant")
_stub("homeassistant.config_entries", ConfigEntry=object)
_stub("homeassistant.core", Event=object, HomeAssistant=object, callback=lambda func: func)
_stub("homeassistant.helpers")
_stub("homeassistant.helpers.entity_registry", EVENT_ENTITY_REGISTRY_UPDATED="entity_registry_updated")
_stub("homeassistant.helpers.issue_registry")
_spec = importlib.util.spec_from_file_location("calitateaer.zones", PACKAGE_DIR / "zones.py")
zones = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = zones
_spec.loader.exec_module(zones)


class _State:
    def __init__(self, name, lat, lon):
        self.name = name
        self.attributes = {"friendly_name": name, "latitude": lat, "longitude": lon}


class _Hass:
    def __init__(self, states):
        self.states = types.SimpleNamespace(get=states.get)


HOME = {"id": "primary", "name": "Home Assistant location", "latitude": 44.3358, "longitude": 26.0732,
        "source": "home_assistant"}
HASS = _Hass({
    "zone.home": _State("Home", 44.3359, 26.0733),
    "zone.work": _State("Work", 44.4268, 26.1025),
    "zone.cabin": _State("Cabin", 45.6, 25.5),
})


def test_zones_are_added_after_existing_points():
    pois = zones.sync_zone_pois(HASS, [HOME], ["zone.work", "zone.cabin"])
    assert [poi["id"] for poi in pois] == ["primary", "zone_work", "zone_cabin"]
    assert pois[1]["source"] == "zone" and pois[1]["zone"] == "zone.work"


def test_home_zone_does_not_duplicate_the_home_point():
    pois = zones.sync_zone_pois(HASS, [HOME], ["zone.home", "zone.work"])
    assert [poi["id"] for poi in pois] == ["primary", "zone_work"]


def test_deselected_zones_are_removed_and_order_kept():
    pois = zones.sync_zone_pois(HASS, [HOME], ["zone.work", "zone.cabin"])
    pois = zones.sync_zone_pois(HASS, pois, ["zone.cabin"])
    assert [poi["id"] for poi in pois] == ["primary", "zone_cabin"]


def test_moved_zone_is_followed_and_deleted_zone_kept():
    pois = zones.sync_zone_pois(HASS, [HOME], ["zone.work"])
    moved = _Hass({"zone.work": _State("Office", 44.5, 26.2)})
    refreshed = zones.refresh_zone_coordinates(moved, pois)
    assert refreshed[1]["latitude"] == 44.5 and refreshed[1]["name"] == "Office"
    assert zones.refresh_zone_coordinates(_Hass({}), pois)[1]["latitude"] == 44.4268
