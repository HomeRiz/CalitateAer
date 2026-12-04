# CalitateAer - RNMCA Air Quality for Home Assistant

<img width="100" alt="CalitateAer integration icon" src="https://raw.githubusercontent.com/HomeRiz/CalitateAer/refs/heads/main/custom_components/calitateaer/brand/icon.png" />

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Home Assistant custom integration for the Romanian National Air Quality Monitoring Network (RNMCA), built on the public [calitateaer.ro](https://www.calitateaer.ro) API.

> **Not affiliated with RNMCA:** this is an independent community project. It is not made, endorsed or supported by RNMCA, the Ministry of Environment, Waters and Forests or ANPM. The icon is the project's own.
>
> **Disclaimer:** CalitateAer is a community project for everyday monitoring. It is not an official, safety-critical or emergency alert system. Warnings and arrival estimates are heuristics. Always rely on official sources for decisions that affect health or safety.

---

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Getting API Credentials](#getting-api-credentials)
- [Installation](#installation)
- [Configuration](#configuration)
- [Data Updates](#data-updates)
- [Entities](#entities)
- [Early-warning system](#early-warning-system)
- [Warning map card](#warning-map-card)
- [Automation Examples](#automation-examples)
- [Blueprint](#blueprint)
- [Documentation](#documentation)
- [Legal and Data Notes](#legal-and-data-notes)
- [Contributing](#contributing)

---

## Features

- Discovers official RNMCA stations within a configurable radius (up to 250 km) of each location you define
- Creates sensors for pollutants (PM10, PM2.5, NO2, SO2, O3, CO, benzene, H2S, NH3 and more) and weather values (wind speed and direction, temperature, humidity, pressure, solar radiation, precipitation)
- **Early-warning system** per location: pollution, smoke, dust, heavy rain and flood risk, storms, heat, cold and ice, fog, drought and (with your own sensors) radiation, each with direction, distance and an estimated time of arrival
- **Event log** that explains every change, for example when a front slows down or the wind turns
- **Local history** kept in Home Assistant, well beyond the 7 days the API holds
- **Warning map card** with wind, rain, pollutant and hazard layers
- **Area estimates** for each parameter, combining nearby stations weighted by distance
- **Multiple points of interest**: home, work, family or any custom coordinates
- Station coordinates exposed for Home Assistant map cards
- Labels in Romanian, English, French, Spanish, Italian and German

---

## Requirements

- Home Assistant **2024.1.0** or newer
- RNMCA API credentials (free, issued on request by MMAP, see below)

---

## Getting API Credentials

The RNMCA API requires a username and password issued by the Romanian Ministry of Environment, Waters and Forests (MMAP).

1. Open the official page: [calitateaer.ro/public/webservice-page](https://www.calitateaer.ro/public/webservice-page/)
2. Submit the request form. You will need your name (or company name), personal or company ID, email address, the reason for the request, the API module(s) you want, the preferred data language (Romanian or English), and acceptance of the Terms and Conditions.
3. Wait for approval. Requests are reviewed manually and can take up to **10 business days**. Credentials arrive by email.

Credentials are personal and non-transferable. See [TERMS_AND_CONDITIONS.md](TERMS_AND_CONDITIONS.md) for details.

---

## Installation

### HACS (recommended)

1. Open **HACS** in Home Assistant.
2. Open the three-dot menu and choose **Custom repositories**.
3. Add `https://github.com/HomeRiz/CalitateAer` with the category **Integration**.
4. Search for **RNMCA Air Quality** and install it.
5. Restart Home Assistant.

### Manual

1. Download or clone this repository.
2. Copy `custom_components/calitateaer` into your Home Assistant `config/custom_components/` folder:
   ```
   config/
   └── custom_components/
       └── calitateaer/
   ```
3. Restart Home Assistant.

---

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **RNMCA Air Quality**.
3. Enter your RNMCA API **username** and **password**.
4. Choose the **language** for entity names and labels.
5. Pick how to set a location: Home Assistant map, address lookup or manual coordinates.
6. Add one or more **points of interest** and set the monitoring **radius** with the slider, from 1 to 250 km (default 100 km). Pull it to the end (251) for every station in Romania.

Radius, language and points of interest can be changed later from the integration **Configure** menu.

### Home Assistant zones

In **Configure**, pick any of your Home Assistant zones to monitor. Each zone becomes a point of interest with its own warnings and area estimates, and follows the zone if you move or rename it. When you create a new zone, a notice in **Settings → Repairs** offers to add it; ignore it if you do not want that zone monitored. A zone at the same spot as an existing point (usually the home zone) is skipped.

Stations shared by several points get one set of sensors, owned by the first point that covers them, so adding a point never duplicates station sensors.

---

## Data Updates

The integration polls the Simplified Data API once an hour, the rate the API documentation recommends, and asks for the last 3 hours each time so a missed poll is filled in. On the very first run it asks once for the last 24 hours to start the local history. The station configuration is read once per start.

- Stations and parameters report on their own measurement cycles, so sensors do not all change at the same time.
- The data is not real-time. Avoid automations that force frequent manual refreshes: they will not return newer values and count against your API rate limit.

See [API.md](API.md) for how data is fetched and combined.

---

## Entities

For each point of interest the integration creates:

| Entity | Description |
|---|---|
| **Early warning** | State `clear`, `watch` or `warning`, with event details, direction and ETA as attributes |
| **Area estimate** (one per parameter) | Local value estimated from nearby stations with inverse-distance weighting |
| **Area weather** | Combined wind speed, direction, compass sector and pressure estimate |
| **Hazard sensors** (air, rain and flood, storm, heat, cold and ice, fog, drought, radiation, station health) | `clear`, `watch` or `warning` per category, with the top hazard and its ETA as attributes |
| **Hazard arrival** | Minutes until the soonest hazard reaches the location; unknown when nothing is heading your way |
| **Warning log** | Latest log message; the last 30 entries are in the `entries` attribute |
| **Station sensors** | Every measurement of every station within the radius. Moving-average series, which repeat the hourly values, start disabled. Station details such as coordinates and QA state stay out of the recorder database |

A single **National stations** sensor also reports how many RNMCA stations currently have data.

Versions before 1.6.0 created station sensors disabled. Updating to 1.6.0 turns on the ones the integration disabled; sensors you disabled yourself stay off. A large radius means many sensors: 250 km around Bucharest is about 120 stations and 1,900 sensors, so pick the radius you actually need.

Sensors are created only for parameters that a station actually reports, and a station's general index only once the station publishes one. A station sensor without data is hidden at once and disabled after 6 hourly polls in a row without data; it is enabled and shown again on the first poll that has data. Sensors you hid or disabled yourself are left alone. Each enable or disable makes Home Assistant reload the integration once, using the last answer, so no extra API call is made. A parameter listed by a station but never measured (for example benzene at some stations) gets no entity. Area estimates follow the same rule.

### Air Quality Index

RNMCA uses a 1 to 6 index:

| Code | Meaning |
|---|---|
| 1 | Good |
| 2 | Acceptable |
| 3 | Moderate |
| 4 | Bad |
| 5 | Very bad |
| 6 | Extremely bad |

The early-warning sensor switches to **watch** at index 3 and **warning** at index 4 or above. For parameters without an index code (PM10, PM2.5, NO2, SO2, O3, CO, benzene, H2S, NH3, wind speed, solar radiation, air temperature) conservative fallback thresholds apply.

### Early-warning attributes

| Attribute | Description |
|---|---|
| `state_label` | State translated into the configured language |
| `event_count`, `warning_count`, `watch_count` | Number of detected events by level |
| `nearest_event_distance_km` | Distance to the closest event |
| `primary_direction_from_poi` | Direction of the main event relative to the location |
| `primary_eta_minutes` | Estimated arrival time of the main event, when wind data allows it |
| `top_event_summary` | Short text description, ready for notifications |

The entity state is always the English key (`clear`, `watch`, `warning`), whatever the label language, so automations work the same in every language.

---

## Early-warning system

After every poll the integration stores the new readings locally, checks every station within the radius of each location and compares the result with the previous hour.

### What it watches

| Category | Hazard | Based on |
|---|---|---|
| Air | High pollutant level | Hourly values against EU/Romanian limits (NO2 200, SO2 350, O3 180, CO 10 mg/m³) and practical watch levels; alert thresholds (NO2 400, SO2 500, O3 240) always mean `warning` |
| Air | Unusual spike | A value 4 times the station's own 7-day median, even below the limit (chemical release, fire) |
| Air | Smoke | High PM2.5 with PM2.5 making up most of PM10 |
| Air | Dust intrusion | High PM10 dominated by coarse particles at 3 or more stations |
| Air | Ozone episode | Strong sun, 30 °C or more and rising ozone |
| Air | Stagnant air | Calm night air with pollution building up (inversion) |
| Rain | Heavy rain | 10 / 20 mm in 1 hour, 20 / 35 mm in 3 hours or 30 / 50 mm in 24 hours (watch / warning), classified as flash, showers or prolonged |
| Rain | Rain area nearby | Rain at several stations around you, tracked as it moves |
| Rain | Saturated ground and flood risk | 50 / 100 mm in 7 days; heavy rain on saturated ground raises a flood-risk warning |
| Storm | Pressure drop, strong wind | 3 / 6 hPa fall in 3 hours; wind of 10.8 / 17.2 m/s |
| Heat | Heat and heatwave | 30 / 35 °C, the temperature-humidity index (ITU) of 65 / 80, 3 days in a row at 35 °C, tropical nights |
| Cold | Extreme cold, freezing rain, ice | -15 / -20 °C; rain between -3 and 0.5 °C; wet ground below 0 °C |
| Fog | Fog | Humidity of 97 % or more with almost no wind |
| Drought | Dry spell and dry air | 14 / 30 days without 1 mm of rain, under 10 mm in 30 days, dry hot air (fire weather); starts after 14 days of local history |
| Radiation | Elevated dose rate | Your own dose-rate sensors above 0.3 / 1.0 µSv/h or twice their normal level |
| Station | Silent or stuck stations | No data for 6 hours, or a value that does not change |

Watch levels and several warning levels are practical starting points, not legal limits. Each threshold and its source is listed in `engine/thresholds.py`.

### Direction and arrival time

When a hazard is seen at several stations, the time it reached each one shows how it moves. With three or more stations a plane is fitted through those times, which gives its direction, its speed and when it should reach your location. With two stations the line between them is used. With one station the measured wind carries it. When wind data is available, the fitted direction is compared with the wind. The method used and its confidence are in the attributes.

Every hazard reports where it is now (direction and distance from your location), whether it is heading your way, its speed and its ETA in minutes.

### Calm by design

Readings move a little every hour. The integration filters that out so you only hear about things that matter:

- **One warning per phenomenon.** A winter smog episode is one "Particle pollution" warning, with high PM2.5, smoke and stagnant air listed as its parts, not four separate alerts.
- **Your area first.** Hazards within the **alert radius** (Configure, default 25 km) count as *in your area*. Farther ones only raise a warning when they are heading your way, will arrive within 6 hours and the estimate is reliable enough. Everything else is shown on the map and in the `distant` attribute, without alerting.
- **Hysteresis.** A watch must show up in two polls in a row before it starts, and a warning must be gone for three polls before it ends. A warning steps down to a watch only after two calmer polls. Warnings start at once.
- **Meaningful ETA updates.** An arrival that counts down as expected stays silent. The log speaks up only when the arrival moves to another band (within 1 hour, 1 to 3 hours, 3 to 6 hours, later).
- **Quiet restarts.** The first evaluation after installing is logged but not announced, and the state survives restarts. Warning sensors keep their last state with `stale: true` while the API has a hiccup, instead of going unavailable.
- **Advice.** Each warning carries a short *what to do* line, for example closing windows and running a purifier during smog.

### Event log

Each poll is compared with the previous one and changes are written in plain language, for example:

- `Particle pollution (warning) in your area: PM2.5 160 µg/m³.`
- `Heavy rain (watch) detected at GR-1, B-6.`
- `Heavy rain is heading toward you from the SW at 22 km/h, ETA ~2.0 h.`
- `Heavy rain: ETA changed from ~2.0 h to ~4.0 h (slowed from 22 to 11 km/h).`
- `High PM10 is no longer heading toward you (the wind shifted).`

Every entry has an importance:

| Importance | When |
|---|---|
| `major` | A warning starts or escalates in your area, a hazard will arrive within 3 hours with a reliable estimate, or a warning is over (all clear) |
| `minor` | A watch starts, eases or ends |
| `info` | ETA bands, course changes and other context; logged only |

Messages are in English or Romanian. Entries of `minor` and `major` importance are also fired as a `calitateaer_warning` event (station problems and the first run never are), so automations can react to them directly:

```yaml
trigger:
  - platform: event
    event_type: calitateaer_warning
    event_data:
      importance: major
action:
  - service: notify.mobile_app_your_phone
    data:
      message: "{{ trigger.event.data.message }}"
```

### Services

| Service | What it does |
|---|---|
| `calitateaer.get_summary` | Returns the active warnings, advice, farther-away hazards and recent log for each location. Use it with `response_variable` in scripts or briefings |
| `calitateaer.acknowledge` | Mutes notifications for active warnings (all, or one group such as `particles`, or one category such as `rain`) until they get worse or end |
| `calitateaer.snooze` | Mutes all early-warning events for up to 72 hours; `hours: 0` cancels |

The diagnostics download (device page, three dots) shows the last poll, history size and the state of every warning, with credentials and coordinates removed.

### Local history

Hourly readings for stations near your locations are kept for 8 days and daily summaries (rain, temperature, humidity, wind) for 400 days, in Home Assistant's own storage. Drought and heatwave checks get better as the history grows. Removing the integration deletes the history.

### Radiation

RNMCA does not measure radiation. In **Configure** you can pick dose-rate sensors you already have in Home Assistant (a Geiger counter, or an integration that reads public EURDEP stations). Values in µSv/h, nSv/h or mSv/h are accepted. A sensor with `latitude` and `longitude` attributes is placed on the map, otherwise your home location is used.

---

## Warning map card

The integration ships a dashboard card and loads it automatically. Add it with:

```yaml
type: custom:calitateaer-warning-map
warning_entity: sensor.rnmca_home_early_warning
log_entity: sensor.rnmca_home_warning_log
stations_entity: sensor.rnmca_national_stations
radius_km: 60
layers: [wind, rain, pollution, hazards]
pollutant: pm10
```

| Layer | Shows |
|---|---|
| Wind | An arrow per station pointing downwind, longer and warmer in colour as the wind gets stronger |
| Rain | Circles sized by the rain of the last hour; small grey rings mark stations that measure rain and report none |
| Pollution | The selected pollutant per station, coloured against its watch and warning limits |
| Hazards | Each active hazard where it is now, with an arrow and ETA when it is heading your way |

The card needs national map mode (on by default) for station data. The background uses OpenStreetMap tiles; set `tiles: false` to turn them off.

---

## Automation Examples

The examples use `sensor.rnmca_home_early_warning` and `sensor.rnmca_home_area_weather`. Replace them with your own entity IDs.

### Early-warning notification

```yaml
alias: Air Quality Early Warning
mode: queued
trigger:
  - platform: state
    entity_id: sensor.rnmca_home_early_warning
    to:
      - "watch"
      - "warning"
action:
  - service: notify.mobile_app_your_phone
    data:
      title: "⚠️ Air Quality {{ trigger.to_state.state | title }}"
      message: >-
        {{ trigger.to_state.attributes.top_event_summary }}
        Direction: {{ trigger.to_state.attributes.primary_direction_from_poi }}.
        {% if trigger.to_state.attributes.primary_eta_minutes %}
        ETA: ~{{ trigger.to_state.attributes.primary_eta_minutes }} min.
        {% endif %}
```

### Close windows on warning

```yaml
alias: Close Windows on Pollution Warning
mode: single
trigger:
  - platform: state
    entity_id: sensor.rnmca_home_early_warning
    to: "warning"
condition:
  - condition: state
    entity_id: binary_sensor.windows_open
    state: "on"
action:
  - service: cover.close_cover
    target:
      area_id: living_room
  - service: notify.mobile_app_your_phone
    data:
      title: "Windows closed automatically"
      message: >-
        Pollution warning detected.
        {{ trigger.to_state.attributes.top_event_summary }}
```

### Repeat the alert while a warning is active

```yaml
alias: Repeat Air Quality Warning
mode: single
trigger:
  - platform: state
    entity_id: sensor.rnmca_home_early_warning
    to: "warning"
action:
  - repeat:
      while:
        - condition: state
          entity_id: sensor.rnmca_home_early_warning
          state: "warning"
      sequence:
        - service: notify.mobile_app_your_phone
          data:
            title: "⛔ Air Quality Warning Still Active"
            message: >-
              Events: {{ state_attr('sensor.rnmca_home_early_warning', 'warning_count') }} warning,
              {{ state_attr('sensor.rnmca_home_early_warning', 'watch_count') }} watch.
              {{ state_attr('sensor.rnmca_home_early_warning', 'top_event_summary') }}
        - delay:
            minutes: 45
```

### Strong wind from an unfavourable direction

Useful when pollution from an industrial area upwind may be carried toward you.

```yaml
alias: Strong SW Wind Alert
mode: single
trigger:
  - platform: numeric_state
    entity_id: sensor.rnmca_home_area_weather
    attribute: estimated_wind_speed_mps
    above: 8
condition:
  - condition: template
    value_template: >-
      {{ state_attr('sensor.rnmca_home_area_weather', 'estimated_wind_direction_cardinal')
         in ['SW', 'WSW', 'SSW', 'S'] }}
action:
  - service: notify.mobile_app_your_phone
    data:
      title: "💨 Strong SW Wind"
      message: >-
        Wind: {{ state_attr('sensor.rnmca_home_area_weather', 'estimated_wind_speed_kmh') | round(1) }} km/h
        from {{ state_attr('sensor.rnmca_home_area_weather', 'estimated_wind_direction_name') }}.
        Pressure: {{ state_attr('sensor.rnmca_home_area_weather', 'estimated_air_pressure_hpa') }} hPa.
```

### Urgent alert when an event is close

```yaml
alias: Imminent Air Quality Event
mode: single
trigger:
  - platform: template
    value_template: >-
      {{ states('sensor.rnmca_home_early_warning') in ['watch', 'warning']
         and state_attr('sensor.rnmca_home_early_warning', 'primary_eta_minutes') | int(999) < 30 }}
action:
  - service: notify.mobile_app_your_phone
    data:
      title: "🚨 Imminent Air Quality Event"
      message: >-
        ETA: {{ state_attr('sensor.rnmca_home_early_warning', 'primary_eta_minutes') }} minutes.
        {{ state_attr('sensor.rnmca_home_early_warning', 'top_event_summary') }}
        Direction: {{ state_attr('sensor.rnmca_home_early_warning', 'primary_direction_from_poi') }}.
      data:
        push:
          interruption-level: critical
```

---

## Blueprint

A blueprint sets up early-warning notifications without writing YAML. Pick a notify service, the minimum importance (major only by default), the categories you care about and quiet hours. Warnings can still break through quiet hours. Each category replaces its previous phone notification instead of stacking, and messages include what to do.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2FHomeRiz%2FCalitateAer%2Frefs%2Fheads%2Fmain%2Fblueprints%2Fautomation%2Fcalitateaer%2Fearly_warning_notification.yaml)

Or import it manually from:

```
https://raw.githubusercontent.com/HomeRiz/CalitateAer/refs/heads/main/blueprints/automation/calitateaer/early_warning_notification.yaml
```

A second blueprint, **RNMCA Morning Briefing**, sends one short message at a time you choose with the active warnings and what to do about them, and stays silent on calm days unless you ask otherwise:

```
https://raw.githubusercontent.com/HomeRiz/CalitateAer/refs/heads/main/blueprints/automation/calitateaer/morning_briefing.yaml
```

The blueprints may change as the integration evolves.

---

## Documentation

| Document | Description |
|---|---|
| [API.md](API.md) | How the integration talks to the RNMCA API: endpoints, data models, rate limits and area estimate calculation |
| [TERMS_AND_CONDITIONS.md](TERMS_AND_CONDITIONS.md) | English summary of the RNMCA API Terms and Conditions issued by MMAP |
| [PRIVACY_POLICY.md](PRIVACY_POLICY.md) | English summary of the calitateaer.ro Privacy Policy issued by MMAP |

---

## Legal and Data Notes

The integration follows the [RNMCA API terms](TERMS_AND_CONDITIONS.md) (original in Romanian: [Termeni și condiții de utilizare RNMCA API](https://www.calitateaer.ro/export/sites/default/.galleries/Legislation/Termeni-si-conditii.pdf_2063068895.pdf)):

- **Source:** the data comes from RNMCA (calitateaer.ro). It is obtained free of charge through the RNMCA API and is **informative and unofficial**. The official version of any data is available only from the provider, the Ministry of Environment, Waters and Forests (MMAP). Every sensor states this in its `attribution` attribute, and the warning map card shows it under the map.
- **Measurement time:** every station sensor has a `measurement_time` attribute with the exact time of the reading; the map card shows the time of the newest data.
- **Values as published:** station sensors show the value RNMCA publishes, rounded only for display.
- **Processing done by this integration**, not by RNMCA:
  - *Area estimates* combine nearby stations, weighting each by the inverse of its distance.
  - *Warnings, direction and arrival times* come from this integration's own checks of the readings against the limits listed under *Early-warning system*, from detection times across stations, and from wind. They are estimates, not RNMCA warnings and not official alerts.
  - CO is compared in mg/m³ and other gases in µg/m³; readings in other units are converted for these checks only.
- **Scale:** the RNMCA 1 to 6 air quality index is explained under *Air Quality Index*; warning limits are listed under *What it watches*, with each source in `engine/thresholds.py`.
- **Official warnings:** for weather and floods follow ANM (meteoromania.ro) and RO-ALERT; for radiation, CNCAN.
- **Your account:** the API terms do not allow sharing credentials. Every user requests their own account and enters it in the integration; keep it private.
- **Rate limits:** the integration polls once an hour, matching how often RNMCA publishes data. Exceeding the limits of your account can lead to temporary or permanent suspension.
- **Name and icon:** this project is not affiliated with, endorsed by or connected to MMAP, ANPM or RNMCA. The terms license the data only, not the RNMCA name or emblem, so the project uses its own icon and names RNMCA only as the data source.

---

## Contributing

Bug reports, feature ideas and pull requests are welcome on the [issue tracker](https://github.com/HomeRiz/CalitateAer/issues).

Released under the [MIT License](LICENSE). Maintained by [HomeRiz](https://github.com/HomeRiz).
