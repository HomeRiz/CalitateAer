# CalitateAer - RNMCA Air Quality for Home Assistant

<img width="100" alt="CalitateAer Logo" src="https://raw.githubusercontent.com/HomeRiz/CalitateAer/refs/heads/main/custom_components/calitateaer/brand/icon.png" />

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Home Assistant custom integration for the Romanian National Air Quality Monitoring Network (RNMCA), built on the public [calitateaer.ro](https://www.calitateaer.ro) API.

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
- [Automation Examples](#automation-examples)
- [Blueprint](#blueprint)
- [Documentation](#documentation)
- [Legal and Data Notes](#legal-and-data-notes)
- [Contributing](#contributing)

---

## Features

- Discovers official RNMCA stations within a configurable radius (up to 250 km) of each location you define
- Creates sensors for pollutants (PM10, PM2.5, NO2, SO2, O3, CO, benzene, H2S, NH3 and more) and weather values (wind speed and direction, temperature, humidity, pressure, solar radiation, precipitation)
- **Early-warning sensor** per location, with the direction of the event and an estimated time of arrival when wind data is available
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
6. Add one or more **points of interest** and set the monitoring **radius** (default 100 km).

Radius, language and points of interest can be changed later from the integration **Configure** menu.

---

## Data Updates

The integration polls the Simplified Data API every **3 hours**, the shortest interval the API offers. Cached intervals available on the server side are `3h`, `12h`, `24h`, `3d` and `7d`.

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
| **Station sensors** | Individual measurements per station (diagnostic, disabled by default on new installs) |

A single **National stations** sensor also reports how many RNMCA stations currently have data.

Sensors are created only for parameters that a station actually reports. A parameter listed by a station but never measured (for example benzene at some stations) gets no entity. If a station stops reporting a parameter, its sensor shows **Unavailable** and comes back on its own when data returns. Area estimates follow the same rule.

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

A blueprint sets up early-warning notifications without writing YAML. Pick an early-warning sensor and a notify service; it sends a message when the sensor enters `watch` or `warning`, with the event summary, direction and ETA.

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2FHomeRiz%2FCalitateAer%2Frefs%2Fheads%2Fmain%2Fblueprints%2Fautomation%2Fcalitateaer%2Fearly_warning_notification.yaml)

Or import it manually from:

```
https://raw.githubusercontent.com/HomeRiz/CalitateAer/refs/heads/main/blueprints/automation/calitateaer/early_warning_notification.yaml
```

The blueprint may change as the integration evolves.

---

## Documentation

| Document | Description |
|---|---|
| [API.md](API.md) | How the integration talks to the RNMCA API: endpoints, data models, rate limits and area estimate calculation |
| [TERMS_AND_CONDITIONS.md](TERMS_AND_CONDITIONS.md) | English summary of the RNMCA API Terms and Conditions issued by MMAP |
| [PRIVACY_POLICY.md](PRIVACY_POLICY.md) | English summary of the calitateaer.ro Privacy Policy issued by MMAP |

---

## Legal and Data Notes

- Data comes from RNMCA through `calitateaer.ro` and is **informational and unofficial** in this integration.
- The official version of any data is available only from the provider (MMAP).
- Warnings and ETAs are **estimates**, not official emergency alerts.
- Keep your API credentials private.
- Respect the API rate limits. Exceeding them can lead to temporary or permanent suspension.
- This project is not affiliated with, endorsed by or connected to MMAP or RNMCA.

---

## Contributing

Bug reports, feature ideas and pull requests are welcome on the [issue tracker](https://github.com/HomeRiz/CalitateAer/issues).

Released under the [MIT License](LICENSE). Maintained by [HomeRiz](https://github.com/HomeRiz).
