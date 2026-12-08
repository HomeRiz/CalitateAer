"""Tests for the pure data model (no Home Assistant needed)."""
import importlib.util
import sys
from datetime import datetime
from pathlib import Path

MODEL = Path(__file__).resolve().parents[1] / "custom_components" / "calitateaer" / "model.py"
spec = importlib.util.spec_from_file_location("model", MODEL)
model = importlib.util.module_from_spec(spec)
sys.modules["model"] = model
spec.loader.exec_module(model)

H = model.HOUR_MS
PM25_INTERVALS = [
    {"minValue": None, "maxValue": 10, "qualityIndexCode": {"code": 1}},
    {"minValue": 10, "maxValue": 20, "qualityIndexCode": {"id": 902, "code": 2}},
    {"minValue": 20, "maxValue": 25, "qualityIndexCode": {"code": 3}},
    {"minValue": 25, "maxValue": 50, "qualityIndexCode": {"code": 4}},
    {"minValue": 50, "maxValue": 75, "qualityIndexCode": {"code": 5}},
    {"minValue": 75, "maxValue": None, "qualityIndexCode": {"code": 6}},
]

CONFIG_ANSWER = {
    "userConfiguration": {
        "version": 7,
        "generalQualityIndexes": [{"id": 1, "minIndicesCount": 1}],
        "specificQualityIndexes": [
            {"id": 11, "name": "Indice PM2.5", "parameter": "PM 2.5", "measurementUnit": "µg/m³",
             "qualityIndexIntervals": PM25_INTERVALS},
        ],
        "networks": [{
            "id": 25001,
            "locations": [],
            "subNetworks": [{
                "id": 25002,
                "locations": [
                    {"id": 1, "code": "B-1", "name": "B-1", "latitude": 44.40, "longitude": 26.10,
                     "altitude": 80, "emissionSourceType": "Trafic", "areaType": "Urban",
                     "qualityIndexGeneralId": 1, "measurementValues": [{"qualityIndexSpecificId": 11}]},
                    {"id": 2, "code": "B-2", "name": "B-2", "latitude": 44.50, "longitude": 26.10,
                     "qualityIndexGeneralId": 1, "measurementValues": [{"qualityIndexSpecificId": 11}]},
                    {"id": 3, "code": "OLD", "name": "Old", "latitude": 44.4, "longitude": 26.1,
                     "endDate": "2020-01-01T00:00:00Z", "measurementValues": []},
                ],
            }],
        }],
    }
}


def ms(text):
    return model.parse_ts(text)


def recent(sid, ts_text, general_code, pm25=None, valid=True):
    items = []
    if pm25 is not None:
        items.append({"parameter": "PM 2.5", "usedValue": pm25, "valid": True,
                      "hourlySpecificIndex": {"code": general_code, "valid": valid}})
    group = {"dateTime": ts_text, "measurementValuesData": items}
    if general_code is not None:
        group["hourlyGeneralIndex"] = {"code": general_code, "valid": valid, "specificIndexName": "Indice PM2.5"}
    return {"locationId": sid, "locationDataForTimestamps": [group]}


def config():
    return model.parse_config(CONFIG_ANSWER, ms("2026-12-08T10:00:00Z"))


def test_parse_config_trims_and_skips_closed_stations():
    conf = config()
    assert set(conf["stations"]) == {"1", "2"}
    assert conf["roots"] == [25001]
    assert conf["stations"]["1"]["params"] == {"pm25": "11"}
    assert conf["spec"]["11"]["intervals"][0] == [None, 10, 1]
    assert conf["stations"]["1"]["emission"] == "Trafic"


def test_param_key_and_grade_for_value():
    assert model.param_key("PM 2.5") == "pm25"
    assert model.param_key("NO2") == "no2"
    intervals = config()["spec"]["11"]["intervals"]
    assert model.grade_for_value(5, intervals) == 1
    assert model.grade_for_value(10, intervals) == 2
    assert model.grade_for_value(80.65, intervals) == 6
    assert model.grade_for_value(None, intervals) is None


def test_ingest_and_station_now():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [recent(1, "2026-12-08T09:00:00Z", 4, 30.0)], conf)
    now = ms("2026-12-08T09:30:00Z")
    state = model.station_now(history["stations"]["1"], now)
    assert state["code"] == 4 and state["dominant"] == "pm25"
    assert model.station_now(history["stations"]["1"], now + 4 * H)["code"] is None


def test_invalid_index_is_insufficient():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [recent(1, "2026-12-08T09:00:00Z", 3, 22.0, valid=False)], conf)
    state = model.station_now(history["stations"]["1"], ms("2026-12-08T09:10:00Z"))
    assert state["code"] == model.INSUFFICIENT
    assert model.grade_key(state["code"]) == "insufficient"


def test_place_uses_nearest_station_with_valid_grade():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [
        recent(1, "2026-12-08T09:00:00Z", 2, 15.0, valid=False),
        recent(2, "2026-12-08T09:00:00Z", 5, 60.0),
    ], conf)
    now = ms("2026-12-08T09:30:00Z")
    grade = model.place_grade(conf, history, 44.40, 26.10, 50, now)
    assert grade["station"] == "2" and grade["code"] == 5
    grade = model.place_grade(conf, history, 44.40, 26.10, 5, now)
    assert grade["station"] == "1" and grade["code"] == model.INSUFFICIENT
    assert model.place_grade(conf, history, 47.0, 22.0, 5, now)["code"] is None


def test_local_day_puts_midnight_value_in_previous_day():
    assert model.local_day(ms("2026-12-07T22:00:00Z")) == "2026-12-07"
    assert model.local_day(ms("2026-12-07T23:00:00Z")) == "2026-12-08"


def test_daily_mean_grade_coverage_and_trend():
    conf = config()
    history = model.empty_history()
    hist = history["stations"].setdefault("1", {"g": {}, "p": {}})
    start = ms("2026-12-06T23:00:00Z")
    for hour in range(24):
        hist["p"].setdefault("pm25", {})[str(start + hour * H)] = [60.0, 5]
    start_today = ms("2026-12-07T23:00:00Z")
    for hour in range(11):
        hist["p"]["pm25"][str(start_today + hour * H)] = [30.0, 4]
    now = ms("2026-12-08T09:30:00Z")
    station = conf["stations"]["1"]
    days = model.station_days(hist, station, conf, now)
    assert [d["date"] for d in days][-2:] == ["2026-12-07", "2026-12-08"]
    assert days[-2]["code"] == 5 and days[-1]["code"] == 4
    assert model.trend(days[-1]["code"], days[-2]["code"]) == "improved"
    assert days[0]["code"] is None
    for key in list(hist["p"]["pm25"]):
        if model.local_day(int(key)) == "2026-12-07" and int(key) > start + 9 * H:
            del hist["p"]["pm25"][key]
    assert model.daily_station(hist, station, conf, "2026-12-07", now)["code"] == model.INSUFFICIENT


def test_index_history_fills_gaps_without_overwriting():
    conf = config()
    history = model.empty_history()
    ts = ms("2026-12-08T09:00:00Z")
    model.ingest_recent(history, [recent(1, "2026-12-08T09:00:00Z", 4, 30.0)], conf)
    model.ingest_index_history(history, [{
        "locationId": 1,
        "generalIndexHourlyValues": [
            {"timestamp": ts, "valid": True, "specificIndexHourlyValue": {"qualityIndexSpecificId": 11, "code": 1}},
            {"timestamp": ts - H, "valid": True, "specificIndexHourlyValue": {"qualityIndexSpecificId": 11, "code": 2}},
        ],
        "specificIndexHourlyValuesWrappers": [{"qualityIndexSpecificId": 11, "specificIndexHourlyValues": [
            {"timestamp": ts - H, "usedValue": 12.0, "code": 2, "qualityIndexIntervalId": 5},
            {"timestamp": ts - 2 * H, "usedValue": 13.0, "code": None, "qualityIndexIntervalId": None},
        ]}],
    }], conf)
    hist = history["stations"]["1"]
    assert hist["g"][str(ts)][0] == 4
    assert hist["g"][str(ts - H)] == [2, "pm25"]
    assert hist["p"]["pm25"][str(ts - 2 * H)] == [13.0, model.INSUFFICIENT]


def test_prune_and_payloads():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [recent(1, "2026-11-20T09:00:00Z", 2, 12.0),
                                  recent(1, "2026-12-08T09:00:00Z", 3, 22.0)], conf)
    now = ms("2026-12-08T09:30:00Z")
    model.prune(history, now)
    assert list(history["stations"]["1"]["g"]) == [str(ms("2026-12-08T09:00:00Z"))]
    payload = model.map_payload(conf, history, now, [], "attr")
    by_id = {s["id"]: s for s in payload["stations"]}
    assert by_id["1"]["grade"] == 3 and by_id["2"]["grade"] is None
    assert [item["symbol"] for item in payload["legend"]] == ["1", "2", "3", "4", "5", "6", "~", "-"]
    details = model.station_payload(conf, history, "1", now, "attr")
    assert details["now"]["code"] == 3
    assert details["pollutants"][0]["key"] == "pm25"
    assert details["pollutants"][0]["hourly"]["value"] == 22.0
    assert len(details["days"]) == 7
    assert details["bands"]["pm25"][0] == [None, 10, 1]
    assert model.station_payload(conf, history, "999", now, "attr") is None


def test_index_codes_sent_by_reference_are_resolved():
    answer = {"userConfiguration": {"networks": [], "specificQualityIndexes": [
        {"id": 1, "parameter": "PM 10", "qualityIndexIntervals": PM25_INTERVALS},
        {"id": 2, "parameter": "NO2", "qualityIndexIntervals": [
            {"minValue": 0, "maxValue": 40, "qualityIndexCode": 902}]},
    ]}}
    conf = model.parse_config(answer)
    assert conf["spec"]["2"]["intervals"] == [[0, 40, 2]]


def test_newest_insufficient_hour_falls_back_to_last_valid_grade():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [recent(1, "2026-12-08T08:00:00Z", 3, 22.0),
                                  recent(1, "2026-12-08T09:00:00Z", 2, 12.0, valid=False)], conf)
    state = model.station_now(history["stations"]["1"], ms("2026-12-08T09:30:00Z"))
    assert state["code"] == 3 and state["time"] == ms("2026-12-08T08:00:00Z")
    state = model.station_now(history["stations"]["1"], ms("2026-12-08T11:30:00Z"))
    assert state["code"] == model.INSUFFICIENT


def test_continuous_score():
    intervals = config()["spec"]["11"]["intervals"]
    assert model.continuous_score(5, intervals) == 1.0
    assert model.continuous_score(15, intervals) == 2.5
    assert model.continuous_score(37.5, intervals) == 4.5
    assert model.continuous_score(80, intervals) == 6.0
    assert model.continuous_score(None, intervals) is None


def test_area_estimate_blends_nearest_stations_by_distance():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [recent(1, "2026-12-08T09:00:00Z", 4, 30.0),
                                  recent(2, "2026-12-08T09:00:00Z", 2, 12.0)], conf)
    now = ms("2026-12-08T09:30:00Z")
    mid = model.area_estimate(conf, history, 44.45, 26.10, 100000, now)
    assert mid["pollutants"]["pm25"]["value"] == 21.0
    assert mid["code"] == 3 and mid["dominant"] == "pm25" and mid["score"] == 3.2
    assert [sid for _d, sid in mid["stations"]] in (["1", "2"], ["2", "1"])
    near = model.area_estimate(conf, history, 44.40, 26.10, 100000, now)
    assert near["code"] == 4 and 29.5 < near["pollutants"]["pm25"]["value"] < 30
    assert near["stations"][0][1] == "1"
    assert model.area_estimate(conf, history, 44.45, 26.10, 100000, now + 4 * H)["code"] is None
    assert model.area_estimate(conf, history, None, None, 100000, now)["code"] is None


def test_prune_drops_future_placeholder_hours():
    history = {"stations": {"1": {"g": {str(ms("2026-12-08T10:00:00Z")): [2, "pm10"],
                                         str(ms("2026-12-08T22:00:00Z")): [0, None]},
                                   "p": {"pm10": {str(ms("2026-12-08T22:00:00Z")): [None, 0]}}}}}
    model.prune(history, ms("2026-12-08T12:05:00Z"))
    assert list(history["stations"]["1"]["g"]) == [str(ms("2026-12-08T10:00:00Z"))]
    assert "pm10" not in history["stations"]["1"]["p"]
    history = {"stations": {"1": {"g": {str(ms("2026-12-08T13:00:00Z")): [0, None]}, "p": {}}}}
    model.prune(history, ms("2026-12-08T12:13:00Z"))
    assert history["stations"]["1"]["g"] == {}


def test_summary_lists_worst_pollutant_first():
    place = {"name": "Home", "grade": {"code": 3, "score": 3.4, "time": ms("2026-12-08T09:00:00Z"), "dominant": "pm25",
                                       "station": "1", "distance": 2.0, "method": "estimate"},
             "official": {"code": 2}, "station": {"name": "B-1", "code": "B-1", "id": "1"},
             "used": [{"code": "B-1", "distance": 2.0}],
             "pollutants": {"no2": {"value": 20.0, "code": 1, "score": 1.5},
                            "pm25": {"value": 21.0, "code": 3, "score": 3.4}},
             "days": [{"date": f"2026-12-0{i}", "code": c} for i, c in enumerate([1, 2, 0, None, 3], start=4)],
             "trend": "worse"}
    out = model.summary(place)
    assert [p["key"] for p in out["pollutants"]] == ["pm25", "no2"]
    assert out["state"] == "moderate" and out["symbol"] == "3" and out["score"] == 3.4
    assert [d["symbol"] for d in out["days"]] == ["2", "~", "-", "3"]
    assert out["nearest_station_grade"] == "acceptable"


def test_score_series_matches_live_estimate_and_has_gaps():
    conf = config()
    history = model.empty_history()
    model.ingest_recent(history, [recent(1, "2026-12-08T09:00:00Z", 4, 30.0),
                                  recent(2, "2026-12-08T09:00:00Z", 2, 12.0),
                                  recent(1, "2026-12-08T05:00:00Z", 2, 12.0)], conf)
    now = ms("2026-12-08T09:30:00Z")
    points = model.score_series(conf, history, 44.45, 26.10, 100000, now, hours=6)
    assert [p["t"][11:16] for p in points] == ["04:00", "05:00", "06:00", "07:00", "08:00", "09:00"]
    live = model.area_estimate(conf, history, 44.45, 26.10, 100000, now)
    assert points[-1]["score"] == live["score"] and points[-1]["grade"] == live["code"]
    assert points[-1]["dominant"] == "PM2.5"
    assert points[0]["score"] is None
    assert points[1]["grade"] == 2 and points[4]["grade"] == 2
    later = model.score_series(conf, history, 44.45, 26.10, 100000, ms("2026-12-08T13:30:00Z"), hours=6)
    assert later[0]["t"][11:16] == "08:00" and later[0]["grade"] == 2
    assert later[-1]["score"] is None
    assert model.score_series(conf, history, None, None, 100000, now) == []


def test_airing_advice_without_grade_has_no_advice():
    assert model.airing_advice(None, 3, 20, 10, 28) == {"clean_air": None, "advice": None}
    assert model.airing_advice(0, 3, 20, 10, 28) == {"clean_air": None, "advice": None}


def test_airing_advice_closed_above_limit():
    assert model.airing_advice(4, 3, 20, 10, 28) == {"clean_air": False, "advice": "closed"}
    assert model.airing_advice(3, 2, 20, 10, 28) == {"clean_air": False, "advice": "closed"}


def test_airing_advice_open_when_mild():
    assert model.airing_advice(2, 3, 20, 10, 28) == {"clean_air": True, "advice": "open"}
    assert model.airing_advice(1, 3, None, 10, 28) == {"clean_air": True, "advice": "open"}


def test_airing_advice_short_when_cold_or_hot():
    assert model.airing_advice(1, 3, 3, 10, 28) == {"clean_air": True, "advice": "short"}
    assert model.airing_advice(1, 3, 30, 10, 28) == {"clean_air": True, "advice": "short"}
