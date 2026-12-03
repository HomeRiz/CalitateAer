from calitateaer.national import build_national_payload


def test_map_uses_newest_group_and_skips_moving_averages():
    data = [{
        "locationId": 7,
        "locationDataForTimestamps": [
            {"dateTime": "2026-12-02T23:00:00Z", "measurementValuesData": [
                {"parameter": "PM10", "measurementValueName": "Valori orare", "usedValue": 99, "valid": True},
                {"parameter": "Benzen", "measurementValueName": "Valori orare", "usedValue": 3.3, "valid": True},
            ]},
            {"dateTime": "2026-12-03T22:00:00Z", "measurementValuesData": [
                {"parameter": "PM10", "measurementValueName": "Medie mobila 24h", "usedValue": 70, "valid": True},
                {"parameter": "PM10", "measurementValueName": "Valori orare", "usedValue": 41, "valid": True},
                {"parameter": "Benzen", "measurementValueName": "Valori orare", "usedValue": None, "valid": False},
            ]},
        ],
    }]
    payload = build_national_payload({7: {"latitude": 44.4, "longitude": 26.1, "name": "B-7"}}, data)
    station = payload["stations"][0]
    assert payload["updated"] == "2026-12-03T22:00:00Z"
    assert station["r"]["pm10"] == 41
    assert station["r"]["benzene"] == 3.3
