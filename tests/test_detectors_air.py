import datetime as dt
from zoneinfo import ZoneInfo

from calitateaer.engine.context import Context
from calitateaer.engine.detectors_air import (
    ALL_AIR_DETECTORS,
    detect_ozone_setup,
    detect_pollutants,
    detect_smoke_or_dust,
    detect_stagnation,
)
from calitateaer.engine.history import History

NOW = 1_800_000_000 - (1_800_000_000 % 3600)
POI_LAT, POI_LON = 44.43, 26.10
RADIUS_KM = 100
BUCHAREST = ZoneInfo("Europe/Bucharest")


def _history(extra_stations=()):
    history = History()
    history.set_station("1", "A", POI_LAT, POI_LON)
    for station_id, name, lat, lon in extra_stations:
        history.set_station(station_id, name, lat, lon)
    return history


def _ctx(history, now=NOW):
    return Context(history, POI_LAT, POI_LON, now, RADIUS_KM)


def _put(history, station_id, key, value, now=NOW, hours_ago=0):
    history.add(station_id, key, now - hours_ago * 3600, value)


def _fill_hours(history, station_id, key, value, hours, now=NOW):
    for hours_ago in range(1, hours + 1):
        _put(history, station_id, key, value, now=now, hours_ago=hours_ago)


def _local_hour(epoch):
    return dt.datetime.fromtimestamp(epoch, BUCHAREST).hour


def _epoch_at_local_hour(hour):
    for offset in range(24):
        epoch = NOW + offset * 3600
        if _local_hour(epoch) == hour:
            return epoch
    raise AssertionError("no matching local hour")


def _by_key(hazards, kind):
    return [hazard for hazard in hazards if hazard["kind"] == kind]


def test_empty_history_returns_nothing():
    ctx = _ctx(History())
    for detector in ALL_AIR_DETECTORS:
        assert detector(ctx) == []


def test_no2_warning_at_warning_level():
    history = _history()
    _put(history, "1", "no2", 250)
    hazards = detect_pollutants(_ctx(history))
    assert len(hazards) == 1
    hazard = hazards[0]
    assert hazard["category"] == "air"
    assert hazard["kind"] == "pollution"
    assert hazard["key"] == "no2"
    assert hazard["severity"] == "warning"
    assert hazard["threshold"] == 200.0
    assert hazard["details"]["scope"] == "local"
    assert hazard["details"]["alert_threshold_exceeded"] is False


def test_alert_threshold_forces_warning():
    history = _history()
    _put(history, "1", "no2", 450)
    hazard = detect_pollutants(_ctx(history))[0]
    assert hazard["severity"] == "warning"
    assert hazard["details"]["alert_threshold_exceeded"] is True


def test_watch_via_anomaly_against_own_baseline():
    history = _history()
    _fill_hours(history, "1", "no2", 10, hours=7 * 24)
    _put(history, "1", "no2", 60, hours_ago=1)
    _put(history, "1", "no2", 60)
    hazards = detect_pollutants(_ctx(history))
    assert len(hazards) == 1
    assert hazards[0]["severity"] == "watch"
    assert hazards[0]["details"]["anomaly_stations"] == ["A"]


def test_single_hour_spike_is_not_an_anomaly():
    history = _history()
    _fill_hours(history, "1", "no2", 10, hours=7 * 24)
    _put(history, "1", "no2", 60)
    assert detect_pollutants(_ctx(history)) == []


def test_stuck_values_are_ignored():
    history = _history()
    _fill_hours(history, "1", "no2", 150, hours=8)
    _put(history, "1", "no2", 150)
    assert detect_pollutants(_ctx(history)) == []


def test_regional_scope_with_three_distant_stations():
    history = _history(extra_stations=[
        ("2", "B", POI_LAT + 0.5, POI_LON),
        ("3", "C", POI_LAT - 0.5, POI_LON),
    ])
    for station_id in ("1", "2", "3"):
        _put(history, station_id, "no2", 250)
    hazards = detect_pollutants(_ctx(history))
    assert len(hazards) == 1
    assert len(hazards[0]["stations"]) == 3
    assert hazards[0]["details"]["scope"] == "regional"


def test_two_far_stations_are_multi_station_scope():
    history = _history(extra_stations=[("2", "B", POI_LAT + 0.5, POI_LON)])
    for station_id in ("1", "2"):
        _put(history, station_id, "no2", 250)
    hazard = detect_pollutants(_ctx(history))[0]
    assert hazard["details"]["scope"] == "multi_station"


def test_daily_mean_exceeded_gives_watch_for_pm25():
    history = _history()
    for hours_ago in range(1, 25):
        _put(history, "1", "pm25", 19 if hours_ago % 2 else 21, hours_ago=hours_ago)
    _put(history, "1", "pm25", 21)
    hazards = detect_pollutants(_ctx(history))
    pm25 = [hazard for hazard in hazards if hazard["key"] == "pm25"]
    assert len(pm25) == 1
    assert pm25[0]["severity"] == "watch"


def test_smoke_detected_from_fine_particles():
    history = _history()
    _put(history, "1", "pm25", 40)
    _put(history, "1", "pm10", 50)
    _put(history, "1", "co", 1.2)
    smoke = _by_key(detect_smoke_or_dust(_ctx(history)), "smoke")
    assert len(smoke) == 1
    assert smoke[0]["key"] == "pm25"
    assert smoke[0]["severity"] == "watch"
    assert smoke[0]["details"]["co"][0]["value"] == 1.2
    assert smoke[0]["details"]["ratio"][0]["value"] == 0.8


def test_smoke_warning_at_double_minimum():
    history = _history()
    _put(history, "1", "pm25", 60)
    _put(history, "1", "pm10", 70)
    smoke = _by_key(detect_smoke_or_dust(_ctx(history)), "smoke")
    assert smoke[0]["severity"] == "warning"


def test_dust_needs_three_stations():
    history = _history(extra_stations=[
        ("2", "B", POI_LAT + 0.1, POI_LON),
        ("3", "C", POI_LAT - 0.1, POI_LON),
    ])
    _put(history, "1", "pm10", 120)
    _put(history, "1", "pm25", 20)
    _put(history, "2", "pm10", 120)
    _put(history, "2", "pm25", 20)
    assert _by_key(detect_smoke_or_dust(_ctx(history)), "dust") == []

    _put(history, "3", "pm10", 120)
    _put(history, "3", "pm25", 20)
    dust = _by_key(detect_smoke_or_dust(_ctx(history)), "dust")
    assert len(dust) == 1
    assert dust[0]["severity"] == "warning"
    assert len(dust[0]["stations"]) == 3


def test_ozone_setup_on_sunny_hot_day():
    history = _history()
    _put(history, "1", "solar", 800)
    _put(history, "1", "temp", 32)
    _put(history, "1", "o3", 130)
    hazards = detect_ozone_setup(_ctx(history))
    assert len(hazards) == 1
    assert hazards[0]["kind"] == "ozone_episode"
    assert hazards[0]["key"] == "o3"
    assert hazards[0]["severity"] == "watch"
    assert hazards[0]["value"] == 130.0


def test_ozone_setup_needs_sunshine():
    history = _history()
    _put(history, "1", "solar", 600)
    _put(history, "1", "temp", 32)
    _put(history, "1", "o3", 130)
    assert detect_ozone_setup(_ctx(history)) == []


def _calm_rising_pm10(history, station_id, now):
    _put(history, station_id, "wind_speed", 0.5, now=now)
    _put(history, station_id, "pm10", 20, now=now, hours_ago=3)
    _put(history, station_id, "pm10", 40, now=now)


def test_stagnation_at_night():
    night = _epoch_at_local_hour(23)
    history = _history()
    _calm_rising_pm10(history, "1", night)
    hazards = detect_stagnation(_ctx(history, now=night))
    assert len(hazards) == 1
    assert hazards[0]["kind"] == "stagnation"
    assert hazards[0]["key"] == "inversion"
    assert hazards[0]["severity"] == "watch"
    assert hazards[0]["details"] == {"stations": 1}


def test_stagnation_ignored_during_the_day():
    day = _epoch_at_local_hour(12)
    history = _history()
    _calm_rising_pm10(history, "1", day)
    assert detect_stagnation(_ctx(history, now=day)) == []
