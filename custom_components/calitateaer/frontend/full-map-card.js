
import "./panel.js";
import { pageLang } from "./station-popup.js";

const TAG = "calitateaer-full-map-card";
const DEFAULT_HEIGHT = 600;

class CalitateAerFullMapCard extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._isPanel = false;
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `
      <style>
        :host { display: block; }
        ha-card { overflow: hidden; height: var(--ca-height); }
      </style>
      <ha-card></ha-card>`;
    this._card = root.querySelector("ha-card");
    this._app = document.createElement("calitateaer-panel");
    this._app.setAttribute("embedded", "");
    this._card.append(this._app);
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    if (config && typeof config !== "object") throw new Error("Invalid configuration");
    this._config = { ...(config ?? {}) };
    this._applyHeight();
  }

  set isPanel(value) {
    this._isPanel = Boolean(value);
    this._applyHeight();
  }

  get isPanel() {
    return this._isPanel;
  }

  set hass(hass) {
    this._app.hass = hass;
  }

  getCardSize() {
    return 12;
  }

  getGridOptions() {
    return { columns: "full", rows: 12, min_rows: 8 };
  }

  _applyHeight() {
    const height = Number(this._config.height);
    const value = this._isPanel
      ? "calc(100vh - var(--header-height, 56px) - 8px)"
      : `${Number.isFinite(height) && height > 0 ? height : DEFAULT_HEIGHT}px`;
    this.style.setProperty("--ca-height", value);
  }
}

if (!customElements.get(TAG)) customElements.define(TAG, CalitateAerFullMapCard);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === TAG)) {
  window.customCards.push({
    type: TAG,
    ...(pageLang() === "ro"
      ? { name: "Calitate Aer hartă completă",
          description: "Harta completă a calității aerului cu detaliile stațiilor. Potrivită pentru o vizualizare goală de tip Panou." }
      : { name: "Calitate Aer full map",
          description: "Full air quality map with station details. Best on an empty dashboard view of type Panel." }),
    preview: false,
    documentationURL: "https://github.com/HomeRiz/CalitateAer",
  });
}
