"""Thresholds used by the detectors, with where each number comes from.

EU / RO: Directive 2008/50/EC as transposed by Romanian Law 104/2011.
WHO: WHO global air quality guidelines 2021.
ITU: the temperature-humidity index used by Meteo Romania (ANM).
Values marked "heuristic" are practical starting points, not legal limits.
"""

AIR = {
    "no2": {"unit": "µg/m³", "watch": 100.0, "warning": 200.0, "alert": 400.0,
            "source": "EU/RO hourly limit 200, alert threshold 400 (3 h); watch is heuristic"},
    "so2": {"unit": "µg/m³", "watch": 175.0, "warning": 350.0, "alert": 500.0,
            "source": "EU/RO hourly limit 350, alert threshold 500 (3 h); watch is heuristic"},
    "o3": {"unit": "µg/m³", "watch": 150.0, "warning": 180.0, "alert": 240.0,
           "source": "EU/RO information threshold 180, alert threshold 240; watch is heuristic"},
    "pm10": {"unit": "µg/m³", "watch": 50.0, "warning": 100.0, "daily": 50.0,
             "source": "EU/RO daily limit 50; hourly levels are heuristic"},
    "pm25": {"unit": "µg/m³", "watch": 25.0, "warning": 50.0, "daily": 15.0,
             "source": "WHO daily guideline 15; hourly levels are heuristic"},
    "co": {"unit": "mg/m³", "watch": 5.0, "warning": 10.0,
           "source": "EU/RO 8-hour limit 10 mg/m³; watch is heuristic"},
    "benzene": {"unit": "µg/m³", "watch": 20.0, "warning": 50.0,
                "source": "heuristic (EU/RO annual limit is 5)"},
    "h2s": {"unit": "µg/m³", "watch": 7.0, "warning": 100.0,
            "source": "WHO odour threshold 7 (30 min); warning heuristic below WHO 24 h 150"},
    "nh3": {"unit": "µg/m³", "watch": 200.0, "warning": 400.0, "source": "heuristic"},
    "toluene": {"unit": "µg/m³", "watch": 260.0, "warning": 1000.0,
                "source": "WHO weekly guideline 260; warning heuristic"},
    "xylene": {"unit": "µg/m³", "watch": 200.0, "warning": 800.0, "source": "heuristic"},
    "ethylbenzene": {"unit": "µg/m³", "watch": 200.0, "warning": 800.0, "source": "heuristic"},
}

ANOMALY_FACTOR = 4.0
ANOMALY_MIN_FRACTION = 0.5
REGIONAL_MIN_STATIONS = 3
REGIONAL_MIN_SPREAD_KM = 40.0
LOCAL_RADIUS_KM = 30.0

OZONE_SETUP = {"solar_wm2": 700.0, "temp_c": 30.0, "o3": 120.0}
SMOKE = {"pm25_min": 25.0, "ratio_min": 0.7}
DUST = {"pm10_min": 50.0, "ratio_max": 0.4, "stations_min": 3}
STAGNATION = {"wind_mps": 1.0, "night_start": 18, "night_end": 8}

RAIN = {
    "hour_watch": 10.0, "hour_warning": 20.0,
    "three_h_watch": 20.0, "three_h_warning": 35.0,
    "day_watch": 30.0, "day_warning": 50.0,
    "onset_mm": 1.0,
    "flash_hours_max": 2, "prolonged_hours_min": 6,
    "source": "heuristic, in line with ANM heavy rain wording (l/m² per interval)",
}
WET_GROUND = {"week_watch": 50.0, "week_warning": 100.0, "source": "heuristic"}

STORM = {
    "pressure_drop_3h_watch": 3.0, "pressure_drop_3h_warning": 6.0,
    "wind_watch_mps": 10.8, "wind_warning_mps": 17.2,
    "source": "pressure tendency classes; Beaufort 6 and 8",
}

HEAT = {
    "tmax_watch": 30.0, "tmax_warning": 35.0,
    "itu_watch": 65.0, "itu_warning": 80.0,
    "tropical_night": 20.0, "heatwave_days": 3,
    "source": "ANM: canicula at 35 °C, ITU discomfort 65 and critical 80",
}
COLD = {
    "watch": -15.0, "warning": -20.0,
    "freezing_rain_min": -3.0, "freezing_rain_max": 0.5,
    "source": "heuristic; freezing rain window around 0 °C",
}
FOG = {"rh_min": 97.0, "wind_max_mps": 1.5, "solar_max_wm2": 50.0, "source": "heuristic"}

DROUGHT = {
    "dry_day_mm": 1.0,
    "dry_days_watch": 14, "dry_days_warning": 30,
    "month_rain_watch": 10.0,
    "dry_air_rh": 40.0, "dry_air_tmax": 30.0,
    "min_history_days": 14,
    "source": "heuristic until a year of local history allows comparison with normal",
}

RADIATION = {
    "watch_usvh": 0.3, "warning_usvh": 1.0, "baseline_factor": 2.0,
    "source": "heuristic; typical background 0.05-0.2 µSv/h",
}

STATION = {"silent_hours": 6, "stuck_hours": 12}
