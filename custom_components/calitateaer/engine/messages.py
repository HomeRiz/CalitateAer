"""Human-readable texts for hazards and log entries (English and Romanian)."""
from __future__ import annotations

from .geo import compass8

TITLES = {
    "pollution": {"en": "High {param}", "ro": "{param} ridicat"},
    "ozone_episode": {"en": "Ozone episode likely", "ro": "Episod de ozon probabil"},
    "smoke": {"en": "Smoke (combustion)", "ro": "Fum (ardere)"},
    "dust": {"en": "Dust intrusion", "ro": "Intruziune de praf"},
    "stagnation": {"en": "Stagnant air (inversion)", "ro": "Aer stagnant (inversiune)"},
    "radiation": {"en": "Elevated radiation", "ro": "Radiatie crescuta"},
    "heavy_rain": {"en": "Heavy rain", "ro": "Ploaie abundenta"},
    "rain_area": {"en": "Rain area nearby", "ro": "Zona de ploaie in apropiere"},
    "wet_ground": {"en": "Saturated ground", "ro": "Sol saturat"},
    "flood_risk": {"en": "Flood risk", "ro": "Risc de inundatii"},
    "pressure_drop": {"en": "Rapid pressure drop (storm)", "ro": "Scadere rapida a presiunii (furtuna)"},
    "strong_wind": {"en": "Strong wind", "ro": "Vant puternic"},
    "heat": {"en": "Heat", "ro": "Canicula"},
    "extreme_cold": {"en": "Extreme cold", "ro": "Ger"},
    "freezing_rain": {"en": "Freezing rain", "ro": "Ploaie inghetata"},
    "ice_risk": {"en": "Ice risk", "ro": "Risc de polei"},
    "fog": {"en": "Fog", "ro": "Ceata"},
    "drought": {"en": "Drought conditions", "ro": "Seceta"},
    "station_silent": {"en": "Station not reporting", "ro": "Statie fara date"},
    "stuck_sensor": {"en": "Sensor value stuck", "ro": "Senzor blocat"},
}

GROUP_TITLES = {
    "particles": {"en": "Particle pollution", "ro": "Poluare cu particule"},
    "ozone": {"en": "Ozone", "ro": "Ozon"},
    "gas": {"en": "High {param}", "ro": "{param} ridicat"},
    "rain": {"en": "Heavy rain", "ro": "Ploaie abundenta"},
    "storm": {"en": "Storm", "ro": "Furtuna"},
    "heat": {"en": "Heat", "ro": "Canicula"},
    "cold": {"en": "Cold and ice", "ro": "Ger si polei"},
    "fog": {"en": "Fog", "ro": "Ceata"},
    "drought": {"en": "Drought", "ro": "Seceta"},
    "radiation": {"en": "Elevated radiation", "ro": "Radiatie crescuta"},
    "station": {"en": "Station problem", "ro": "Problema statie"},
}

ADVICE = {
    "particles": {
        "en": "Keep windows closed, set ventilation to recirculate, run an air purifier; limit outdoor exercise.",
        "ro": "Tine geamurile inchise, ventilatia pe recirculare, porneste purificatorul; limiteaza efortul afara.",
    },
    "ozone": {
        "en": "Avoid outdoor exertion between 12:00 and 19:00; ventilate early in the morning.",
        "ro": "Evita efortul afara intre 12:00 si 19:00; aeriseste dimineata devreme.",
    },
    "gas": {
        "en": "Keep windows closed and avoid the area near the affected station.",
        "ro": "Tine geamurile inchise si evita zona statiei afectate.",
    },
    "rain": {
        "en": "Check drains and the basement pump, move the car away from underpasses and low ground.",
        "ro": "Verifica scurgerile si pompa din subsol, muta masina din pasaje si zone joase.",
    },
    "storm": {
        "en": "Secure balcony and garden items, park away from trees.",
        "ro": "Asigura obiectele de pe balcon si din curte, parcheaza departe de copaci.",
    },
    "heat": {
        "en": "Keep shutters closed by day, ventilate at night, drink water, check on older relatives.",
        "ro": "Tine jaluzelele trase ziua, aeriseste noaptea, bea apa, verifica rudele in varsta.",
    },
    "cold": {
        "en": "Expect icy roads and pavements; protect exposed pipes.",
        "ro": "Drumuri si trotuare cu gheata; protejeaza conductele expuse.",
    },
    "fog": {"en": "Low visibility on the roads.", "ro": "Vizibilitate redusa pe drumuri."},
    "drought": {
        "en": "Water the garden in the evening; no open fires outdoors.",
        "ro": "Uda gradina seara; fara foc deschis afara.",
    },
    "radiation": {
        "en": "Stay indoors, close windows and follow official instructions (CNCAN, RO-ALERT).",
        "ro": "Ramai in casa, inchide geamurile si urmeaza instructiunile oficiale (CNCAN, RO-ALERT).",
    },
}

PARAMS = {
    "no2": "NO2", "so2": "SO2", "o3": "O3", "pm10": "PM10", "pm25": "PM2.5", "co": "CO",
    "benzene": "benzene", "h2s": "H2S", "nh3": "NH3", "toluene": "toluene",
    "xylene": "xylene", "ethylbenzene": "ethylbenzene",
}

SEVERITY = {"watch": {"en": "watch", "ro": "atentie"}, "warning": {"en": "warning", "ro": "avertizare"}}

LOG = {
    "started": {
        "en": "{title} ({severity}) detected at {stations}.",
        "ro": "{title} ({severity}) detectat la {stations}.",
    },
    "here": {
        "en": "{title} ({severity}) in your area: {detail}.",
        "ro": "{title} ({severity}) in zona ta: {detail}.",
    },
    "ended": {"en": "{title} has cleared.", "ro": "{title} a disparut."},
    "all_clear": {"en": "All clear: {title} is over.", "ro": "Gata: {title} s-a incheiat."},
    "escalated": {"en": "{title} raised to {severity}.", "ro": "{title} a crescut la {severity}."},
    "eased": {"en": "{title} eased to {severity}.", "ro": "{title} a scazut la {severity}."},
    "approaching": {
        "en": "{title} is heading toward you from the {direction} at {speed} km/h, ETA {eta}.",
        "ro": "{title} se indreapta spre tine dinspre {direction} cu {speed} km/h, ETA {eta}.",
    },
    "not_approaching": {
        "en": "{title} is no longer heading toward you ({reason}).",
        "ro": "{title} nu se mai indreapta spre tine ({reason}).",
    },
    "eta_changed": {
        "en": "{title}: ETA changed from {old_eta} to {eta} ({reason}).",
        "ro": "{title}: ETA s-a schimbat din {old_eta} in {eta} ({reason}).",
    },
    "direction_changed": {
        "en": "{title} changed course: now moving toward the {heading} (was {old_heading}).",
        "ro": "{title} si-a schimbat directia: acum se deplaseaza spre {heading} (inainte {old_heading}).",
    },
}

REASONS = {
    "slowed": {"en": "slowed from {old_speed} to {speed} km/h", "ro": "a incetinit de la {old_speed} la {speed} km/h"},
    "sped_up": {"en": "sped up from {old_speed} to {speed} km/h", "ro": "a accelerat de la {old_speed} la {speed} km/h"},
    "turned": {"en": "direction shifted {turn}°", "ro": "directia s-a schimbat cu {turn}°"},
    "wind_shift": {"en": "the wind shifted", "ro": "vantul si-a schimbat directia"},
    "calm_wind": {"en": "the wind calmed", "ro": "vantul s-a calmat"},
    "passed": {"en": "expected arrival time passed", "ro": "ora estimata a trecut"},
    "new_data": {"en": "new measurements", "ro": "masuratori noi"},
    "unknown": {"en": "not enough data", "ro": "date insuficiente"},
}

UNKNOWN_ETA = {"en": "unknown", "ro": "necunoscut"}
NOW_ETA = {"en": "now", "ro": "acum"}


def pick(table: dict, language: str) -> str:
    """Return the text for a language, falling back to English."""
    return table.get(language) or table["en"]


def _group_family(group: str) -> str:
    """gas_no2 and friends share one title and advice."""
    return "gas" if group.startswith("gas_") else group


def title(item: dict, language: str) -> str:
    """Return the localized title of a hazard or hazard group."""
    group = item.get("group")
    if group and item.get("id") == group:
        template = pick(GROUP_TITLES.get(_group_family(group), {"en": group}), language)
    else:
        template = pick(TITLES.get(item["kind"], {"en": item["kind"]}), language)
    return template.format(param=PARAMS.get(item["key"], item["key"]))


def advice(item: dict, language: str) -> str | None:
    """What to do about a hazard group, or None."""
    table = ADVICE.get(_group_family(item.get("group") or ""))
    return pick(table, language) if table else None


def severity_label(severity: str, language: str) -> str:
    """Return the localized severity word."""
    return pick(SEVERITY.get(severity, {"en": severity}), language)


def eta_text(minutes, language: str) -> str:
    """Format an ETA in minutes as minutes, hours or days."""
    if minutes is None:
        return pick(UNKNOWN_ETA, language)
    if minutes <= 0:
        return pick(NOW_ETA, language)
    if minutes < 90:
        return f"~{int(minutes)} min"
    hours = minutes / 60.0
    if hours < 36:
        return f"~{hours:.1f} h"
    return f"~{hours / 24.0:.1f} " + ("days" if language != "ro" else "zile")


def direction_text(bearing, language: str) -> str:
    """Return a compass direction, unknown when missing."""
    return compass8(bearing) or pick(UNKNOWN_ETA, language)


def summary(item: dict, language: str) -> str:
    """One line describing a hazard, ready for notifications."""
    parts = [f"{title(item, language)} ({severity_label(item['severity'], language)})"]
    if item.get("value") is not None and item.get("unit"):
        parts.append(f"{item['value']:g} {item['unit']}")
    movement = item.get("movement") or {}
    if item.get("relevance") == "here":
        parts.append("in your area" if language != "ro" else "in zona ta")
    else:
        if item.get("direction"):
            parts.append(("from " if language != "ro" else "dinspre ") + item["direction"])
        if item.get("nearest_km") is not None:
            parts.append(f"{item['nearest_km']:.0f} km")
        if movement.get("approaching"):
            parts.append("ETA " + eta_text(movement.get("eta_minutes"), language))
    return ", ".join(parts)
