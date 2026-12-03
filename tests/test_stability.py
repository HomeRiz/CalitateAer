from calitateaer.engine.events import EventLog, eta_band, should_notify
from calitateaer.engine.stability import Stabilizer, build_groups

NOW = 1_800_000_000 - (1_800_000_000 % 3600)


def _raw(kind, key, severity, nearest_km=3.0, category="air", movement=None):
    return {
        "id": f"{kind}:{key}", "kind": kind, "key": key, "category": category, "severity": severity,
        "value": 10.0, "unit": "x", "nearest_km": nearest_km, "direction": "W", "bearing_deg": 270.0,
        "stations": [{"id": "1", "name": "B-7"}], "movement": movement, "details": {},
    }


def test_smog_episode_is_one_group():
    groups = build_groups(
        [
            _raw("pollution", "pm25", "warning"),
            _raw("smoke", "pm25", "warning"),
            _raw("pollution", "pm10", "warning"),
            _raw("stagnation", "inversion", "watch"),
            _raw("pollution", "no2", "watch"),
        ],
        25,
    )
    assert sorted(groups) == ["gas_no2", "particles"]
    assert len(groups["particles"]["members"]) == 4
    assert groups["particles"]["relevance"] == "here"


def test_far_hazard_is_distant_and_does_not_alert():
    groups = build_groups([_raw("ice_risk", "rain", "watch", nearest_km=150, category="cold")], 25)
    assert groups["cold"]["relevance"] == "distant"
    active, _ = Stabilizer().apply("home", groups)
    assert active == []


def test_incoming_needs_confidence_and_eta():
    sure = {"approaching": True, "eta_minutes": 90, "confidence": 0.6}
    unsure = {"approaching": True, "eta_minutes": 90, "confidence": 0.1}
    assert build_groups([_raw("heavy_rain", "rain", "watch", 60, "rain", sure)], 25)["rain"]["relevance"] == "incoming"
    assert build_groups([_raw("heavy_rain", "rain", "watch", 60, "rain", unsure)], 25)["rain"]["relevance"] == "distant"


def test_watch_needs_two_polls_and_clears_after_three_missing():
    stab = Stabilizer()
    stab.apply("home", {})
    watch = build_groups([_raw("pollution", "pm10", "watch")], 25)
    assert stab.apply("home", watch)[0] == []
    assert [item["severity"] for item in stab.apply("home", watch)[0]] == ["watch"]
    assert stab.apply("home", {})[0][0]["held"] is True
    assert stab.apply("home", {})[0] != []
    assert stab.apply("home", {})[0] == []


def test_warning_is_immediate_and_eases_slowly():
    stab = Stabilizer()
    stab.apply("home", {})
    warning = build_groups([_raw("pollution", "pm10", "warning")], 25)
    watch = build_groups([_raw("pollution", "pm10", "watch")], 25)
    assert stab.apply("home", warning)[0][0]["severity"] == "warning"
    assert stab.apply("home", watch)[0][0]["severity"] == "warning"
    assert stab.apply("home", watch)[0][0]["severity"] == "watch"


def test_flapping_value_does_not_flap_the_warning():
    stab = Stabilizer()
    stab.apply("home", {})
    on = build_groups([_raw("pollution", "pm10", "watch")], 25)
    seen = [bool(stab.apply("home", groups)[0]) for groups in (on, on, {}, on, {}, on, {})]
    assert seen == [False, True, True, True, True, True, True]


def test_first_run_is_quiet_and_restored_state_survives():
    stab = Stabilizer()
    groups = build_groups([_raw("pollution", "pm10", "warning")], 25)
    active, first = stab.apply("home", groups)
    log = EventLog()
    entries = log.update("home", active, NOW, initial=first)
    assert first and entries and not any(should_notify(entry) for entry in entries)
    restored = Stabilizer(stab.to_dict())
    assert restored.apply("home", groups)[1] is False


def test_here_reads_in_your_area_not_eta_now():
    groups = build_groups([_raw("pollution", "pm25", "warning", movement={"approaching": True, "eta_minutes": 0, "confidence": 0.3})], 25)
    groups["particles"]["summary"] = "Particle pollution (warning), in your area"
    entries = EventLog().update("home", list(groups.values()), NOW)
    assert [entry["event"] for entry in entries] == ["here"]
    assert entries[0]["importance"] == "major"
    assert "in your area" in entries[0]["message"]


def test_correct_countdown_is_silent_and_band_change_is_logged():
    move = lambda eta: {"approaching": True, "eta_minutes": eta, "confidence": 0.6, "heading_deg": 45, "speed_kmh": 20, "method": "front"}
    log = EventLog()
    item = lambda eta: {**_raw("heavy_rain", "rain", "warning", 60, "rain", move(eta)), "relevance": "incoming", "id": "rain", "group": "rain"}
    log.update("home", [item(300)], NOW)
    assert log.update("home", [item(240)], NOW + 3600) == []
    changed = log.update("home", [item(60)], NOW + 7200)
    assert [entry["event"] for entry in changed] == ["eta_changed"]
    assert changed[0]["importance"] == "major"


def test_eta_bands():
    assert [eta_band(value) for value in (None, 0, 61, 200, 400)] == [None, 0, 1, 2, 3]
