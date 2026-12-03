from calitateaer.engine.events import EventLog
from calitateaer.engine.history import History, local_day
from calitateaer.engine.messages import eta_text

NOW = 1_800_000_000 - (1_800_000_000 % 3600)


def _payload():
    return {
        "locationDataForTimestamps": [
            {"dateTime": "2027-01-15T10:00:00Z", "measurementValuesData": [
                {"parameter": "Precipitatii", "measurementValueName": "Valoare orara", "usedValue": 4.2, "valid": True},
                {"parameter": "PM10", "measurementValueName": "Medie mobila 24h", "usedValue": 30, "valid": True},
                {"parameter": "PM10", "measurementValueName": "Valoare orara", "usedValue": 41, "valid": True},
                {"parameter": "NO2", "measurementValueName": "Valoare orara", "usedValue": 99, "valid": False},
                {"parameter": "Toluen", "measurementValueName": "Valoare orara", "value": 3.1},
            ]},
            {"dateTime": "2027-01-15T11:00:00Z", "measurementValuesData": [
                {"parameter": "Precipitatii", "usedValue": 1.0, "valid": True},
                {"parameter": "Temperatura", "usedValue": -2.5, "valid": True},
            ]},
        ]
    }


def test_ingest_skips_invalid_and_moving_averages():
    history = History()
    history.set_station("7", "B-7", 44.4, 26.1)
    assert history.ingest_location("7", _payload()) == 5
    assert [value for _, value in history.series("7", "pm10")] == [41.0]
    assert history.series("7", "no2") == []
    assert history.latest("7", "toluene")[1] == 3.1
    day = local_day(history.latest("7", "rain")[0])
    assert history.daily["7"][day]["rain_sum"] == 5.2


def test_history_round_trips_and_prunes():
    history = History()
    history.set_station("1", "A", 44.0, 26.0)
    history.add("1", "temp", NOW - 30 * 86400, 10.0)
    history.add("1", "temp", NOW, 12.0)
    restored = History(history.to_dict())
    restored.prune(NOW)
    assert restored.series("1", "temp") == [(NOW, 12.0)]


def _hazard(severity="watch", movement=None):
    return {
        "id": "heavy_rain:rain", "kind": "heavy_rain", "key": "rain", "category": "rain",
        "severity": severity, "value": 12.0, "unit": "mm", "direction": "SW",
        "stations": [{"name": "GR-1"}], "movement": movement,
    }


def test_log_explains_lifecycle():
    log = EventLog()
    first = log.update("home", [_hazard(movement={"approaching": True, "eta_minutes": 120, "heading_deg": 45, "speed_kmh": 20, "method": "front"})], NOW)
    assert [entry["event"] for entry in first] == ["started", "approaching"]
    assert "from the SW" in first[1]["message"]

    slower = log.update("home", [_hazard("warning", {"approaching": True, "eta_minutes": 240, "heading_deg": 45, "speed_kmh": 10, "method": "front"})], NOW + 3600)
    events = [entry["event"] for entry in slower]
    assert events == ["escalated", "eta_changed"]
    assert "slowed from 20 to 10 km/h" in slower[1]["message"]

    lost = log.update("home", [_hazard("warning", {"approaching": False, "eta_minutes": None, "heading_deg": 135, "speed_kmh": 18, "method": "wind", "note": "wind_not_toward_point"})], NOW + 7200)
    assert lost[0]["event"] == "not_approaching"
    assert "wind shifted" in lost[0]["message"]

    ended = log.update("home", [], NOW + 10800)
    assert ended[0]["event"] == "all_clear"
    assert ended[0]["importance"] == "major"
    assert len(log.recent("home")) == 6
    assert EventLog(log.to_dict()).recent("home")[0]["event"] == "all_clear"


def test_romanian_messages_and_eta_text():
    log = EventLog()
    entries = log.update("home", [_hazard()], NOW, language="ro")
    assert "detectat la GR-1" in entries[0]["message"]
    assert eta_text(None, "en") == "unknown"
    assert eta_text(45, "en") == "~45 min"
    assert eta_text(180, "en") == "~3.0 h"
    assert eta_text(60 * 72, "ro") == "~3.0 zile"


def test_units_are_normalised():
    from calitateaer.engine.history import to_engine_unit
    assert to_engine_unit("co", 1200.0, "µg/m3") == 1.2
    assert to_engine_unit("co", 1.2, "mg/m³") == 1.2
    assert to_engine_unit("benzene", 0.005, "mg/m3") == 5.0
    assert to_engine_unit("temp", 20.0, "°C") == 20.0


def test_packed_storage_round_trips_with_gaps():
    history = History()
    history.set_station("1", "A", 44.0, 26.0)
    history.add("1", "pm10", NOW - 5 * 3600, 12.34567)
    history.add("1", "pm10", NOW, 20.0)
    packed = history.to_dict()
    assert packed["hourly"]["1"]["pm10"]["v"] == [12.346, None, None, None, None, 20.0]
    assert History(packed).series("1", "pm10") == [(NOW - 5 * 3600, 12.346), (NOW, 20.0)]
