import { HaMapView, MAP_VIEW_CSS } from "./ha-map-view.js";
import {
  POPUP_CSS,
  formatTime,
  gradeColor,
  gradeLabel,
  markerLabel,
  markerWidth,
  lang,
  pageLang,
  attributionText,
  legendHtml,
  loadMap,
  loadStation,
  renderStation,
  t,
  textColor,
} from "./station-popup.js";

const TAG = "calitateaer-map-card";
const NAME = "Calitate Aer map";

const REFRESH_MS = 10 * 60 * 1000;
const DEFAULT_HEIGHT = 520;
const ROMANIA = [
  [43.6, 20.2],
  [48.3, 29.8],
];
const HOUSE = "\u{1F3E0}";

const CARD_CSS = `
  :host { display: block; }
  ha-card {
    position: relative;
    display: block;
    color: var(--primary-text-color, #212121);
    background: var(--ha-card-background, var(--card-background-color, #fff));
  }
  .cm-header {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 4px 12px;
    padding: 16px 16px 8px;
  }
  .cm-title {
    font-size: 1.1em;
    font-weight: 500;
    color: var(--primary-text-color, #212121);
  }
  .cm-updated {
    font-size: 0.85em;
    color: var(--secondary-text-color, #727272);
    white-space: nowrap;
  }
  .cm-map {
    position: relative;
    width: 100%;
    height: ${DEFAULT_HEIGHT}px;
    z-index: 0;
    background: #ddd;
  }
  .cm-legend {
    padding: 8px 16px;
    color: var(--primary-text-color, #212121);
  }
  .cm-attrib {
    padding: 0 16px 10px;
    font-size: 11px;
    color: var(--secondary-text-color, #727272);
    overflow-wrap: anywhere;
  }
  .cm-mk {
    box-sizing: border-box;
    height: 20px;
    line-height: 18px;
    padding: 0 4px;
    white-space: nowrap;
    text-align: center;
    font-size: 11px;
    font-weight: 700;
    font-family: inherit;
    border: 1px solid #222;
    border-radius: 2px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
  }
  .cm-place {
    box-sizing: border-box;
    width: 26px;
    height: 26px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    line-height: 1;
    background: #fff;
    border: 2px solid #222;
    border-radius: 50%;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
  }
  .cm-overlay {
    position: absolute;
    inset: 0;
    z-index: 2000;
    display: flex;
    justify-content: center;
    align-items: flex-start;
    box-sizing: border-box;
    padding: 16px;
    background: rgba(0, 0, 0, 0.5);
  }
  .cm-overlay[hidden] {
    display: none;
  }
  .cm-panel {
    position: relative;
    box-sizing: border-box;
    width: min(860px, 96%);
    max-height: 96%;
    overflow: auto;
    padding: 12px 16px 16px;
    border-radius: 12px;
    background: linear-gradient(var(--card-background-color, #fff), var(--card-background-color, #fff)), var(--primary-background-color, #fff);
    color: var(--primary-text-color, #212121);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
  }
  .cm-close {
    position: absolute;
    top: 6px;
    right: 8px;
    z-index: 1;
    width: 32px;
    height: 32px;
    padding: 0;
    border: none;
    border-radius: 50%;
    background: transparent;
    color: var(--primary-text-color, #212121);
    font-size: 22px;
    line-height: 32px;
    cursor: pointer;
  }
  .cm-close:hover,
  .cm-close:focus-visible {
    background: rgba(127, 127, 127, 0.2);
  }
  .cm-content {
    padding-right: 32px;
  }
  .cm-status {
    padding: 16px 0;
    color: var(--secondary-text-color, #727272);
  }
`;

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );

const rank = (code) => (code === null || code === undefined ? -1 : Number(code));

class CalitateAerMapCard extends HTMLElement {
  #hass = null;
  #config = { title: "", height: DEFAULT_HEIGHT };
  #payload = null;
  #map = null;
  #layer = null;
  #timer = null;
  #lastRefresh = 0;
  #busy = false;
  #req = 0;
  #ro;
  #els;

  #onKey = (event) => {
    if (event.key === "Escape") this.#closeOverlay();
  };

  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });

    const style = document.createElement("style");
    style.textContent = POPUP_CSS + CARD_CSS + MAP_VIEW_CSS;

    const shell = document.createElement("template");
    shell.innerHTML = `<ha-card>
        <div class="cm-header">
          <span class="cm-title"></span>
          <span class="cm-updated"></span>
        </div>
        <div class="cm-map"></div>
        <div class="cm-legend"></div>
        <div class="cm-attrib"></div>
        <div class="cm-overlay" hidden>
          <div class="cm-panel" role="dialog" aria-modal="true">
            <button type="button" class="cm-close" aria-label="×">×</button>
            <div class="cm-content"></div>
          </div>
        </div>
      </ha-card>`;
    root.append(style, shell.content);

    this.#els = {
      title: root.querySelector(".cm-title"),
      updated: root.querySelector(".cm-updated"),
      map: root.querySelector(".cm-map"),
      legend: root.querySelector(".cm-legend"),
      attrib: root.querySelector(".cm-attrib"),
      overlay: root.querySelector(".cm-overlay"),
      panel: root.querySelector(".cm-panel"),
      close: root.querySelector(".cm-close"),
      content: root.querySelector(".cm-content"),
    };

    this.#els.close.addEventListener("click", () => this.#closeOverlay());
    this.#els.overlay.addEventListener("click", (event) => {
      if (event.target === this.#els.overlay) this.#closeOverlay();
    });

    this.#ro = new ResizeObserver(() => {
      if (!this.#map) {
        if (this.#els.map.clientWidth > 0 && this.#els.map.clientHeight > 0) {
          this.#createMap();
          this.#render();
        }
      } else {
        this.#map.invalidateSize();
      }
    });
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 8;
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Invalid configuration for " + TAG);
    }
    const height = Number(config.height);
    this.#config = {
      title: typeof config.title === "string" ? config.title : "",
      height: Number.isFinite(height) && height > 0 ? height : DEFAULT_HEIGHT,
    };
    this.#els.map.style.height = `${this.#config.height}px`;
    this.#map?.invalidateSize();
    this.#renderChrome();
  }

  set hass(hass) {
    const first = !this.#hass;
    const langChanged = !first && lang(this.#hass) !== lang(hass);
    this.#hass = hass;

    this.#map?.setHass(hass);
    if (first || langChanged) {
      this.#renderChrome();
      this.#render();
    }
    if (first) this.#refresh();
  }

  get hass() {
    return this.#hass;
  }

  connectedCallback() {
    this.#ro.observe(this.#els.map);
    this.#map?.start();
    if (!this.#timer) {
      this.#timer = setInterval(() => this.#refresh(), REFRESH_MS);
    }
    if (this.#hass && Date.now() - this.#lastRefresh > REFRESH_MS) {
      this.#refresh();
    }
  }

  disconnectedCallback() {
    clearInterval(this.#timer);
    this.#timer = null;
    this.#ro.disconnect();
    this.#map?.stop();
    this.#closeOverlay();
  }

  #renderChrome() {
    const h = this.#hass ?? {};
    const els = this.#els;
    els.title.textContent = this.#config.title || t(h, "title");
    els.legend.innerHTML = legendHtml(h);
    els.close.setAttribute("aria-label", t(h, "close"));
    els.updated.textContent = this.#payload?.updated
      ? this.#updatedText(h, this.#payload.updated)
      : "";
    els.attrib.textContent = attributionText(h, this.#payload?.attribution);
  }

  #updatedText(h, iso) {
    let label = t(h, "updated");
    if (label === "updated") label = "Updated";
    return `${label}: ${formatTime(h, iso)}`;
  }

  #createMap() {

    this.#map = new HaMapView(this.#els.map, { unavailableText: t(this.#hass ?? {}, "error") });
    this.#map.setHass(this.#hass);
    this.#map.fitBounds(ROMANIA);
    this.#layer = this.#map.group();
  }

  async #refresh() {
    const h = this.#hass;
    if (!h || this.#busy) return;
    this.#busy = true;
    try {
      this.#payload = await loadMap(h);
      this.#lastRefresh = Date.now();
      this.#renderChrome();
      this.#render();
    } catch (err) {
      console.error(TAG, err);
      this.#els.updated.textContent = t(h, "error");
    } finally {
      this.#busy = false;
    }
  }

  #render() {
    if (!this.#map || !this.#layer || !this.#payload) return;
    const h = this.#hass ?? {};
    const layer = this.#layer;
    layer.clear();

    const stations = [...(this.#payload.stations ?? [])]
      .filter((s) => Number.isFinite(s.lat) && Number.isFinite(s.lon))
      .sort((a, b) => rank(a.grade ?? null) - rank(b.grade ?? null));

    stations.forEach((s, index) => {
      const code = s.grade ?? null;
      const label = markerLabel(s);
      layer.add({
        lat: s.lat,
        lon: s.lon,
        z: 10 + index,
        title: `${s.name ?? s.code ?? ""} - ${gradeLabel(h, code)}`,
        html:
          `<div class="cm-mk" style="width:${markerWidth(label)}px;background:${esc(gradeColor(code))};` +
          `color:${esc(textColor(code))}">${esc(label)}</div>`,
        onClick: () => this.#openStation(String(s.id)),
      });
    });

    for (const p of this.#payload.places ?? []) {
      if (!Number.isFinite(p.lat) || !Number.isFinite(p.lon)) continue;
      layer.add({
        lat: p.lat,
        lon: p.lon,
        z: 0,
        title: p.name ?? "",
        html: `<div class="cm-place" aria-hidden="true">${HOUSE}</div>`,
        onClick: p.station ? () => this.#openStation(String(p.station)) : null,
      });
    }
  }

  async #openStation(stationId) {
    const h = this.#hass;
    if (!h) return;
    const token = ++this.#req;
    const { overlay, content } = this.#els;

    overlay.hidden = false;
    document.addEventListener("keydown", this.#onKey);
    content.textContent = t(h, "loading");

    try {
      const details = await loadStation(h, stationId);
      if (token !== this.#req) return;
      content.replaceChildren();
      renderStation(content, h, details);
    } catch (err) {
      if (token !== this.#req) return;
      console.error(TAG, err);
      content.textContent = t(h, "error");
    }
  }

  #closeOverlay() {
    const { overlay, content } = this.#els;
    this.#req++;
    overlay.hidden = true;
    content.replaceChildren();
    document.removeEventListener("keydown", this.#onKey);
  }
}

if (!customElements.get(TAG)) {
  customElements.define(TAG, CalitateAerMapCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === TAG)) {
  window.customCards.push({
    type: TAG,
    ...(pageLang() === "ro"
      ? { name: "Calitate Aer hartă", description: "Harta calității aerului RNMCA, cu stații pe care se poate da clic" }
      : { name: NAME, description: "RNMCA air quality map with clickable stations" }),
    preview: false,
  });
}
