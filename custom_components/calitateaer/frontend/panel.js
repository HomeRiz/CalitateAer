import { HaMapView, MAP_VIEW_CSS } from "./ha-map-view.js";
import {
  t,
  attributionText,
  lang,
  gradeColor,
  markerLabel,
  markerWidth,
  textColor,
  badge,
  legendHtml,
  formatTime,
  POPUP_CSS,
  loadMap,
  loadStation,
  renderStation,
} from "./station-popup.js";

const ROMANIA = [[43.6, 20.2], [48.3, 29.8]];
const REFRESH_MS = 10 * 60 * 1000;
const PLACE_ZOOM = 11;

const CSS = `
:host {
  display: block;
  height: 100vh;
}

:host([embedded]) {
  height: 100%;
}
:host([embedded]) .top {
  background: none;
  color: var(--primary-text-color, #212121);
}
:host([embedded]) .menu {
  display: none !important;
}
* {
  box-sizing: border-box;
}
.app {
  height: 100%;
  display: flex;
  flex-direction: column;
  font-size: 14px;
  color: var(--primary-text-color, #212121);
  background: var(--primary-background-color, #fafafa);
}
.top {
  flex: 0 0 56px;
  height: 56px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
  background: var(--app-header-background-color, var(--primary-color, #03a9f4));
  color: var(--app-header-text-color, #fff);
}
.menu {
  display: none;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: none;
  color: inherit;
  cursor: pointer;
}
.app.narrow .menu {
  display: inline-flex;
}
.title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 20px;
  font-weight: 400;
}
.updated {
  font-size: 13px;
  opacity: 0.9;
  white-space: nowrap;
}
.places {
  flex: 0 0 auto;
  display: flex;
  gap: 8px;
  padding: 8px 12px;
  overflow-x: auto;
  background: var(--card-background-color, #fff);
  border-bottom: 1px solid var(--divider-color, #e0e0e0);
}
.places:empty {
  display: none;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px 4px 4px;
  border: 1px solid var(--divider-color, #e0e0e0);
  border-radius: 16px;
  background: var(--card-background-color, #fff);
  color: inherit;
  font: inherit;
  font-size: 13px;
  white-space: nowrap;
  cursor: pointer;
}
.chip:hover,
.chip:focus-visible {
  background: var(--primary-background-color, #fafafa);
}
.main {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
}
.map-area {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
#map {
  flex: 1;
  min-height: 0;
  width: 100%;
}
.footer {
  flex: 0 0 auto;
  padding: 6px 10px;
  background: var(--card-background-color, #fff);
  border-top: 1px solid var(--divider-color, #e0e0e0);
}
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  font-size: 12px;
}
.attr {
  margin-top: 4px;
  font-size: 11px;
  color: #757575;
}
.details {
  width: 460px;
  flex: 0 0 460px;
  height: 100%;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--divider-color, #e0e0e0);
  background: linear-gradient(var(--card-background-color, #fff), var(--card-background-color, #fff)), var(--primary-background-color, #fff);
}
.dhead {
  position: sticky;
  top: 0;
  z-index: 1;
  display: flex;
  justify-content: flex-end;
  background: linear-gradient(var(--card-background-color, #fff), var(--card-background-color, #fff)), var(--primary-background-color, #fff);
}
.close {
  display: none;
  width: 36px;
  height: 36px;
  margin: 4px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: none;
  color: inherit;
  font-size: 18px;
  cursor: pointer;
}
.details-body {
  flex: 1;
  padding: 0 16px 16px;
}
.pn-msg {
  padding: 16px 0;
  color: #757575;
}
.pn-empty {
  padding: 16px 0;
}
.pn-empty p {
  margin: 0 0 12px;
  color: #757575;
}
.pn-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 12px;
}
.pn-mk {
  box-sizing: border-box;
  padding: 0 4px;
  white-space: nowrap;
  height: 20px;
  border: 1px solid #333;
  border-radius: 3px;
  font-size: 11px;
  font-weight: 700;
  line-height: 18px;
  text-align: center;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.3);
}
.pn-mk.sel {
  border: 3px solid #000;
  line-height: 14px;
}
.pn-place {
  width: 24px;
  height: 24px;
  border: 1px solid #333;
  border-radius: 50%;
  background: #fff;
  color: #212121;
  font-size: 14px;
  line-height: 22px;
  text-align: center;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.3);
}

.app.narrow .details {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  width: auto;
  flex: none;
  max-height: calc(100% - 12px);
  max-width: 860px;
  height: auto;
  top: auto;
  margin: 0 auto;
  z-index: 2000;
  border-left: 0;
  border-top: 1px solid var(--divider-color, #e0e0e0);
  border-radius: 12px 12px 0 0;
  box-shadow: 0 -4px 16px rgba(0, 0, 0, 0.25);
}
.app.narrow .details.hidden {
  display: none;
}
.app.narrow .close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
`;

const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[c]);

const rank = (grade) => (grade === null || grade === undefined ? -1 : grade);
const stationGrade = (station) => station?.grade ?? null;

const HAMBURGER = `<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path fill="currentColor" d="M3 6h18v2H3zM3 11h18v2H3zM3 16h18v2H3z"/></svg>`;

class CalitateAerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._built = false;
    this._narrow = false;
    this._panel = null;
    this._route = null;
    this._lang = null;
    this._payload = null;
    this._status = null;
    this._stations = new Map();
    this._markers = new Map();
    this._stationLayer = null;
    this._placeLayer = null;
    this._selected = null;
    this._token = 0;
    this._busy = false;
    this._timer = null;
    this._map = null;
    this._ro = null;
    this._el = null;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._built) {
      this._build();
      this._refresh();
      this._startTimer();
      return;
    }
    if (lang(hass) !== this._lang) {
      this._lang = lang(hass);
      this._paintText();
    }

    this._map?.setHass(hass);
  }

  get hass() {
    return this._hass;
  }

  set narrow(value) {
    this._narrow = Boolean(value);
    if (!this._built) return;
    this._applyLayout();
    this._map?.invalidateSize();
  }

  get narrow() {
    return this._narrow;
  }

  set panel(value) {
    this._panel = value;
  }

  get panel() {
    return this._panel;
  }

  set route(value) {
    this._route = value;
  }

  get route() {
    return this._route;
  }

  connectedCallback() {
    if (!this._built) return;
    this._observe();
    this._map?.start();
    this._startTimer();
    this._refresh();
  }

  disconnectedCallback() {
    this._stopTimer();
    this._map?.stop();
    this._ro?.disconnect();
  }

  _build() {
    const root = this.shadowRoot;
    this._lang = lang(this._hass);
    root.innerHTML = `
      <style>${POPUP_CSS}</style>
      <style>${CSS}${MAP_VIEW_CSS}</style>
      <div class="app">
        <header class="top">
          <button class="menu" type="button">${HAMBURGER}</button>
          <div class="title"></div>
          <div class="updated"></div>
        </header>
        <div class="places"></div>
        <div class="main">
          <div class="map-area">
            <div id="map"></div>
            <div class="footer">
              <div class="legend"></div>
              <div class="attr"></div>
            </div>
          </div>
          <aside class="details hidden">
            <div class="dhead"><button class="close" type="button">&#10005;</button></div>
            <div class="details-body"></div>
          </aside>
        </div>
      </div>`;

    this._app = root.querySelector(".app");
    this._el = {
      menu: root.querySelector(".menu"),
      title: root.querySelector(".title"),
      updated: root.querySelector(".updated"),
      places: root.querySelector(".places"),
      mapArea: root.querySelector(".map-area"),
      map: root.querySelector("#map"),
      legend: root.querySelector(".legend"),
      attr: root.querySelector(".attr"),
      details: root.querySelector(".details"),
      close: root.querySelector(".close"),
      body: root.querySelector(".details-body"),
    };

    const map = new HaMapView(this._el.map, { unavailableText: t(this._hass ?? {}, "error") });
    map.setHass(this._hass);
    this._placeLayer = map.group();
    this._stationLayer = map.group();
    this._map = map;

    this._el.menu.addEventListener("click", () => {
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    });
    this._el.close.addEventListener("click", () => this._clearSelection());
    this._el.places.addEventListener("click", (event) => {
      const chip = event.target.closest("button[data-i]");
      if (chip) this._focusPlace(Number(chip.dataset.i));
    });

    this._ro = new ResizeObserver(() => {
      this._applyLayout();
      this._map?.invalidateSize();
    });
    this._observe();

    this._built = true;
    this._paintText();
    this._renderEmpty();
    this._applyLayout();

    requestAnimationFrame(() => {
      map.fitBounds(ROMANIA);
    });
  }

  _observe() {
    if (this._ro && this._el) this._ro.observe(this._el.mapArea);
  }

  _startTimer() {
    if (!this._timer) {
      this._timer = setInterval(() => this._refresh(), REFRESH_MS);
    }
  }

  _stopTimer() {
    if (this._timer) {
      clearInterval(this._timer);
      this._timer = null;
    }
  }

  _paintText() {
    const hass = this._hass;
    const el = this._el;
    el.menu.setAttribute("aria-label", t(hass, "menu"));
    el.close.setAttribute("aria-label", t(hass, "close"));
    el.title.textContent = t(hass, "title");
    el.legend.innerHTML = legendHtml(hass);
    el.attr.textContent = attributionText(hass, this._payload?.attribution);
    this._renderHeader();
    this._renderPlaces();
    if (!this._selected) this._renderEmpty();
  }

  _renderHeader() {
    const hass = this._hass;
    if (this._status) {
      this._el.updated.textContent = this._status;
    } else if (this._payload) {
      this._el.updated.textContent = `${t(hass, "updated")}: ${formatTime(hass, this._payload.updated)}`;
    } else {
      this._el.updated.textContent = "";
    }
  }

  _renderPlaces() {
    const hass = this._hass;
    const places = this._payload?.places ?? [];
    this._el.places.innerHTML = places
      .map((place, i) => {
        const station = this._stations.get(String(place.station));
        return `<button class="chip" type="button" data-i="${i}">${badge(
          hass,
          stationGrade(station),
        )}<span>${esc(place.name)}</span></button>`;
      })
      .join("");
  }

  _renderEmpty() {
    const hass = this._hass;
    this._el.body.innerHTML = `
      <div class="pn-empty">
        <p>${esc(t(hass, "select_station"))}</p>
        <div class="pn-legend">${legendHtml(hass)}</div>
      </div>`;
  }

  _applyLayout() {
    if (!this._app) return;
    const width = this.clientWidth;
    this._compact = this._narrow || (width > 0 && width < 760);
    this._app.classList.toggle("narrow", this._compact);
    this._syncSheet();
  }

  _syncSheet() {
    if (!this._el) return;
    this._el.details.classList.toggle("hidden", Boolean(this._compact) && !this._selected);
  }

  _stationHtml(station, selected) {
    const code = stationGrade(station);
    const label = markerLabel(station);
    return `<div class="pn-mk${selected ? " sel" : ""}" style="width:${markerWidth(label)}px;background:${gradeColor(
      code,
    )};color:${textColor(code)}">${esc(label)}</div>`;
  }

  _zIndexFor(station, selected) {
    return (rank(stationGrade(station)) + 2) * 1000 + (selected ? 10000 : 0);
  }

  _drawStations() {
    const stations = this._payload?.stations ?? [];
    this._stationLayer.clear();
    this._markers.clear();
    this._stations = new Map(stations.map((s) => [String(s.id), s]));

    for (const station of stations) {
      const id = String(station.id);
      const selected = id === this._selected;
      const marker = this._stationLayer.add({
        lat: station.lat,
        lon: station.lon,
        z: this._zIndexFor(station, selected),
        title: station.name ?? "",
        html: this._stationHtml(station, selected),
        onClick: () => this._select(id),
      });
      this._markers.set(id, marker);
    }
  }

  _syncSelection() {
    for (const [id, marker] of this._markers) {
      const station = this._stations.get(id);
      if (!station) continue;
      const selected = id === this._selected;
      marker.update({ html: this._stationHtml(station, selected), z: this._zIndexFor(station, selected) });
    }
  }

  _drawPlaces() {
    const places = this._payload?.places ?? [];
    this._placeLayer.clear();
    places.forEach((place) => {
      this._placeLayer.add({
        lat: place.lat,
        lon: place.lon,
        z: 0,
        title: place.name ?? "",
        html: `<div class="pn-place">&#8962;</div>`,
        onClick: place.station != null ? () => this._select(String(place.station)) : null,
      });
    });
  }

  _focusPlace(index) {
    const place = this._payload?.places?.[index];
    if (!place || !this._map) return;
    this._map.setView([place.lat, place.lon], PLACE_ZOOM);
    if (place.station != null) this._select(String(place.station));
  }

  async _refresh() {
    if (this._busy || !this._built || !this._hass) return;
    this._busy = true;
    try {
      const payload = await loadMap(this._hass);
      this._payload = payload;
      this._status = null;
      this._drawStations();
      this._drawPlaces();
      this._el.attr.textContent = attributionText(this._hass, payload.attribution);
      this._el.legend.innerHTML = legendHtml(this._hass);
      this._renderPlaces();
    } catch (err) {
      console.error("CalitateAer panel: map load failed", err);
      this._status = t(this._hass, "error");
    } finally {
      this._busy = false;
      this._renderHeader();
    }
  }

  async _select(id) {
    const hass = this._hass;
    const token = ++this._token;
    this._selected = id;
    this._syncSelection();
    this._syncSheet();
    this._el.body.innerHTML = `<div class="pn-msg">${esc(t(hass, "loading"))}</div>`;
    try {
      const details = await loadStation(hass, id);
      if (token !== this._token) return;
      this._el.body.innerHTML = "";
      renderStation(this._el.body, hass, details);
    } catch (err) {
      if (token !== this._token) return;
      console.error("CalitateAer panel: station load failed", err);
      this._el.body.innerHTML = `<div class="pn-msg">${esc(t(hass, "error"))}</div>`;
    }
  }

  _clearSelection() {
    this._token++;
    this._selected = null;
    this._syncSelection();
    this._syncSheet();
    this._renderEmpty();
  }
}

if (!customElements.get("calitateaer-panel")) customElements.define("calitateaer-panel", CalitateAerPanel);

export { CalitateAerPanel };
