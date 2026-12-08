
import { gradeColor, gradeLabel, lang, pageLang, textColor } from "./station-popup.js";
import { openChart } from "./chart-dialog.js";

const TAG = "calitateaer-summary-card";
const DOMAIN = "calitateaer";
const EDITOR_TAG = `${TAG}-editor`;
const WS = {
  estimate: `${DOMAIN}/estimate`,
  locations: `${DOMAIN}/locations`,
  add: `${DOMAIN}/locations/add`,
  history: `${DOMAIN}/history`,
};
const REFRESH_MS = 5 * 60 * 1000;

const TEXT = {
  en: {
    name: "Calitate Aer summary",
    description: "Air quality score, what affects it and the last 3 days, for one or more locations",
    affects: "What affects it",
    days: "Last 3 days",
    based: (n) => `Estimated from ${n} nearby station${n === 1 ? "" : "s"}`,
    nearest: "Nearest station",
    none: "No pollutant readings right now",
    loading: "Loading...",
    failed: "Could not load data",
    unknown: "Location",
    hint: "Add at least one location in the card settings",
    legacy: "This card now uses locations. Open the card settings and pick them again.",
    chart: "Show the chart",
    advice: {
      open: "Clean air, you can open the windows", short: "Clean air, open the windows briefly",
      outside: (t) => `, it is ${t}°C outside`, closed: "Keep the windows closed",
    },
    ed: {
      title: "Title", titlePh: "Optional",
      locations: "Locations", noLocations: "No locations yet. Add one below.",
      up: "Up", down: "Down", remove: "Remove",
      loading: "Loading...", missing: "Saved location (missing)", loadError: "Could not load saved locations",
      addSaved: "Add a saved location", noSaved: "No saved locations yet", add: "Add",
      addCoords: "Add coordinates (not saved)", name: "Name", lat: "Latitude", lon: "Longitude",
      useHome: "Use my home", addBtn: "Add", badCoords: "Enter a latitude and a longitude.",
      badLat: "Latitude must be between -90 and 90.", badLon: "Longitude must be between -180 and 180.",
      noHome: "Home coordinates are not set.",
      save: "Save a new location", saveBtn: "Save and add", badName: "Enter a name.",
      saved: "Saved. Sensors are being created.", saveError: "Could not save the location",
      note: "Sensors are created only for saved locations. Coordinates added here are calculated on the fly.",
    },
  },
  ro: {
    name: "Calitate Aer rezumat",
    description: "Scorul calității aerului, ce îl influențează și ultimele 3 zile, pentru una sau mai multe locații",
    affects: "Ce îl influențează",
    days: "Ultimele 3 zile",
    based: (n) => `Estimat din ${n === 1 ? "stația cea mai apropiată" : `${n} stații apropiate`}`,
    nearest: "Stația cea mai apropiată",
    none: "Nicio măsurătoare acum",
    loading: "Se încarcă...",
    failed: "Datele nu au putut fi încărcate",
    unknown: "Locație",
    hint: "Adăugați cel puțin o locație în setările cardului",
    legacy: "Acest card folosește acum locații. Deschideți setările cardului și alegeți-le din nou.",
    chart: "Arată graficul",
    advice: {
      open: "Aer curat, puteți deschide geamurile", short: "Aer curat, aerisiți scurt",
      outside: (t) => `, afară sunt ${t}°C`, closed: "Țineți geamurile închise",
    },
    ed: {
      title: "Titlu", titlePh: "Opțional",
      locations: "Locații", noLocations: "Nicio locație încă. Adăugați una mai jos.",
      up: "Sus", down: "Jos", remove: "Elimină",
      loading: "Se încarcă...", missing: "Locație salvată (lipsă)", loadError: "Nu s-au putut încărca locațiile salvate",
      addSaved: "Adaugă o locație salvată", noSaved: "Nu există locații salvate", add: "Adaugă",
      addCoords: "Adaugă coordonate (nesalvate)", name: "Nume", lat: "Latitudine", lon: "Longitudine",
      useHome: "Folosește locația mea", addBtn: "Adaugă", badCoords: "Introduceți latitudinea și longitudinea.",
      badLat: "Latitudinea trebuie să fie între -90 și 90.", badLon: "Longitudinea trebuie să fie între -180 și 180.",
      noHome: "Coordonatele casei nu sunt setate.",
      save: "Salvează o locație nouă", saveBtn: "Salvează și adaugă", badName: "Introduceți un nume.",
      saved: "Salvat. Senzorii se creează în scurt timp.", saveError: "Nu s-a putut salva locația",
      note: "Senzorii se creează doar pentru locațiile salvate. Coordonatele adăugate aici sunt calculate din mers.",
    },
  },
};

const CSS = `
ha-card { padding: 14px 16px; container-type: inline-size; }

@container (max-width: 380px) { .glabel { display: none; } }
@container (max-width: 190px) { .days3 .badge:not(:last-child) { display: none; } }
@container (max-width: 140px) { .days3 { display: none; } }
@container (max-width: 240px) {
  .main { gap: 10px; }
  .main > .score { min-width: 52px; height: 52px; font-size: 21px; }
  .label { font-size: 17px; }
}
[hidden] { display: none !important; }
.card-title { font-size: 16px; font-weight: 500; color: var(--primary-text-color); margin-bottom: 8px; }
.head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.place { font-size: 16px; font-weight: 500; color: var(--primary-text-color); }
.time { font-size: 12px; color: var(--secondary-text-color); }
.main { display: flex; align-items: center; gap: 14px; margin: 12px 0 10px; min-width: 0; }
.main > .score { flex-shrink: 0; }
.main > div:last-child { min-width: 0; }
.score {
  min-width: 64px; height: 64px; border-radius: 12px; display: flex; align-items: center;
  justify-content: center; font-size: 26px; font-weight: 700; padding: 0 8px; box-sizing: border-box;
}
.score.sm { min-width: 36px; width: 36px; height: 28px; font-size: 13px; padding: 0; border-radius: 8px; }
.label { font-size: 20px; font-weight: 600; color: var(--primary-text-color); overflow-wrap: anywhere; }
.sub { font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
.advice { font-size: 13px; color: var(--secondary-text-color); margin: 4px 0 0; overflow-wrap: anywhere; }
.section { font-size: 12px; font-weight: 600; color: var(--secondary-text-color); margin: 10px 0 6px;
  text-transform: uppercase; letter-spacing: 0.04em; }
.rows { display: grid; gap: 4px; }
.row { display: flex; align-items: center; gap: 8px; font-size: 14px; color: var(--primary-text-color); }
.row .name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row .value { color: var(--secondary-text-color); font-variant-numeric: tabular-nums; white-space: nowrap; }
.badge {
  display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px;
  border-radius: 4px; font-size: 12px; font-weight: 700; flex: 0 0 22px;
}
.badge.sm { width: 20px; height: 20px; flex-basis: 20px; font-size: 11px; }
.days { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.day { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 6px 0;
  border-radius: 8px; background: var(--secondary-background-color, rgba(127,127,127,0.08)); }
.day .dname { font-size: 12px; color: var(--secondary-text-color); }
.day .badge { width: 30px; height: 26px; font-size: 14px; }
.loc { display: flex; align-items: center; gap: 10px; padding: 8px 0; min-width: 0; }
.loc > .score, .loc > .days3, .loc > .glabel { flex-shrink: 0; }
.loc + .loc { border-top: 1px solid var(--divider-color); }
.lname { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  font-size: 14px; color: var(--primary-text-color); }
.glabel { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
.days3 { display: flex; gap: 4px; }
.msg { color: var(--secondary-text-color); font-size: 14px; }

[data-chart] { cursor: pointer; border-radius: 10px; }
[data-chart]:hover .score { filter: brightness(1.08); box-shadow: 0 0 0 2px var(--primary-color, #03a9f4); }
[data-chart]:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
.loc[data-chart] { border-radius: 0; }
`;

const EDITOR_CSS = `
:host { display: block; }
.ed { display: grid; gap: 12px; }
.sec { font-size: 12px; font-weight: 600; color: var(--secondary-text-color); text-transform: uppercase;
  letter-spacing: 0.04em; margin-top: 6px; }
label.f { display: grid; gap: 4px; font-size: 13px; color: var(--secondary-text-color); }
input, select {
  font: inherit; font-size: 14px; padding: 6px 8px; box-sizing: border-box; width: 100%; min-width: 0;
  border: 1px solid var(--divider-color); border-radius: 6px;
  background: var(--card-background-color, #fff); color: var(--primary-text-color);
}
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.row2 { display: flex; gap: 8px; align-items: center; }
.row2 > select { flex: 1; }
.btns { display: flex; gap: 8px; flex-wrap: wrap; }
button {
  font: inherit; font-size: 13px; padding: 6px 10px; border-radius: 6px; cursor: pointer;
  border: 1px solid var(--divider-color); background: var(--secondary-background-color, transparent);
  color: var(--primary-text-color);
}
button:disabled { opacity: 0.5; cursor: default; }
.loc { display: flex; align-items: center; gap: 6px; font-size: 14px; color: var(--primary-text-color); }
.loc .lname { flex: 1; }
.err { color: var(--error-color, #db4437); font-size: 13px; }
.ok { color: var(--success-color, #43a047); font-size: 13px; }
.note, .msg { font-size: 12px; color: var(--secondary-text-color); }
`;

const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const isNum = (v) => typeof v === "number" && Number.isFinite(v);

function text(hass) {
  return TEXT[lang(hass)] ?? TEXT.en;
}

function gradeCode(entry) {
  return entry?.grade ?? (entry?.symbol === "~" ? 0 : null);
}

function badge(code, content, extra = "") {
  return `<span class="badge ${extra}" style="background:${gradeColor(code)};color:${textColor(code)}">${esc(content ?? "-")}</span>`;
}

function scoreBox(code, content, extra = "") {
  return `<div class="score ${extra}" style="background:${gradeColor(code)};color:${textColor(code)}">${esc(content)}</div>`;
}

function scoreText(d) {
  return typeof d.score === "number" && Number.isFinite(d.score) ? d.score.toFixed(1) : d.symbol ?? "-";
}

function pastDays(d) {
  return (d.days ?? []).slice(0, -1).slice(-3);
}

function adviceLine(tr, d) {
  const base = d.advice ? tr.advice[d.advice] : null;
  if (!base) return "";
  const extra = d.advice === "short" && isNum(d.outdoor_temperature) ? tr.advice.outside(Math.round(d.outdoor_temperature)) : "";
  return `<div class="advice">${esc(base + extra)}</div>`;
}

function where(loc) {
  if (loc?.location_id) return { location_id: loc.location_id };
  if (isNum(loc?.latitude) && isNum(loc?.longitude)) return { latitude: loc.latitude, longitude: loc.longitude };
  return null;
}

function wsMessage(loc) {
  if (loc?.location_id) return { type: WS.estimate, location_id: loc.location_id };
  if (isNum(loc?.latitude) && isNum(loc?.longitude)) {
    return { type: WS.estimate, latitude: loc.latitude, longitude: loc.longitude, name: loc.name || `${loc.latitude}, ${loc.longitude}` };
  }
  return null;
}

class AirQualitySummaryCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { locations: [] };
    this._data = [];
    this._reqId = 0;
    this._started = false;
    this._lang = "";
    this._timer = null;
    const open = (e) => {
      const el = e.target.closest?.("[data-chart]");
      if (el) this._openChart(Number(el.dataset.chart));
    };
    this.shadowRoot.addEventListener("click", open);
    this.shadowRoot.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        if (e.target.closest?.("[data-chart]")) e.preventDefault();
        open(e);
      }
    });
  }

  _openChart(i) {
    const loc = this._config.locations?.[i];
    const w = where(loc);
    const hass = this._hass;
    if (!w || !hass) return;
    const title = this._data[i]?.ok?.name || loc.name || text(hass).unknown;
    openChart(hass, { title, load: (hours) => hass.callWS({ type: WS.history, ...w, hours }) });
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TAG);
  }

  static async getStubConfig(hass) {
    try {
      const res = await hass.callWS({ type: WS.locations });
      const first = res?.locations?.[0];
      return { locations: first ? [{ location_id: first.id }] : [] };
    } catch {
      return { locations: [] };
    }
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    if (config.locations !== undefined && !Array.isArray(config.locations)) throw new Error("Add at least one location");
    this._config = { ...config, locations: Array.isArray(config.locations) ? config.locations : [] };
    this._data = [];
    if (this._started) this._load();
    else this._render();
  }

  set hass(hass) {
    const first = !this._started && !!hass;
    this._hass = hass;
    if (first) {
      this._started = true;
      this._load();
    } else if (lang(hass) !== this._lang) {
      this._render();
    }
  }

  connectedCallback() {
    if (!this._timer) this._timer = setInterval(() => this._load(), REFRESH_MS);
    if (this._started) this._load();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer = null;
  }

  getCardSize() {

    const n = this._config.locations?.length ?? 0;
    return n <= 1 ? 5 : 1 + n;
  }

  getGridOptions() {
    return { columns: 6, min_columns: 4, rows: "auto" };
  }

  _load() {
    const hass = this._hass;
    const locs = this._config.locations ?? [];
    if (!hass || !locs.length) {
      this._render();
      return;
    }
    const id = ++this._reqId;
    const calls = locs.map((loc) => {
      const msg = wsMessage(loc);
      return msg ? Promise.resolve().then(() => hass.callWS(msg)) : Promise.reject(new Error("Invalid location"));
    });
    Promise.allSettled(calls).then((results) => {
      if (id !== this._reqId) return;
      this._data = results.map((r) => (r.status === "fulfilled" ? { ok: r.value } : { error: true }));
      this._render();
    });
  }

  _render() {
    this._lang = lang(this._hass);
    const tr = text(this._hass);
    const locs = this._config.locations ?? [];
    let body;
    if (!locs.length) {
      body = `<div class="msg">${esc(this._config.entity ? tr.legacy : tr.hint)}</div>`;
    } else if (locs.length === 1) {
      body = this._full(tr, locs[0], this._data[0], 0);
    } else {
      body = locs.map((loc, i) => this._row(tr, loc, this._data[i], i)).join("");
    }
    const title = this._config.title ? `<div class="card-title">${esc(this._config.title)}</div>` : "";
    this.shadowRoot.innerHTML = `<style>${CSS}</style><ha-card>${title}${body}</ha-card>`;
  }

  _full(tr, loc, entry, i) {
    if (!entry) return `<div class="msg">${esc(tr.loading)}</div>`;
    if (entry.error) return `<div class="msg">${esc(tr.failed)}</div>`;
    const hass = this._hass;
    const d = entry.ok;
    const code = gradeCode(d);
    const place = d.name || loc.name || tr.unknown;
    const time = d.measured_at
      ? new Date(d.measured_at).toLocaleTimeString(lang(hass), { hour: "2-digit", minute: "2-digit" })
      : "";
    const used = d.stations_used ?? [];
    const sub = used.length
      ? `${tr.based(used.length)}: ${used.slice(0, 3).map((s) => `${s.station} ${Math.round(s.distance_km)} km`).join(", ")}`
        + (used.length > 3 ? ` +${used.length - 3}` : "")
      : d.station ? `${tr.nearest}: ${d.station}` : "";

    const rows = (d.pollutants ?? []).slice(0, 3).map((p) => {
      const n = Number(p.value);
      const value = p.value === null || p.value === undefined || !Number.isFinite(n) ? "-" : n.toFixed(1);
      return `<div class="row">${badge(p.grade, p.grade ?? "-")}<span class="name">${esc(p.name)}</span>`
        + `<span class="value">${esc(value)} ${esc(p.unit)}</span></div>`;
    }).join("") || `<div class="msg">${esc(tr.none)}</div>`;

    const days = pastDays(d).map((x) => {
      const dayName = new Date(`${x.date}T12:00:00`).toLocaleDateString(lang(hass), { weekday: "short" });
      return `<div class="day"><span class="dname">${esc(dayName)}</span>${badge(gradeCode(x), x.symbol)}</div>`;
    }).join("");

    return `
      <div class="head"><span class="place">${esc(place)}</span><span class="time">${esc(time)}</span></div>
      <div class="main" data-chart="${i}" role="button" tabindex="0" title="${esc(tr.chart)}">
        ${scoreBox(code, scoreText(d))}
        <div><div class="label">${esc(gradeLabel(hass, code))}</div><div class="sub">${esc(sub)}</div></div>
      </div>
      ${adviceLine(tr, d)}
      <div class="section">${esc(tr.affects)}</div>
      <div class="rows">${rows}</div>
      ${days ? `<div class="section">${esc(tr.days)}</div><div class="days">${days}</div>` : ""}`;
  }

  _row(tr, loc, entry, i) {
    const fallback = esc(loc?.name || tr.unknown);
    if (!entry) return `<div class="loc"><span class="lname">${fallback}</span><span class="msg">${esc(tr.loading)}</span></div>`;
    if (entry.error) return `<div class="loc"><span class="lname">${fallback}</span><span class="msg">${esc(tr.failed)}</span></div>`;
    const d = entry.ok;
    const code = gradeCode(d);
    const days = pastDays(d).map((x) => badge(gradeCode(x), x.symbol ?? "-", "sm")).join("");
    return `<div class="loc" data-chart="${i}" role="button" tabindex="0" title="${esc(tr.chart)}">
        <span class="lname">${esc(d.name || loc.name || tr.unknown)}</span>
        ${scoreBox(code, scoreText(d), "sm")}
        <span class="glabel">${esc(gradeLabel(this._hass, code))}</span>
        <div class="days3">${days}</div>
      </div>`;
  }
}

class AirQualitySummaryCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { locations: [] };
    this._saved = null;
    this._reloading = false;
    this._reloadTimer = null;
    this._built = false;
    this._lang = "";
    this.shadowRoot.addEventListener("click", (e) => this._onClick(e));
  }

  setConfig(config) {
    this._config = { ...(config ?? {}), locations: Array.isArray(config?.locations) ? [...config.locations] : [] };
    if (!this._built) return;
    this._syncTitle();
    this._renderList();
    this._renderSelect();
  }

  set hass(hass) {
    const first = !this._built;
    this._hass = hass;
    if (first) {
      this._build();
      this._loadSaved();
      return;
    }
    this._q("#saveSec").hidden = !hass?.user?.is_admin;
    if (lang(hass) !== this._lang) this._applyText();
  }

  disconnectedCallback() {
    clearTimeout(this._reloadTimer);
  }

  _q(selector) {
    return this.shadowRoot.querySelector(selector);
  }

  _build() {
    this._built = true;
    this.shadowRoot.innerHTML = `<style>${EDITOR_CSS}</style>
      <div class="ed">
        <label class="f"><span data-t="title"></span><input id="title" data-ph="titlePh"></label>
        <div class="sec" data-t="locations"></div>
        <div id="list"></div>
        <div class="sec" data-t="addSaved"></div>
        <div class="row2"><select id="saved"></select><button data-act="add-saved" data-t="add"></button></div>
        <div class="err" id="savedErr"></div>
        <div class="sec" data-t="addCoords"></div>
        <label class="f"><span data-t="name"></span><input id="cName"></label>
        <div class="grid2">
          <label class="f"><span data-t="lat"></span><input id="cLat" type="number" step="any"></label>
          <label class="f"><span data-t="lon"></span><input id="cLon" type="number" step="any"></label>
        </div>
        <div class="btns">
          <button data-act="use-home" data-t="useHome"></button>
          <button data-act="add-coords" data-t="addBtn"></button>
        </div>
        <div class="err" id="coordErr"></div>
        <div id="saveSec" hidden>
          <div class="sec" data-t="save"></div>
          <label class="f"><span data-t="name"></span><input id="sName"></label>
          <div class="grid2">
            <label class="f"><span data-t="lat"></span><input id="sLat" type="number" step="any"></label>
            <label class="f"><span data-t="lon"></span><input id="sLon" type="number" step="any"></label>
          </div>
          <div class="btns"><button data-act="save" data-t="saveBtn"></button></div>
          <div class="err" id="saveErr"></div>
          <div class="ok" id="saveOk"></div>
        </div>
        <div class="note" data-t="note"></div>
      </div>`;
    this._q("#title").addEventListener("input", (e) => {
      const config = { ...this._config };
      const value = e.target.value.trim();
      if (value) config.title = value;
      else delete config.title;
      this._emitConfig(config);
    });
    this._q("#saveSec").hidden = !this._hass?.user?.is_admin;
    this._applyText();
  }

  _applyText() {
    const ed = text(this._hass).ed;
    this._lang = lang(this._hass);
    this.shadowRoot.querySelectorAll("[data-t]").forEach((el) => { el.textContent = ed[el.dataset.t]; });
    this.shadowRoot.querySelectorAll("[data-ph]").forEach((el) => { el.placeholder = ed[el.dataset.ph]; });
    this._syncTitle();
    this._renderList();
    this._renderSelect();
  }

  _syncTitle() {
    const input = this._q("#title");
    if (input && this.shadowRoot.activeElement !== input) input.value = this._config.title ?? "";
  }

  _onClick(e) {
    const btn = e.target.closest?.("button[data-act]");
    if (!btn || btn.disabled) return;
    const i = Number(btn.dataset.i);
    const locs = this._config.locations;
    switch (btn.dataset.act) {
      case "up": return this._move(i, -1);
      case "down": return this._move(i, 1);
      case "remove": return this._emitLocations(locs.filter((_, j) => j !== i));
      case "add-saved": return this._addSaved();
      case "add-coords": return this._addCoords();
      case "use-home": return this._useHome();
      case "save": return this._saveNew();
    }
  }

  _move(i, dir) {
    const list = [...this._config.locations];
    const j = i + dir;
    if (j < 0 || j >= list.length) return;
    [list[i], list[j]] = [list[j], list[i]];
    this._emitLocations(list);
  }

  _addSaved() {
    const id = this._q("#saved").value;
    const locs = this._config.locations;
    if (!id || locs.some((l) => l.location_id === id)) return;
    this._emitLocations([...locs, { location_id: id }]);
  }

  _readCoords(latSel, lonSel) {
    const ed = text(this._hass).ed;
    const latStr = this._q(latSel).value.trim();
    const lonStr = this._q(lonSel).value.trim();
    if (latStr === "" || lonStr === "" || !Number.isFinite(Number(latStr)) || !Number.isFinite(Number(lonStr))) {
      return { error: ed.badCoords };
    }
    const lat = Number(latStr);
    const lon = Number(lonStr);
    if (lat < -90 || lat > 90) return { error: ed.badLat };
    if (lon < -180 || lon > 180) return { error: ed.badLon };
    return { lat, lon };
  }

  _addCoords() {
    const { lat, lon, error } = this._readCoords("#cLat", "#cLon");
    const err = this._q("#coordErr");
    if (error) {
      err.textContent = error;
      return;
    }
    err.textContent = "";
    const name = this._q("#cName").value.trim() || `${lat}, ${lon}`;
    this._q("#cName").value = "";
    this._q("#cLat").value = "";
    this._q("#cLon").value = "";
    this._emitLocations([...this._config.locations, { name, latitude: lat, longitude: lon }]);
  }

  _useHome() {
    const home = this._hass?.config;
    const err = this._q("#coordErr");
    if (!isNum(home?.latitude) || !isNum(home?.longitude)) {
      err.textContent = text(this._hass).ed.noHome;
      return;
    }
    err.textContent = "";
    this._q("#cLat").value = String(home.latitude);
    this._q("#cLon").value = String(home.longitude);
  }

  _saveNew() {
    const ed = text(this._hass).ed;
    const name = this._q("#sName").value.trim();
    const err = this._q("#saveErr");
    const ok = this._q("#saveOk");
    err.textContent = "";
    ok.textContent = "";
    if (!name) {
      err.textContent = ed.badName;
      return;
    }
    const { lat, lon, error } = this._readCoords("#sLat", "#sLon");
    if (error) {
      err.textContent = error;
      return;
    }
    const btn = this.shadowRoot.querySelector('button[data-act="save"]');
    btn.disabled = true;
    this._hass.callWS({ type: WS.add, name, latitude: lat, longitude: lon })
      .then((res) => {
        if (!res?.id) throw new Error(ed.saveError);
        this._q("#sName").value = "";
        this._q("#sLat").value = "";
        this._q("#sLon").value = "";
        ok.textContent = ed.saved;
        this._reloading = true;
        this._emitLocations([...this._config.locations, { location_id: res.id }]);

        clearTimeout(this._reloadTimer);
        this._reloadTimer = setTimeout(() => this._loadSaved(), 1500);
      })
      .catch((e) => {
        err.textContent = e?.message || ed.saveError;
      })
      .finally(() => {
        btn.disabled = false;
      });
  }

  _loadSaved() {
    if (!this._hass) return;
    this._hass.callWS({ type: WS.locations })
      .then((res) => {
        this._saved = res?.locations ?? [];
        this._q("#savedErr").textContent = "";
      })
      .catch((e) => {
        this._saved = this._saved ?? [];
        this._q("#savedErr").textContent = `${text(this._hass).ed.loadError}: ${e?.message ?? ""}`;
      })
      .finally(() => {
        this._reloading = false;
        this._renderList();
        this._renderSelect();
      });
  }

  _emitConfig(config) {
    this._config = config;
    this._renderList();
    this._renderSelect();
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }

  _emitLocations(locations) {
    this._emitConfig({ ...this._config, locations });
  }

  _label(loc, ed) {
    if (loc?.location_id) {
      const found = this._saved?.find((s) => s.id === loc.location_id);
      if (found) return found.name;
      return this._saved === null || this._reloading ? ed.loading : ed.missing;
    }
    const coords = `(${Number(loc?.latitude).toFixed(4)}, ${Number(loc?.longitude).toFixed(4)})`;
    return loc?.name ? `${loc.name} ${coords}` : coords;
  }

  _renderList() {
    const ed = text(this._hass).ed;
    const locs = this._config.locations;
    const list = this._q("#list");
    if (!list) return;
    if (!locs.length) {
      list.innerHTML = `<div class="note">${esc(ed.noLocations)}</div>`;
      return;
    }
    list.innerHTML = locs.map((loc, i) => `<div class="loc">
        <span class="lname">${esc(this._label(loc, ed))}</span>
        <button data-act="up" data-i="${i}"${i === 0 ? " disabled" : ""}>${esc(ed.up)}</button>
        <button data-act="down" data-i="${i}"${i === locs.length - 1 ? " disabled" : ""}>${esc(ed.down)}</button>
        <button data-act="remove" data-i="${i}">${esc(ed.remove)}</button>
      </div>`).join("");
  }

  _renderSelect() {
    const ed = text(this._hass).ed;
    const sel = this._q("#saved");
    if (!sel) return;
    if (this._saved === null) {
      sel.innerHTML = `<option value="">${esc(ed.loading)}</option>`;
      sel.disabled = true;
      return;
    }
    if (!this._saved.length) {
      sel.innerHTML = `<option value="">${esc(ed.noSaved)}</option>`;
      sel.disabled = true;
      return;
    }
    const used = new Set(this._config.locations.map((l) => l.location_id).filter(Boolean));
    const prev = sel.value;
    sel.disabled = false;
    sel.innerHTML = this._saved.map((s) =>
      `<option value="${esc(s.id)}"${used.has(s.id) ? " disabled" : ""}>${esc(s.name)}</option>`).join("");
    if (prev && !used.has(prev)) sel.value = prev;
  }
}

if (!customElements.get(TAG)) customElements.define(TAG, AirQualitySummaryCard);
if (!customElements.get(EDITOR_TAG)) customElements.define(EDITOR_TAG, AirQualitySummaryCardEditor);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === TAG)) {
  window.customCards.push({
    type: TAG,
    name: (TEXT[pageLang()] ?? TEXT.en).name,
    description: (TEXT[pageLang()] ?? TEXT.en).description,
    preview: true,
    documentationURL: "https://github.com/HomeRiz/CalitateAer",
  });
}
