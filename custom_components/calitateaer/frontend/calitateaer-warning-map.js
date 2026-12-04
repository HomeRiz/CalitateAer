const TAG = "calitateaer-warning-map";
const LAYERS = ["wind", "rain", "pollution", "hazards"];
const DEFAULT_STATIONS = "sensor.rnmca_national_stations";
const ARROW_COLORS = ["#64b5f6", "#1e88e5", "#fdd835", "#e53935", "#fb8c00", "#9e9e9e"];
const GREEN = "#43a047";
const YELLOW = "#fdd835";
const ORANGE = "#fb8c00";
const RED = "#e53935";
const GREY = "#9e9e9e";
const STATE_COLORS = { clear: "var(--success-color, #43a047)", watch: ORANGE, warning: RED };
const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const VIEW = 600;
const HALF = VIEW / 2;
const MARGIN = 40;
const RAD = Math.PI / 180;

const STRINGS = {
  en: {
    layers: { wind: "Wind", rain: "Rain", pollution: "Pollution", hazards: "Hazards" },
    legendWind: "Wind: arrows point downwind, colour = speed (m/s)",
    legendRain: "Rain: circle size = mm last hour, hollow = no rain",
    legendPollution: "colour vs watch and warning limits",
    legendHazards: "Hazards: colour = severity, dashed = ETA",
    data: "Data",
    na: "n/a",
    farther: "Farther away",
    dataDelayed: "data delayed",
    source: "Data source: RNMCA (calitateaer.ro). Obtained free of charge through the RNMCA API. Informative, unofficial data.",
    measured: "Measured",
    ownAnalysis: "Warnings, estimates and arrival times are this integration's own analysis of RNMCA data, not RNMCA warnings.",
    entityNotFound: "Entity not found",
    waiting: "Waiting for Home Assistant",
    setWarningEntity: "Set warning_entity in the card configuration.",
    coordsMissing: "Monitored point coordinates are missing.",
    noLog: "No log entries",
    state: { clear: "clear", watch: "watch", warning: "warning" },
    now: "now",
    minutes: "min",
    hours: "h",
    days: "d",
    here: "in your area",
    eta: "ETA",
    mapLabel: "Weather and pollution map around",
    pollutant: "Pollutant",
    mmLastHour: "mm last hour",
    from: "from",
    watch: "watch",
    warning: "warning",
  },
  ro: {
    layers: { wind: "Vânt", rain: "Ploaie", pollution: "Poluare", hazards: "Pericole" },
    legendWind: "Vânt: săgețile indică spre unde bate vântul, culoarea = viteza (m/s)",
    legendRain: "Ploaie: mărimea cercului = mm în ultima oră, gol = fără ploaie",
    legendPollution: "culoarea față de limitele de atenție și avertizare",
    legendHazards: "Pericole: culoarea = gravitatea, linie punctată = ETA",
    data: "Date",
    na: "n/d",
    farther: "Mai departe",
    dataDelayed: "date întârziate",
    source: "Sursa datelor: RNMCA (calitateaer.ro). Date obținute gratuit prin API-ul RNMCA, cu caracter informativ, neoficial.",
    measured: "Măsurat",
    ownAnalysis: "Avertizările, estimările și orele de sosire sunt analiza proprie a acestei integrări pe baza datelor RNMCA, nu avertizări RNMCA.",
    entityNotFound: "Entitate negăsită",
    waiting: "Se așteaptă Home Assistant",
    setWarningEntity: "Setați warning_entity în configurarea cardului.",
    coordsMissing: "Lipsesc coordonatele punctului monitorizat.",
    noLog: "Nicio intrare în jurnal",
    state: { clear: "liber", watch: "atenție", warning: "avertizare" },
    now: "acum",
    minutes: "min",
    hours: "h",
    days: "z",
    here: "în zona ta",
    eta: "ETA",
    mapLabel: "Hartă meteo și poluare în jurul",
    pollutant: "Poluant",
    mmLastHour: "mm în ultima oră",
    from: "dinspre",
    watch: "atenție",
    warning: "avertizare",
  },
};

const CSS = `
:host { display: block; }
ha-card { overflow: hidden; color: var(--primary-text-color); }
.hdr { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 16px 16px 0; }
.title { font-size: 1.1em; font-weight: 500; }
.state { display: flex; align-items: center; gap: 6px; }
.stale { font-size: 0.75em; color: var(--secondary-text-color); }
.badge { color: #fff; border-radius: 12px; padding: 2px 10px; font-size: 0.75em; text-transform: uppercase; letter-spacing: 0.04em; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; padding: 10px 16px 4px; }
.chip { border: 1px solid var(--divider-color, #ccc); background: transparent; color: var(--secondary-text-color); border-radius: 16px; padding: 4px 12px; font: inherit; font-size: 0.85em; cursor: pointer; }
.chip.on { background: var(--primary-color, #03a9f4); border-color: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
select { font: inherit; font-size: 0.85em; color: var(--primary-text-color); background: var(--card-background-color, #fff); border: 1px solid var(--divider-color, #ccc); border-radius: 8px; padding: 3px 6px; }
.map-wrap { padding: 8px 16px; }
.map { width: 100%; height: auto; display: block; aspect-ratio: 1 / 1; border-radius: 8px; }
.legend { font-size: 0.8em; color: var(--secondary-text-color); padding: 6px 16px; }
.source { font-size: 0.72em; color: var(--secondary-text-color); padding: 8px 16px 12px; line-height: 1.4; }
.adv { color: var(--secondary-text-color); font-size: 0.9em; margin-top: 2px; }
.adv.top { padding: 4px 16px 0; }
.tag { font-size: 0.75em; text-transform: uppercase; letter-spacing: 0.03em; color: var(--secondary-text-color); margin-right: 4px; }
.events { margin: 0; padding: 0 16px 8px; list-style: none; font-size: 0.9em; }
.events li { border-left: 3px solid var(--divider-color, #ccc); padding: 2px 8px; margin: 4px 0; }
.far { padding: 0 16px 8px; font-size: 0.9em; }
.far summary { cursor: pointer; color: var(--secondary-text-color); padding: 4px 0; }
.far .events { padding: 0; }
.log { max-height: 180px; overflow-y: auto; padding: 4px 16px 12px; border-top: 1px solid var(--divider-color, #e0e0e0); margin-top: 8px; }
.row { display: flex; gap: 8px; border-left: 3px solid var(--divider-color, #ccc); padding: 3px 8px; font-size: 0.85em; }
.row .t { flex: none; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
.msg { padding: 12px 16px; color: var(--secondary-text-color); font-size: 0.9em; }
.ring { fill: none; stroke: var(--secondary-text-color, #757575); stroke-width: 1; stroke-dasharray: 4 4; opacity: 0.8; }
.pulse { fill: none; stroke-width: 3; transform-box: fill-box; transform-origin: center; animation: pulse 1.8s ease-out infinite; }
@keyframes pulse { from { transform: scale(0.5); opacity: 0.9; } to { transform: scale(2.5); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .pulse { animation: none; opacity: 0.5; } }
.lbl { font: 600 11px sans-serif; fill: var(--primary-text-color, #212121); stroke: var(--card-background-color, #fff); stroke-width: 3px; paint-order: stroke; }
.small { font-size: 10px; font-weight: 400; }
`;

function langOf(hass) {
  const lang = String(hass?.locale?.language || hass?.language || "en").toLowerCase();
  return lang.startsWith("ro") ? "ro" : "en";
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function num(value) {
  if (value === null || value === undefined || value === "" || typeof value === "boolean") return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function fx(n) {
  return Number(n).toFixed(1);
}

function hhmm(value) {
  if (value === null || value === undefined) return "--:--";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "--:--";
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function formatEta(minutes, t = STRINGS.en) {
  const m = num(minutes);
  if (m === null) return "";
  if (m <= 0) return t.now;
  if (m < 90) return `${Math.round(m)} ${t.minutes}`;
  if (m < 36 * 60) return `${(m / 60).toFixed(1)} ${t.hours}`;
  return `${(m / 1440).toFixed(1)} ${t.days}`;
}

function destination(lat, lon, bearingDeg, distKm) {
  const delta = distKm / 6371;
  const theta = bearingDeg * RAD;
  const phi1 = lat * RAD;
  const lambda1 = lon * RAD;
  const phi2 = Math.asin(Math.sin(phi1) * Math.cos(delta) + Math.cos(phi1) * Math.sin(delta) * Math.cos(theta));
  const lambda2 = lambda1 + Math.atan2(Math.sin(theta) * Math.sin(delta) * Math.cos(phi1), Math.cos(delta) - Math.sin(phi1) * Math.sin(phi2));
  return { lat: phi2 / RAD, lon: lambda2 / RAD };
}

function worldPx(lat, lon, zoom) {
  const size = 256 * 2 ** zoom;
  const x = ((lon + 180) / 360) * size;
  const merc = Math.log(Math.tan(lat * RAD) + 1 / Math.cos(lat * RAD));
  const y = ((1 - merc / Math.PI) / 2) * size;
  return { x, y };
}

function chooseZoom(lat, radiusKm) {
  for (let z = 12; z >= 5; z--) {
    const mpp = (156543.03 * Math.cos(lat * RAD)) / 2 ** z;
    if (VIEW * mpp >= 2 * radiusKm * 1000) return z;
  }
  return 5;
}

function makeView(poi, radiusKm) {
  const zoom = chooseZoom(poi.lat, radiusKm);
  const center = worldPx(poi.lat, poi.lon, zoom);
  const mpp = (156543.03 * Math.cos(poi.lat * RAD)) / 2 ** zoom;
  const xy = (lat, lon) => {
    const p = worldPx(lat, lon, zoom);
    return { x: p.x - center.x + HALF, y: p.y - center.y + HALF };
  };
  return { zoom, mpp, center, xy };
}

function inView(p) {
  return p.x > -MARGIN && p.x < VIEW + MARGIN && p.y > -MARGIN && p.y < VIEW + MARGIN;
}

function sevColor(severity) {
  if (severity === "warning") return RED;
  if (severity === "watch") return ORANGE;
  return GREY;
}

function logColor(entry) {
  if (entry.event === "ended") return GREY;
  if (entry.severity === "warning") return RED;
  if (entry.severity === "watch") return ORANGE;
  return "var(--primary-color, #03a9f4)";
}

function windColor(speed) {
  if (speed < 3) return ARROW_COLORS[0];
  if (speed < 8) return ARROW_COLORS[1];
  if (speed < 14) return YELLOW;
  return RED;
}

function pollColor(value, watch, warning) {
  if (!watch) return GREY;
  const ratio = value / watch;
  if (ratio < 0.5) return GREEN;
  if (ratio < 1) return YELLOW;
  if (warning !== null && value >= warning) return RED;
  return ORANGE;
}

function arrow(x1, y1, x2, y2, color, width = 2, dash = "") {
  const dashAttr = dash ? ` stroke-dasharray="${dash}"` : "";
  return `<line x1="${fx(x1)}" y1="${fx(y1)}" x2="${fx(x2)}" y2="${fx(y2)}" stroke="${color}" stroke-width="${width}" stroke-linecap="round"${dashAttr} marker-end="url(#m${color.slice(1)})"/>`;
}

function defs() {
  const markers = ARROW_COLORS.map((c) =>
    `<marker id="m${c.slice(1)}" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${c}"/></marker>`
  );
  return `<defs>${markers.join("")}</defs>`;
}

function tileLayer(view) {
  const n = 2 ** view.zoom;
  const { x: cx, y: cy } = view.center;
  const x0 = Math.floor((cx - HALF) / 256);
  const x1 = Math.floor((cx + HALF) / 256);
  const y0 = Math.max(0, Math.floor((cy - HALF) / 256));
  const y1 = Math.min(n - 1, Math.floor((cy + HALF) / 256));
  let out = "";
  for (let ty = y0; ty <= y1; ty++) {
    for (let tx = x0; tx <= x1; tx++) {
      const wrapped = ((tx % n) + n) % n;
      const href = TILE_URL.replace("{z}", view.zoom).replace("{x}", wrapped).replace("{y}", ty);
      out += `<image href="${href}" x="${fx(tx * 256 - cx + HALF)}" y="${fx(ty * 256 - cy + HALF)}" width="256" height="256" opacity="0.75"/>`;
    }
  }
  return out;
}

function ringLayer(view, radiusKm) {
  return [10, 25, 50]
    .filter((km) => km < radiusKm)
    .map((km) => {
      const r = (km * 1000) / view.mpp;
      return `<circle class="ring" cx="${HALF}" cy="${HALF}" r="${fx(r)}"/><text class="lbl small" x="${HALF + 4}" y="${fx(HALF - r + 11)}">${km} km</text>`;
    })
    .join("");
}

function rainLayer(view, stations, t) {
  let out = "";
  for (const s of stations) {
    const mm = num(s.r?.rain);
    if (mm === null) continue;
    const p = view.xy(s.lat, s.lon);
    if (!inView(p)) continue;
    const title = `<title>${esc(`${s.name}: ${mm} ${t.mmLastHour}`)}</title>`;
    if (mm <= 0) {
      out += `<circle cx="${fx(p.x)}" cy="${fx(p.y)}" r="2.5" fill="none" stroke="${GREY}" stroke-width="1">${title}</circle>`;
      continue;
    }
    const r = Math.min(6 + 4 * Math.sqrt(mm), 40);
    const fill = mm >= 10 ? "#8e24aa" : "#1e88e5";
    const opacity = Math.min(0.35 + 0.02 * mm, 0.8).toFixed(2);
    const label = mm >= 1 ? `<text class="lbl" x="${fx(p.x)}" y="${fx(p.y)}" dy="4" text-anchor="middle">${mm.toFixed(1)}</text>` : "";
    out += `<g>${title}<circle cx="${fx(p.x)}" cy="${fx(p.y)}" r="${fx(r)}" fill="${fill}" fill-opacity="${opacity}"/>${label}</g>`;
  }
  return out;
}

function pollutionLayer(view, stations, key, limit, units, t) {
  const watch = num(limit.watch);
  const warning = num(limit.warning);
  const unit = limit.unit || units[key] || "";
  const limitText = `${t.watch} ${watch ?? t.na}, ${t.warning} ${warning ?? t.na}`;
  let out = "";
  for (const s of stations) {
    const value = num(s.r?.[key]);
    if (value === null) continue;
    const p = view.xy(s.lat, s.lon);
    if (!inView(p)) continue;
    const big = watch !== null && value >= watch;
    const title = `<title>${esc(`${s.name}: ${key} ${value} ${unit} (${limitText})`)}</title>`;
    out += `<circle cx="${fx(p.x)}" cy="${fx(p.y)}" r="${big ? 10 : 7}" fill="${pollColor(value, watch, warning)}" stroke="#fff" stroke-width="1.5">${title}</circle>`;
  }
  return out;
}

function windLayer(view, stations, t) {
  let out = "";
  for (const s of stations) {
    const speed = num(s.r?.wind_speed);
    const dir = num(s.r?.wind_dir);
    if (speed === null || dir === null) continue;
    const p = view.xy(s.lat, s.lon);
    if (!inView(p)) continue;
    const len = Math.min(10 + 6 * speed, 60);
    const theta = ((dir + 180) % 360) * RAD;
    const tip = { x: p.x + len * Math.sin(theta), y: p.y - len * Math.cos(theta) };
    const from = String(Math.round(dir) % 360).padStart(3, "0");
    const title = `<title>${esc(`${s.name}: ${speed.toFixed(1)} m/s ${t.from} ${from}°`)}</title>`;
    out += `<g>${title}${arrow(p.x, p.y, tip.x, tip.y, windColor(speed), 2)}</g>`;
  }
  return out;
}

function hazardLayer(view, poi, events, t) {
  let out = "";
  for (const ev of events) {
    const color = sevColor(ev.severity);
    const here = ev.relevance === "here";
    if (here) {
      out += `<circle class="pulse" cx="${HALF}" cy="${HALF}" r="16" style="stroke:${color}"/>`;
    }
    const bearing = num(ev.bearing_deg);
    const km = num(ev.nearest_km);
    if (bearing === null || km === null) continue;
    const pos = destination(poi.lat, poi.lon, bearing, km);
    const p = view.xy(pos.lat, pos.lon);
    const kind = ev.kind || "";
    out += `<g><title>${esc(ev.summary || kind)}</title><circle cx="${fx(p.x)}" cy="${fx(p.y)}" r="6" fill="${color}" stroke="#fff" stroke-width="1.5"/><text class="lbl" x="${fx(p.x + 9)}" y="${fx(p.y + 4)}">${esc(kind)}</text></g>`;
    if (here) continue;
    const heading = num(ev.heading_deg);
    if (heading === null) continue;
    const theta = heading * RAD;
    const ux = Math.sin(theta);
    const uy = -Math.cos(theta);
    if (!ev.approaching) {
      out += arrow(p.x, p.y, p.x + 40 * ux, p.y + 40 * uy, GREY, 1);
      continue;
    }
    const toPoi = { x: HALF - p.x, y: HALF - p.y };
    const dist = Math.hypot(toPoi.x, toPoi.y);
    const along = toPoi.x * ux + toPoi.y * uy;
    const len = Math.min(Math.max(along, 20), dist);
    const tip = { x: p.x + len * ux, y: p.y + len * uy };
    out += arrow(p.x, p.y, tip.x, tip.y, color, 4, "8 5");
    const eta = formatEta(ev.eta_minutes, t);
    if (eta) out += `<text class="lbl" x="${fx(tip.x + 6)}" y="${fx(tip.y - 6)}">${esc(`${t.eta} ${eta}`)}</text>`;
  }
  return out;
}

function distantLayer(view, poi, events) {
  let out = "";
  for (const ev of events) {
    const bearing = num(ev.bearing_deg);
    const km = num(ev.nearest_km);
    if (bearing === null || km === null) continue;
    const pos = destination(poi.lat, poi.lon, bearing, km);
    const p = view.xy(pos.lat, pos.lon);
    const kind = ev.kind || "";
    out += `<g opacity="0.6"><title>${esc(ev.summary || kind)}</title><circle cx="${fx(p.x)}" cy="${fx(p.y)}" r="4" fill="${GREY}" stroke="#fff" stroke-width="1"/><text class="lbl small" style="fill:${GREY}" x="${fx(p.x + 6)}" y="${fx(p.y + 3)}">${esc(kind)}</text></g>`;
  }
  return out;
}

function poiMarker(poi) {
  return `<g><title>${esc(poi.name)}</title><circle cx="${HALF}" cy="${HALF}" r="9" fill="#fff" stroke="#263238" stroke-width="2"/><path d="M294,302 L300,296 L306,302 M296,300 V306 H304 V300" fill="none" stroke="#263238" stroke-width="1.5"/></g><text class="lbl" x="${HALF + 12}" y="${HALF - 8}">${esc(poi.name)}</text>`;
}

function buildMap(o) {
  const { view, poi, radius, stations, events, distant = [], layers, pollutant, limits, units, tiles } = o;
  const t = o.t || STRINGS.en;
  let body = `<rect width="${VIEW}" height="${VIEW}" style="fill:var(--card-background-color, #fff)"/>`;
  if (tiles) {
    body += tileLayer(view) + `<text class="lbl small" x="596" y="594" text-anchor="end">© OpenStreetMap contributors</text>`;
  }
  body += ringLayer(view, radius);
  if (layers.has("rain")) body += rainLayer(view, stations, t);
  if (layers.has("pollution") && pollutant) body += pollutionLayer(view, stations, pollutant, limits[pollutant] || {}, units, t);
  if (layers.has("wind")) body += windLayer(view, stations, t);
  if (layers.has("hazards")) body += distantLayer(view, poi, distant) + hazardLayer(view, poi, events, t);
  body += poiMarker(poi);
  return `<svg class="map" viewBox="0 0 ${VIEW} ${VIEW}" role="img" aria-label="${esc(`${t.mapLabel} ${poi.name}`)}">${defs()}${body}</svg>`;
}

function normalize(config) {
  const c = config || {};
  const radius = num(c.radius_km);
  const layers = Array.isArray(c.layers) ? c.layers.filter((l) => LAYERS.includes(l)) : [...LAYERS];
  return {
    warning_entity: String(c.warning_entity || ""),
    stations_entity: String(c.stations_entity || DEFAULT_STATIONS),
    log_entity: String(c.log_entity || ""),
    radius_km: radius !== null && radius > 0 ? radius : 60,
    layers,
    pollutant: String(c.pollutant || "pm10"),
    tiles: c.tiles !== false,
    title: String(c.title || ""),
  };
}

function geoStations(stations) {
  return stations
    .map((s) => ({ ...s, lat: num(s.lat), lon: num(s.lon) }))
    .filter((s) => s.lat !== null && s.lon !== null);
}

function latestTime(stations) {
  let best = null;
  for (const s of stations) {
    const t = Date.parse(s.t);
    if (!Number.isNaN(t) && (best === null || t > best)) best = t;
  }
  return best;
}

function msg(text) {
  return `<div class="msg">${esc(text)}</div>`;
}

function header(title, stateKey, stale, t) {
  const key = String(stateKey || "");
  const label = Object.hasOwn(t.state, key) ? t.state[key] : key;
  const badge = key ? `<span class="badge" style="background:${STATE_COLORS[key] || GREY}">${esc(label)}</span>` : "";
  const note = stale ? `<span class="stale">${esc(t.dataDelayed)}</span>` : "";
  return `<div class="hdr"><div class="title">${esc(title)}</div><div class="state">${note}${badge}</div></div>`;
}

function pollutantOptions(stations, limits) {
  return Object.keys(limits).filter((k) => stations.some((s) => num(s.r?.[k]) !== null));
}

function chips(layers, pollutants, pollutant, t) {
  const buttons = LAYERS.map((l) => {
    const on = layers.has(l);
    return `<button type="button" class="chip${on ? " on" : ""}" data-layer="${l}" aria-pressed="${on}">${esc(t.layers[l])}</button>`;
  }).join("");
  const select = pollutants.length
    ? `<select data-pollutant aria-label="${esc(t.pollutant)}">${pollutants
        .map((k) => `<option value="${esc(k)}"${k === pollutant ? " selected" : ""}>${esc(k.toUpperCase())}</option>`)
        .join("")}</select>`
    : "";
  return `<div class="chips">${buttons}${select}</div>`;
}

function footer(attrs, t) {
  const source = typeof attrs?.attribution === "string" && attrs.attribution ? attrs.attribution : t.source;
  const when = attrs?.updated ? new Date(attrs.updated) : null;
  const time = when && !isNaN(when) ? `${esc(t.measured)}: ${esc(when.toLocaleString())}. ` : "";
  return `<div class="source">${time}${esc(source)}<br>${esc(t.ownAnalysis)}</div>`;
}

function legend(layers, pollutant, limits, units, stations, t) {
  const parts = [];
  if (layers.has("wind")) parts.push(t.legendWind);
  if (layers.has("rain")) parts.push(t.legendRain);
  if (layers.has("pollution") && pollutant) {
    const unit = limits[pollutant]?.unit || units[pollutant] || "";
    parts.push(`${pollutant.toUpperCase()}${unit ? ` (${unit})` : ""}: ${t.legendPollution}`);
  }
  if (layers.has("hazards")) parts.push(t.legendHazards);
  const latest = latestTime(stations);
  parts.push(`${t.data}: ${latest === null ? t.na : hhmm(latest)}`);
  return parts.map(esc).join(" &middot; ");
}

function eventItem(ev, t) {
  const tag = ev.relevance === "here" ? `<span class="tag">${esc(t.here)}</span>` : "";
  const advice = ev.advice ? `<div class="adv">${esc(ev.advice)}</div>` : "";
  return `<li style="border-left-color:${sevColor(ev.severity)}">${tag}${esc(ev.summary || ev.kind || "")}${advice}</li>`;
}

function farther(distant, t) {
  const items = distant.map((ev) => `<li style="color:${GREY}">${esc(ev.summary || ev.kind || "")}</li>`).join("");
  return `<details class="far"><summary>${esc(t.farther)} (${distant.length})</summary><ul class="events">${items}</ul></details>`;
}

function logSection(state, id, t) {
  if (!state) return msg(`${t.entityNotFound}: ${id}`);
  const entries = Array.isArray(state.attributes?.entries) ? state.attributes.entries : [];
  const rows = entries
    .map((e) => `<div class="row" style="border-left-color:${logColor(e)}"><span class="t">${esc(hhmm(e.time))}</span><span class="m">${esc(e.message || e.event || "")}</span></div>`)
    .join("");
  return `<div class="log">${rows || msg(t.noLog)}</div>`;
}

class CalitateAerWarningMap extends HTMLElement {
  constructor() {
    super();
    this._root = this.attachShadow({ mode: "open" });
    this._root.innerHTML = `<style>${CSS}</style><div class="wrap"></div>`;
    this._cfg = normalize({});
    this._layers = new Set(this._cfg.layers);
    this._pollutant = this._cfg.pollutant;
    this._hass = null;
    this._sig = null;
    this._root.addEventListener("click", (e) => {
      const button = e.target.closest?.("[data-layer]");
      if (!button) return;
      const layer = button.dataset.layer;
      if (this._layers.has(layer)) this._layers.delete(layer);
      else this._layers.add(layer);
      this._render();
    });
    this._root.addEventListener("change", (e) => {
      if (!e.target.matches?.("select[data-pollutant]")) return;
      this._pollutant = e.target.value;
      this._render();
    });
  }

  setConfig(config) {
    this._cfg = normalize(config);
    this._layers = new Set(this._cfg.layers);
    this._pollutant = this._cfg.pollutant;
    this._sig = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const sig = this._signature(hass);
    if (sig === this._sig) return;
    this._sig = sig;
    this._render();
  }

  getCardSize() {
    return 8;
  }

  static getStubConfig() {
    return { warning_entity: "", stations_entity: DEFAULT_STATIONS };
  }

  _signature(hass) {
    const cfg = this._cfg;
    return [cfg.warning_entity, cfg.stations_entity, cfg.log_entity]
      .filter(Boolean)
      .map((id) => {
        const state = hass.states?.[id];
        return state ? `${id}@${state.last_updated}` : `${id}!`;
      })
      .join("|");
  }

  _render() {
    const wrap = this._root.querySelector(".wrap");
    if (!this._hass) {
      wrap.innerHTML = `<ha-card>${msg(STRINGS.en.waiting)}</ha-card>`;
      return;
    }
    const oldLog = this._root.querySelector(".log");
    const logTop = oldLog ? oldLog.scrollTop : 0;
    const oldFar = this._root.querySelector("details.far");
    const farOpen = oldFar?.open === true;
    wrap.innerHTML = `<ha-card>${this._body(this._hass)}</ha-card>`;
    const newLog = this._root.querySelector(".log");
    if (newLog) newLog.scrollTop = logTop;
    const newFar = this._root.querySelector("details.far");
    if (newFar && farOpen) newFar.open = true;
  }

  _body(hass) {
    const t = STRINGS[langOf(hass)];
    const cfg = this._cfg;
    const fallbackTitle = cfg.title || "CalitateAer";
    if (!cfg.warning_entity) {
      return header(fallbackTitle, "", false, t) + msg(t.setWarningEntity);
    }
    const warn = hass.states?.[cfg.warning_entity];
    if (!warn) {
      return header(fallbackTitle, "", false, t) + msg(`${t.entityNotFound}: ${cfg.warning_entity}`);
    }
    const a = warn.attributes || {};
    const poi = {
      lat: num(a.monitored_point_latitude),
      lon: num(a.monitored_point_longitude),
      name: a.monitored_point || "",
    };
    const title = cfg.title || (poi.name ? `RNMCA ${poi.name}` : "RNMCA");
    let html = header(title, a.state_key, a.stale === true, t);
    if (poi.lat === null || poi.lon === null) {
      return html + msg(t.coordsMissing);
    }

    const stationState = hass.states?.[cfg.stations_entity];
    if (!stationState) html += msg(`${t.entityNotFound}: ${cfg.stations_entity}`);
    const stations = geoStations(Array.isArray(stationState?.attributes?.stations) ? stationState.attributes.stations : []);
    const units = stationState?.attributes?.units || {};
    const limits = a.limits || {};
    const events = Array.isArray(a.events) ? a.events : [];
    const distant = Array.isArray(a.distant_events) ? a.distant_events : [];

    const pollutants = pollutantOptions(stations, limits);
    const pollutant = pollutants.includes(this._pollutant) ? this._pollutant : pollutants[0] || this._pollutant;
    const view = makeView(poi, cfg.radius_km);

    html += chips(this._layers, pollutants, pollutant, t);
    html += `<div class="map-wrap">${buildMap({
      view, poi, radius: cfg.radius_km, stations, events, distant, layers: this._layers,
      pollutant, limits, units, tiles: cfg.tiles, t,
    })}</div>`;
    html += `<div class="legend">${legend(this._layers, pollutant, limits, units, stations, t)}</div>`;
    if (a.advice) html += `<div class="adv top">${esc(a.advice)}</div>`;
    if (events.length) {
      html += `<ul class="events">${events.map((ev) => eventItem(ev, t)).join("")}</ul>`;
    }
    if (distant.length) html += farther(distant, t);
    if (cfg.log_entity) html += logSection(hass.states?.[cfg.log_entity], cfg.log_entity, t);
    html += footer(stationState?.attributes, t);
    return html;
  }
}

if (!customElements.get(TAG)) {
  customElements.define(TAG, CalitateAerWarningMap);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === TAG)) {
  window.customCards.push({
    type: TAG,
    name: "CalitateAer Warning Map",
    description: "Wind, rain, pollutant and hazard map for RNMCA stations",
    preview: false,
  });
}
