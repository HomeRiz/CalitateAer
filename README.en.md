# Calitate Aer - RNMCA air quality for Home Assistant

<img width="100" alt="Calitate Aer integration icon" src="https://raw.githubusercontent.com/HomeRiz/CalitateAer/main/custom_components/calitateaer/brand/icon.png" />

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**[Versiunea în română](README.md)**

A Home Assistant integration that shows the air quality for your places, based on data from the Romanian National Air Quality Monitoring Network (RNMCA), through the public [calitateaer.ro](https://www.calitateaer.ro) API.

> **Not affiliated with RNMCA:** this is an independent community project. It is not made, endorsed or supported by RNMCA, the Ministry of Environment, Waters and Forests or ANPM.
>
> **Note:** the data is informative and unofficial. Do not use this integration as an alert system. For decisions that affect health or safety, follow official sources.

---

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Getting API credentials](#getting-api-credentials)
- [Installation](#installation)
- [Setup](#setup)
- [Locations](#locations)
- [Cards](#cards)
- [Sensors](#sensors)
- [Automations](#automations)
- [How the score is calculated](#how-the-score-is-calculated)
- [Data updates](#data-updates)
- [Legal and data notes](#legal-and-data-notes)
- [Contributing](#contributing)

---

## What it does

- Official RNMCA grade from 1 to 6 for every location: 1 Good, 2 Acceptable, 3 Moderate, 4 Bad, 5 Very bad, 6 Extremely bad, plus `~` insufficient data and `-` no data.
- A decimal score (for example 3.2) estimated from the nearest stations, with the pollutant that matters most.
- The last 7 days and the trend (improved, unchanged, worse).
- A map of every station in Romania; click a station to see its indexes, details and charts.
- A chart of the score over 24 hours or 7 days when you click the score.
- Interface in Romanian and English.

Screenshots are taken with the Home Assistant interface in Romanian.

<p>
  <img src="images/summary-card.png" width="300" alt="Summary card for one location" />
  <img src="images/summary-card-locations.png" width="300" alt="Summary card for several locations" />
</p>
<img src="images/chart.png" width="620" alt="Score chart over 7 days" />

## Requirements

- Home Assistant **2026.12** or newer (the maps use Home Assistant's own map).
- An RNMCA API account (free, see below).

## Getting API credentials

The RNMCA API requires a username and password issued by the Ministry of Environment, Waters and Forests (MMAP).

1. Open the official page: [calitateaer.ro/public/webservice-page](https://www.calitateaer.ro/public/webservice-page/)
2. Submit the request form. You need your name (or company name), personal or company ID, email address, the reason for the request, the API modules you want, the data language (Romanian or English) and acceptance of the Terms and Conditions.
3. Wait for approval. Requests are reviewed manually and can take up to **10 business days**. Credentials arrive by email.

Credentials are personal and non-transferable. See [TERMS_AND_CONDITIONS.md](TERMS_AND_CONDITIONS.md).

## Installation

### From the Marketplace (Home Assistant 2026.11 and newer)

1. **Settings → Marketplace → Add from link**, enter `HomeRiz/CalitateAer` and choose the type **Integration**.
2. Install **Calitate Aer** and restart Home Assistant.

### Manual

1. Copy the `custom_components/calitateaer` folder into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.

## Setup

**Settings → Devices & services → Add integration → Calitate Aer**

1. **RNMCA account:** username and password.
2. **Locations:**
   - **Location:** pick locations that already exist in Home Assistant (zones, people, phones). Home is already selected. Use the add button under the list to pick as many as you want.
   - **Add a new location:** tick it and press Submit to add a place that does not exist in Home Assistant, by **GPS coordinates** or by a **pin on the map**. After saving you return to the same page, with your choices kept and the new location ticked.
3. Press **Submit** to finish.

**Options** (the integration's cog): search radius (no limit by default), showing the full map in the sidebar, the clean air limit (Good, Acceptable or Moderate), an outdoor temperature sensor or weather entity (optional) and the temperatures below and above which the advice becomes a short airing (10 °C and 28 °C by default).

## Locations

Every saved location gets its own sensors and appears on the map. On the integration page, **Add location** offers three choices: a location that exists in Home Assistant, GPS coordinates or a pin on the map. A person or phone follows its GPS position, and the score is recalculated when it moves, without new API calls.

<p>
  <img src="images/add-location.png" width="400" alt="Add location menu" />
  <img src="images/add-location-map.png" width="300" alt="Adding a location with a pin on the map" />
</p>

## Cards

All of them are listed under **Add card** on any dashboard:

| Card | What it shows |
|---|---|
| **Calitate Aer summary** | The score, what affects it and the last 3 days, for one or more locations. Click the score for a chart. In the card settings pick saved locations, save a new one, or enter coordinates that are calculated on the spot without being saved. |
| **Calitate Aer map** | The station map, colored by grade with the station code; click a station for details. |
| **Calitate Aer full map** | The full map with the station detail panel. Best on an empty **Panel** view. |

The full map is also available as a sidebar page (**Calitate Aer**) when the option is on.

<img src="images/card-picker.png" width="700" alt="The cards in the Add card list" />

**Summary card settings:**

<img src="images/card-editor.png" width="700" alt="Summary card settings" />

**Map:**

<img src="images/map-card.png" width="420" alt="Map card" />

**Full map, with a station's details:**

<img src="images/full-map.png" alt="Full map with the station panel" />

<p>
  <img src="images/station-details.png" width="420" alt="A station's indexes" />
  <img src="images/station-charts.png" width="420" alt="A station's charts" />
</p>

## Sensors

For every location:

| Sensor | What it is |
|---|---|
| **Air quality** | The overall grade. Attributes hold the score, the stations used, the pollutants and the last days. |
| **Air quality trend** | Improved, unchanged or worse: today compared with yesterday. |
| **PM2.5, PM10, NO2, O3, SO2** | The estimated pollutant value for the location. Attributes list the stations and the weight of each. |
| **Clean air** | On when the grade is at most the chosen limit (Moderate by default), off when the air is Bad or worse. Unavailable when there is no data. |
| **Airing advice** | Open the windows, Short airing (clean air, but cold or hot outside) or Keep the windows closed. |

Sensor names follow the Home Assistant server language (Settings → System → General).

<img src="images/sensors.png" width="600" alt="The sensors of a location" />

## Automations

The **Clean air** sensor can open or close a window, start or stop an air recovery unit, or send a notification. Example that closes the window and stops ventilation when the air is no longer clean:

```yaml
alias: Close the window when the air is not clean
triggers:
  - trigger: state
    entity_id: binary_sensor.home_clean_air
    to: "off"
actions:
  - action: cover.close_cover
    target:
      entity_id: cover.bedroom_window
  - action: fan.turn_off
    target:
      entity_id: fan.air_recovery
```

The summary card also shows the airing advice under the score, for example "Clean air, open the windows briefly, it is 3°C outside".

## How the score is calculated

1. **Data:** once an hour the integration downloads the latest hourly values of every RNMCA station.
2. **One value per pollutant:** for each pollutant it takes **the 3 nearest stations that measured it in the last 3 hours** and averages them weighted by 1 / distance². A station 3 km away counts 4 times more than one 6 km away; anything under 1 km counts as 1 km.
3. **Pollutant grade:** the value is placed in the official RNMCA bands (1 to 6).
4. **The worst pollutant decides:** the overall grade is the worst pollutant grade, the same rule RNMCA uses for a station.
5. **Decimal score:** the grade plus how far the value is inside that grade's band. Example: for PM2.5, grade 3 (Moderate) is 15 to 50 µg/m³, so 23.5 µg/m³ gives **3.24**.

If no station has a recent value, the official grade of the nearest station is shown. The last days are the daily grades of the nearest station used, calculated from hourly values.

## Data updates

- One call per hour for the whole network, matching how often RNMCA publishes data. Calls are never repeated within 55 minutes.
- The last 7 days are loaded once at the first start.
- Coordinates entered in cards, charts and moving locations use the data already downloaded and make no new calls.

## Legal and data notes

The integration follows the [RNMCA API terms](TERMS_AND_CONDITIONS.md) (original in Romanian: [Termeni și condiții de utilizare RNMCA API](https://www.calitateaer.ro/export/sites/default/.galleries/Legislation/Termeni-si-conditii.pdf_2063068895.pdf)). See also [PRIVACY_POLICY.md](PRIVACY_POLICY.md) and [API.md](API.md).

- **Source:** the data comes from RNMCA (calitateaer.ro), is obtained free of charge through the RNMCA API and is **informative and unofficial**. The official version of the data is available only from MMAP. Every sensor and every map shows this notice.
- **Processing done by this integration, not by RNMCA:** the estimated score for a location, the daily grades and the trend.
- **Your account:** the API terms do not allow sharing credentials. Every user requests their own account.
- **Name and icon:** this project is not affiliated with MMAP, ANPM or RNMCA. The terms license the data only, not the RNMCA name or emblem, so the project uses its own icon and names RNMCA only as the data source.

## Contributing

Bug reports, ideas and pull requests are welcome on the [issue tracker](https://github.com/HomeRiz/CalitateAer/issues).

Released under the [MIT License](LICENSE). Maintained by [HomeRiz](https://github.com/HomeRiz).
