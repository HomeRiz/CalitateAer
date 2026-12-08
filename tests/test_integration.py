"""End-to-end tests in a real Home Assistant core against a mocked RNMCA API."""
import time

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "calitateaer"

API = "https://calitateaer.ro:8443/airquality"
HOUR = 3_600_000


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def _iv(bounds):
    edges = [None, *bounds, None]
    return [
        {"minValue": edges[i], "maxValue": edges[i + 1], "qualityIndexCode": {"code": i + 1}}
        for i in range(6)
    ]


CONFIG = {
    "userConfiguration": {
        "version": 1,
        "generalQualityIndexes": [{"id": 1, "minIndicesCount": 1}],
        "specificQualityIndexes": [
            {"id": 11, "name": "Indice PM2.5", "parameter": "PM 2.5", "measurementUnit": "µg/m³",
             "qualityIndexIntervals": _iv([10, 20, 25, 50, 75])},
            {"id": 13, "name": "Indice NO2", "parameter": "NO2", "measurementUnit": "µg/m³",
             "qualityIndexIntervals": _iv([40, 90, 120, 230, 340])},
        ],
        "networks": [{
            "id": 25001,
            "locations": [
                {"id": 1, "code": "B-1", "name": "B-1", "latitude": 32.88, "longitude": -117.23,
                 "altitude": 80, "emissionSourceType": "Trafic", "areaType": "Urban", "qualityIndexGeneralId": 1,
                 "measurementValues": [{"qualityIndexSpecificId": 11}, {"qualityIndexSpecificId": 13}]},
                {"id": 2, "code": "B-2", "name": "B-2", "latitude": 32.90, "longitude": -117.20,
                 "qualityIndexGeneralId": 1, "measurementValues": [{"qualityIndexSpecificId": 11}]},
            ],
        }],
    }
}


def _iso(ms):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


def recent_answer():
    now = int(time.time() * 1000) // HOUR * HOUR
    groups = []
    for back in range(3):
        groups.append({
            "dateTime": _iso(now - back * HOUR),
            "hourlyGeneralIndex": {"code": 4, "valid": True, "specificIndexName": "Indice PM2.5"},
            "measurementValuesData": [
                {"parameter": "PM 2.5", "usedValue": 30.5, "valid": True, "measurementUnit": "µg/m³",
                 "hourlySpecificIndex": {"code": 4, "valid": True}},
                {"parameter": "NO2", "usedValue": 20.0, "valid": True, "measurementUnit": "µg/m³",
                 "hourlySpecificIndex": {"code": 1, "valid": True}},
                {"parameter": "Temperatura aer", "usedValue": 3.0, "valid": True},
            ],
        })
    return {"locationsData": [{"locationId": 1, "locationDataForTimestamps": groups}]}


def history_answer():
    now = int(time.time() * 1000) // HOUR * HOUR
    values = [{"timestamp": now - h * HOUR, "usedValue": 60.0, "code": 5, "qualityIndexIntervalId": 9,
               "qualityIndexSpecificId": 11} for h in range(3, 7 * 24)]
    return {"locationsData": [{
        "locationId": 1,
        "generalIndexHourlyValues": [
            {"timestamp": v["timestamp"], "valid": True, "specificIndexHourlyValue": v} for v in values
        ],
        "specificIndexHourlyValuesWrappers": [{"qualityIndexSpecificId": 11, "specificIndexHourlyValues": values}],
    }]}


@pytest.fixture
def api(aioclient_mock):
    aioclient_mock.get(f"{API}/simplified/config/all?lastReceivedVersion=-1", json=CONFIG)
    aioclient_mock.get(f"{API}/simplified/data/recent/network?networkId=25001&intervalCode=24h", json=recent_answer())
    aioclient_mock.get(f"{API}/simplified/data/recent/network?networkId=25001&intervalCode=3h", json=recent_answer())
    aioclient_mock.post(f"{API}/index/data/arbitrary/locations", json=history_answer())
    return aioclient_mock


async def _setup_zone(hass: HomeAssistant):
    hass.config.latitude, hass.config.longitude = 32.87, -117.22
    assert await async_setup_component(hass, "zone", {})
    await hass.async_block_till_done()


def _entry(**options):
    return MockConfigEntry(
        domain=DOMAIN, unique_id="u", title="Calitate Aer",
        data={"username": "u", "password": "p"},
        options={"radius": 100000, "show_panel": True, **options},
        subentries_data=[{"subentry_type": "location", "title": "Test Home",
                          "data": {"entity_id": "zone.home"}, "unique_id": "zone.home"}],
    )


async def _loaded(hass, **options):
    await _setup_zone(hass)
    entry = _entry(**options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_creates_entry_with_home(hass: HomeAssistant, api):
    await _setup_zone(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] == "form" and result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"username": "u", "password": "p"})
    assert result["step_id"] == "locations"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"locations": ["zone.home"]})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    [home] = entry.subentries.values()
    assert dict(home.data) == {"entity_id": "zone.home"} and home.title.lower() == "test home"
    assert entry.options == {"radius": 100000, "show_panel": True}
    assert hass.states.get("sensor.test_home_air_quality") is not None


async def test_config_flow_adds_gps_and_map_locations(hass: HomeAssistant, api):
    await _setup_zone(hass)
    flow = (await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER}))["flow_id"]
    configure = hass.config_entries.flow.async_configure
    result = await configure(flow, {"username": "u", "password": "p"})
    result = await configure(flow, {"locations": []})
    assert result["errors"] == {"base": "no_locations"}
    result = await configure(flow, {"locations": ["zone.home"], "add_new": True})
    assert result["type"] == "menu" and result["menu_options"] == ["gps", "map"]
    result = await configure(flow, {"next_step_id": "gps"})
    result = await configure(flow, {"name": "Cabin", "latitude": 32.9, "longitude": -117.2})
    assert result["step_id"] == "locations"
    defaults = {str(k): k.default() for k in result["data_schema"].schema if hasattr(k, "default") and callable(k.default)}
    assert defaults["locations"] == ["zone.home"] and len(defaults["pins"]) == 1
    result = await configure(flow, {"locations": ["zone.home"], "pins": defaults["pins"], "add_new": True})
    result = await configure(flow, {"next_step_id": "map"})
    result = await configure(flow, {"name": "Office", "location": {"latitude": 32.88, "longitude": -117.23}})
    pins = {str(k): k.default() for k in result["data_schema"].schema if str(k) == "pins"}["pins"]
    assert len(pins) == 2
    result = await configure(flow, {"locations": ["zone.home"], "pins": pins[1:]})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert sorted(sub.title for sub in entry.subentries.values()) == ["Office", "test home"]
    assert hass.states.get("sensor.office_air_quality").state == "bad"
    assert hass.states.get("sensor.cabin_air_quality") is None


async def test_bad_credentials(hass: HomeAssistant, aioclient_mock):
    aioclient_mock.get(f"{API}/simplified/config/all?lastReceivedVersion=-1", status=401)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"username": "u", "password": "bad"})
    assert result["errors"] == {"base": "invalid_auth"}


async def test_sensors_and_websocket(hass: HomeAssistant, api, hass_ws_client):
    await _loaded(hass)
    assert api.call_count == 3, [str(c[1]) for c in api.mock_calls]

    grade = hass.states.get("sensor.test_home_air_quality")
    assert grade.state == "bad"
    assert grade.attributes["grade"] == 4
    assert grade.attributes["station"] == "B-1"
    assert grade.attributes["dominant_pollutant"] == "PM2.5"
    assert grade.attributes["method"] == "estimate"
    assert 4 <= grade.attributes["score"] < 5
    assert grade.attributes["stations_used"][0]["station"] == "B-1"
    assert grade.attributes["pollutants"][0]["key"] == "pm25"
    assert len(grade.attributes["days"]) == 4

    trend = hass.states.get("sensor.test_home_air_quality_trend")
    assert trend.state in ("improved", "unchanged", "worse", "unknown")
    assert trend.attributes["days"][-2]["state"] == "very_bad"
    pm25 = hass.states.get("sensor.test_home_pm2_5")
    assert pm25 is not None and float(pm25.state) == 30.5

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/map"})
    msg = await client.receive_json()
    assert msg["success"], msg
    by_id = {s["id"]: s for s in msg["result"]["stations"]}
    assert by_id["1"]["grade"] == 4 and by_id["2"]["grade"] is None
    assert msg["result"]["places"][0]["station"] == "1"

    await client.send_json({"id": 2, "type": f"{DOMAIN}/station", "station_id": "1"})
    msg = await client.receive_json()
    assert msg["success"], msg
    assert msg["result"]["now"]["code"] == 4 and msg["result"]["yesterday"] == 5

    await client.send_json({"id": 3, "type": f"{DOMAIN}/station", "station_id": "999"})
    assert not (await client.receive_json())["success"]

    await client.send_json({"id": 4, "type": f"{DOMAIN}/locations"})
    msg = await client.receive_json()
    [home] = msg["result"]["locations"]
    assert home["name"] == "Test Home" and home["entity_id"] == "zone.home"

    await client.send_json({"id": 5, "type": f"{DOMAIN}/estimate", "location_id": home["id"]})
    msg = await client.receive_json()
    assert msg["success"], msg
    assert msg["result"]["grade"] == 4 and msg["result"]["name"] == "Test Home"

    calls = api.call_count
    await client.send_json({"id": 6, "type": f"{DOMAIN}/estimate", "latitude": 32.89, "longitude": -117.21, "name": "Cabin"})
    msg = await client.receive_json()
    assert msg["success"], msg
    assert msg["result"]["name"] == "Cabin" and msg["result"]["grade"] == 4
    assert api.call_count == calls
    assert len(hass.config_entries.async_entries(DOMAIN)[0].subentries) == 1

    await client.send_json({"id": 7, "type": f"{DOMAIN}/estimate", "location_id": "nope"})
    assert not (await client.receive_json())["success"]

    await client.send_json({"id": 8, "type": f"{DOMAIN}/history", "location_id": home["id"], "hours": 24})
    msg = await client.receive_json()
    assert msg["success"], msg
    points = msg["result"]["points"]
    assert len(points) == 24 and points[-1]["grade"] == 4
    assert points[-1]["score"] == grade.attributes["score"]
    await client.send_json({"id": 9, "type": f"{DOMAIN}/history", "latitude": 32.89, "longitude": -117.21})
    msg = await client.receive_json()
    assert msg["success"] and len(msg["result"]["points"]) == 168


async def test_add_location_from_integration_page(hass: HomeAssistant, api):
    entry = await _loaded(hass)
    result = await hass.config_entries.subentries.async_init((entry.entry_id, "location"), context={"source": "user"})
    assert result["type"] == "menu"
    assert result["menu_options"] == ["entity", "gps", "map"]
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"next_step_id": "map"})
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"name": "Cabin", "location": {"latitude": 32.9, "longitude": -117.2}}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cabin_air_quality").state == "bad"
    result = await hass.config_entries.subentries.async_init((entry.entry_id, "location"), context={"source": "user"})
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"next_step_id": "entity"})
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], {"entity_id": "zone.home"})
    assert result["errors"] == {"base": "already_saved"}


async def test_add_location_from_card_editor(hass: HomeAssistant, api, hass_ws_client):
    entry = await _loaded(hass)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/locations/add", "name": "Office",
                            "latitude": 32.88, "longitude": -117.23})
    msg = await client.receive_json()
    assert msg["success"], msg
    await hass.async_block_till_done()
    assert msg["result"]["id"] in entry.subentries
    assert hass.states.get("sensor.office_air_quality") is not None
    hass.config_entries.async_remove_subentry(entry, msg["result"]["id"])
    await hass.async_block_till_done()
    assert hass.states.get("sensor.office_air_quality") is None


async def test_sidebar_page_follows_option(hass: HomeAssistant, api):
    entry = await _loaded(hass)
    assert "calitate-aer" in hass.data["frontend_panels"]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"radius": 50, "show_panel": False})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["radius"] == 50
    assert "calitate-aer" not in hass.data["frontend_panels"]
    assert hass.states.get("sensor.test_home_air_quality").state == "bad"


async def test_clean_air_and_advice_follow_temperature_sensor(hass: HomeAssistant, api):
    entry = await _loaded(hass)
    [place_id] = entry.subentries
    registry = er.async_get(hass)
    clean = registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_{place_id}_clean_air")
    advice = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{place_id}_advice")
    assert clean is not None and advice is not None
    assert hass.states.get(clean).state == "off"
    assert hass.states.get(clean).attributes["grade"] == 4
    assert hass.states.get(advice).state == "closed"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {
        "radius": 100000, "show_panel": True, "clean_limit": "3", "temperature_entity": "sensor.outside",
        "cold_below": 10, "hot_above": 28,
    })
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["temperature_entity"] == "sensor.outside"

    hass.states.async_set("sensor.outside", "3")
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.outdoor_temperature() == 3.0
    assert coordinator.advice({"grade": {"code": 2}}) == {
        "clean_air": True, "advice": "short", "outdoor_temperature": 3.0,
    }
    assert hass.states.get(advice).attributes["outdoor_temperature"] == 3.0
    assert hass.states.get(advice).attributes["cold_below"] == 10

    hass.states.async_set("sensor.outside", "20")
    await hass.async_block_till_done()
    assert hass.states.get(advice).attributes["outdoor_temperature"] == 20.0
    assert coordinator.advice({"grade": {"code": 2}})["advice"] == "open"


async def test_outdoor_temperature_units_order_and_clearing(hass: HomeAssistant, api):
    entry = await _loaded(hass)
    hass.states.async_set("weather.home", "sunny", {"temperature": 50, "temperature_unit": "°F"})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    base = {"radius": 100000, "show_panel": True, "clean_limit": "3", "temperature_entity": "weather.home"}
    bad = await hass.config_entries.options.async_configure(result["flow_id"], {**base, "cold_below": 20, "hot_above": 20})
    assert bad["type"] == "form" and bad["errors"] == {"hot_above": "temperature_order"}
    done = await hass.config_entries.options.async_configure(result["flow_id"], {**base, "cold_below": 12, "hot_above": 28})
    assert done["type"] == "create_entry"
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.outdoor_temperature() == 10.0
    assert coordinator.advice({"grade": {"code": 1}})["advice"] == "short"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {
        "radius": 100000, "show_panel": True, "clean_limit": "3", "cold_below": 12, "hot_above": 28,
    })
    await hass.async_block_till_done()
    assert "temperature_entity" not in entry.options
    assert entry.runtime_data.outdoor_temperature() is None
