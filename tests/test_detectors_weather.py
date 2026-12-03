import datetime as dt

import pytest

from calitateaer.engine.context import Context
from calitateaer.engine.detectors_weather import (
    ALL_WEATHER_DETECTORS,
    detect_cold,
    detect_drought,
    detect_flood_risk,
    detect_fog,
    detect_heat,
    detect_heavy_rain,
    detect_rain_approaching,
    detect_station_health,
    detect_storm,
    detect_wet_ground,
)
from calitateaer.engine.history import HOUR, History

NOW = 1_800_000_000 - (1_800_000_000 % 3600)
DAY = 86400


def _day(days_ago):
    return dt.datetime.fromtimestamp(NOW - days_ago * DAY, dt.timezone.utc).date().isoformat()


def _series(*values):
    """Hourly values, newest first, the first one at NOW."""
    return [(NOW - index * HOUR, value) for index, value in enumerate(values)]


def _ctx(hourly=None, daily=None, first_seen=None):
    history = History()
    history.set_station("1", "Alpha", 44.43, 26.10)
    history.set_station("2", "Beta", 44.45, 26.12)
    for station_id, series in (hourly or {}).items():
        for key, points in series.items():
            for epoch, value in points:
                history.add(station_id, key, epoch, value)
    for station_id, days in (daily or {}).items():
        history.daily.setdefault(station_id, {}).update(days)
    if first_seen is not None:
        history.first_seen = first_seen
    return Context(history, 44.43, 26.10, NOW, 100)


def _one(hazards, kind):
    matches = [hazard for hazard in hazards if hazard["kind"] == kind]
    assert len(matches) == 1, [hazard["kind"] for hazard in hazards]
    return matches[0]


def _kinds(hazards):
    return [hazard["kind"] for hazard in hazards]


def test_flash_heavy_rain_is_warning():
    ctx = _ctx({"1": {"rain": _series(25)}})
    hazard = _one(detect_heavy_rain(ctx), "heavy_rain")
    assert hazard["severity"] == "warning"
    assert hazard["value"] == 25
    assert hazard["threshold"] == 20
    assert hazard["details"]["stations"]["1"]["character"] == "flash"


def test_prolonged_rain_is_watch_from_day_total():
    ctx = _ctx({"1": {"rain": _series(*[4.0] * 8)}})
    hazard = _one(detect_heavy_rain(ctx), "heavy_rain")
    assert hazard["severity"] == "watch"
    assert hazard["value"] == 32
    assert hazard["details"]["stations"]["1"]["character"] == "prolonged"


def test_heavy_rain_value_and_threshold_come_from_the_worst_severity():
    ctx = _ctx({"1": {"rain": _series(25)}, "2": {"rain": _series(*[4.5] * 8)}})
    hazard = _one(detect_heavy_rain(ctx), "heavy_rain")
    assert hazard["severity"] == "warning"
    assert hazard["value"] == 25
    assert hazard["threshold"] == 20


def test_two_stations_at_six_mm_form_rain_area_not_heavy_rain():
    ctx = _ctx({"1": {"rain": _series(6)}, "2": {"rain": _series(6)}})
    assert detect_heavy_rain(ctx) == []
    hazard = _one(detect_rain_approaching(ctx), "rain_area")
    assert hazard["severity"] == "watch"
    assert hazard["value"] == 6
    assert [station["id"] for station in hazard["stations"]] == ["1", "2"]
    assert len(hazard["onsets"]) == 2


def test_wet_ground_with_heavy_rain_is_flood_risk():
    ctx = _ctx(
        {"1": {"rain": _series(25)}},
        daily={"1": {_day(k): {"rain_sum": 12.0} for k in range(1, 6)}},
    )
    wet = _one(detect_wet_ground(ctx), "wet_ground")
    assert wet["severity"] == "watch"
    assert wet["value"] == 60
    flood = _one(detect_flood_risk(ctx), "flood_risk")
    assert flood["severity"] == "warning"
    assert flood["details"]["flood_risk"] is True


def test_pressure_drop_of_seven_hpa_in_three_hours_is_warning():
    ctx = _ctx({"1": {"pressure": _series(1013, 1016.5, 1018, 1020)}})
    hazard = _one(detect_storm(ctx), "pressure_drop")
    assert hazard["severity"] == "warning"
    assert hazard["value"] == 7
    assert hazard["unit"] == "hPa"
    assert hazard["onsets"][0]["onset"] == NOW


def test_strong_wind_is_warning():
    ctx = _ctx({"1": {"wind_speed": _series(18)}})
    hazard = _one(detect_storm(ctx), "strong_wind")
    assert hazard["severity"] == "warning"
    assert hazard["value"] == 18
    assert hazard["onsets"][0]["onset"] == NOW


def test_heat_warning_with_itu():
    ctx = _ctx({"1": {"temp": _series(36), "humidity": _series(30)}})
    hazard = _one(detect_heat(ctx), "heat")
    assert hazard["severity"] == "warning"
    assert hazard["value"] == 36
    assert abs(hazard["details"]["stations"]["1"]["itu"] - 81.9) < 0.1


def test_heatwave_of_three_days_is_warning():
    ctx = _ctx(
        {"1": {"temp": _series(30)}},
        daily={"1": {_day(k): {"temp_max": 36.0} for k in (1, 2, 3)}},
    )
    hazard = _one(detect_heat(ctx), "heat")
    assert hazard["severity"] == "warning"
    assert hazard["details"]["heatwave_days"] == 3


def test_freezing_rain_at_minus_one_with_rain_is_warning():
    ctx = _ctx({"1": {"temp": _series(-1), "rain": _series(1.0)}})
    hazards = detect_cold(ctx)
    assert _kinds(hazards) == ["freezing_rain"]
    assert hazards[0]["severity"] == "warning"


def test_fog_at_high_humidity_and_calm_air_is_watch():
    ctx = _ctx({"1": {"humidity": _series(98), "wind_speed": _series(0.5)}})
    hazard = _one(detect_fog(ctx), "fog")
    assert hazard["severity"] == "watch"
    assert hazard["value"] == 98


def test_drought_skipped_with_little_history():
    daily = {"1": {_day(k): {"rain_sum": 0.0} for k in range(1, 21)}}
    ctx = _ctx({"1": {"temp": _series(10)}}, daily=daily, first_seen=NOW - 3 * DAY)
    assert detect_drought(ctx) == []


def test_drought_flagged_with_twenty_day_dry_streak():
    daily = {"1": {_day(k): {"rain_sum": 0.0} for k in range(1, 21)}}
    ctx = _ctx({"1": {"temp": _series(10)}}, daily=daily, first_seen=NOW - 40 * DAY)
    hazard = _one(detect_drought(ctx), "drought")
    assert hazard["severity"] == "watch"
    assert hazard["value"] == 20
    assert hazard["unit"] == "days"
    assert hazard["details"]["history_days"] == 40


def test_silent_station_is_reported():
    ctx = _ctx({"1": {"temp": [(NOW - 10 * HOUR, 5.0)]}})
    hazards = detect_station_health(ctx)
    assert _kinds(hazards) == ["station_silent"]
    assert hazards[0]["severity"] == "watch"


def test_repeated_non_zero_value_is_stuck_sensor():
    ctx = _ctx({"1": {"humidity": _series(50, 50, 50, 50, 50, 50)}})
    assert _kinds(detect_station_health(ctx)) == ["stuck_sensor"]


@pytest.mark.parametrize("detector", ALL_WEATHER_DETECTORS)
def test_empty_history_returns_empty_list(detector):
    assert detector(_ctx()) == []


def test_heatwave_survives_cool_morning_of_today():
    from calitateaer.engine.context import Context
    from calitateaer.engine.detectors_weather import _heatwave_days
    from calitateaer.engine.history import History
    import datetime as dt
    history = History()
    history.set_station("1", "A", 44.43, 26.10)
    now = 1_800_000_000 - (1_800_000_000 % 3600)
    history.add("1", "temp", now, 24.0)
    ctx = Context(history, 44.43, 26.10, now, 100)
    today = ctx.local_time().date()
    history.daily["1"] = {}
    for back in (3, 2, 1):
        history.daily["1"][(today - dt.timedelta(days=back)).isoformat()] = {"temp_max": 36.0}
    history.daily["1"][today.isoformat()] = {"temp_max": 24.0}
    assert _heatwave_days(ctx, "1") == 3
