import math

from calitateaer.engine.tracking import estimate_movement

POI = (44.43, 26.10)
NOW = 1_800_000_000


def _point(dx_km, dy_km, arrival_h):
    lat = POI[0] + dy_km / 111.0
    lon = POI[1] + dx_km / (111.0 * math.cos(math.radians(POI[0])))
    return {"lat": lat, "lon": lon, "onset": NOW + arrival_h * 3600}


def _front(heading_deg=45.0, speed_kmh=20.0, eta_h=2.0, offsets=((-60, -40), (-30, -55), (-70, -10), (-40, -45))):
    ux, uy = math.sin(math.radians(heading_deg)), math.cos(math.radians(heading_deg))
    points = [_point(dx, dy, (dx * ux + dy * uy) / speed_kmh + eta_h) for dx, dy in offsets]
    return [point for point in points if point["onset"] <= NOW]


def test_plane_fit_recovers_speed_heading_and_eta():
    movement = estimate_movement(_front(), *POI, NOW, wind={"speed_mps": 5.5, "from_deg": 225})
    assert movement["method"] == "front"
    assert abs(movement["speed_kmh"] - 20) < 0.5
    assert abs(movement["heading_deg"] - 45) < 1
    assert abs(movement["eta_minutes"] - 120) < 3
    assert movement["approaching"] is True
    assert movement["wind_agreement_deg"] < 5


def test_pair_gives_direction_and_eta():
    movement = estimate_movement(_front()[:2], *POI, NOW)
    assert movement["method"] == "pair"
    assert movement["approaching"] is True
    assert movement["eta_minutes"] is not None


def test_single_station_uses_wind_toward_point():
    movement = estimate_movement(_front()[:1], *POI, NOW, wind={"speed_mps": 5.5, "from_deg": 225})
    assert movement["method"] == "wind"
    assert movement["approaching"] is True
    assert movement["eta_minutes"] >= 0


def test_wind_blowing_away_means_not_approaching():
    movement = estimate_movement(_front()[:1], *POI, NOW, wind={"speed_mps": 5.5, "from_deg": 45})
    assert movement["approaching"] is False
    assert movement["note"] == "wind_not_toward_point"


def test_calm_wind_has_no_eta():
    movement = estimate_movement(_front()[:1], *POI, NOW, wind={"speed_mps": 0.2, "from_deg": 225})
    assert movement["eta_minutes"] is None
    assert movement["note"] == "calm_wind"


def test_front_moving_away_is_not_approaching():
    points = _front(heading_deg=225, eta_h=-5, offsets=((60, 40), (30, 55), (45, 10)))
    movement = estimate_movement(points, *POI, NOW)
    assert movement is None or movement["approaching"] is False


def test_nothing_known_returns_none():
    assert estimate_movement([], *POI, NOW) is None
