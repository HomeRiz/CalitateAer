const DOMAIN = "calitateaer";

const BUCHAREST = "Europe/Bucharest";
const NAVY = "#1a237e";
const LEGEND_ORDER = [1, 2, 3, 4, 5, 6, 0, null];
const GRADE_COLORS = {
  0: "#4d8fec",
  1: "#7fece4",
  2: "#72c8aa",
  3: "#eee461",
  4: "#ec5e58",
  5: "#882037",
  6: "#72307c",
  missing: "#989898",
};
const DARK_TEXT_CODES = new Set([1, 2, 3]);

const TIME_FORMAT = new Intl.DateTimeFormat("en-GB", {
  timeZone: BUCHAREST,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export const I18N = {
  en: {
    title: "Air quality",
    updated: "Updated",
    loading: "Loading…",
    error: "Could not load data",
    close: "Close",
    menu: "Menu",
    reset: "Reset view",
    zoom_in: "Zoom in",
    zoom_out: "Zoom out",
    places: "Your places",
    stations: "stations",
    select_station: "Click a station on the map",
    nearest: "Nearest station",
    tab_indices: "Indices",
    tab_info: "Information",
    tab_charts: "Charts",
    hourly_general: "Hourly general index",
    general_today: "General index today*",
    general_yesterday: "General index yesterday*",
    today: "Today",
    trend_improved: "↓ Improved vs yesterday",
    trend_worse: "↑ Worse vs yesterday",
    trend_unchanged: "→ Same as yesterday",
    col_name: "Name",
    col_hourly: "Hourly index",
    col_today: "Today*",
    col_yesterday: "Yesterday*",
    footnote: "* Calculated by this integration from hourly values (daily mean).",
    info_name: "Name",
    info_code: "Code",
    info_coords: "Coordinates",
    info_lat: "Latitude",
    info_lon: "Longitude",
    info_alt: "Altitude",
    info_emission: "Emission type",
    info_area: "Area type",
    no_data: "No data yet",
    grade_0: "Insufficient data",
    grade_1: "Good",
    grade_2: "Acceptable",
    grade_3: "Moderate",
    grade_4: "Bad",
    grade_5: "Very bad",
    grade_6: "Extremely bad",
    grade_missing: "Missing data",
  },
  ro: {
    title: "Calitatea aerului",
    updated: "Actualizat",
    loading: "Se încarcă…",
    error: "Datele nu au putut fi încărcate",
    close: "Închide",
    menu: "Meniu",
    reset: "Resetează harta",
    zoom_in: "Mărește",
    zoom_out: "Micșorează",
    places: "Locurile tale",
    stations: "stații",
    select_station: "Alegeți o stație de pe hartă",
    nearest: "Cea mai apropiată stație",
    tab_indices: "Indici",
    tab_info: "Informații",
    tab_charts: "Grafice",
    hourly_general: "Indice orar general",
    general_today: "Indice general de azi*",
    general_yesterday: "Indice general de ieri*",
    today: "Azi",
    trend_improved: "↓ S-a îmbunătățit față de ieri",
    trend_worse: "↑ S-a înrăutățit față de ieri",
    trend_unchanged: "→ La fel ca ieri",
    col_name: "Denumire",
    col_hourly: "Indice orar",
    col_today: "Azi*",
    col_yesterday: "Ieri*",
    footnote: "* Calculat de această integrare din valorile orare (media zilnică).",
    info_name: "Denumire",
    info_code: "Cod",
    info_coords: "Coordonate",
    info_lat: "Latitudine",
    info_lon: "Longitudine",
    info_alt: "Altitudine",
    info_emission: "Tip emisie",
    info_area: "Tip zonă",
    no_data: "Încă nu există date",
    grade_0: "Date insuficiente",
    grade_1: "Bun",
    grade_2: "Acceptabil",
    grade_3: "Moderat",
    grade_4: "Rău",
    grade_5: "Foarte rău",
    grade_6: "Extrem de rău",
    grade_missing: "Date lipsă",
  },
};

export const POPUP_CSS = `
.ca-root {
  box-sizing: border-box;
  color: var(--primary-text-color, #212121);
  background: linear-gradient(var(--card-background-color, #fff), var(--card-background-color, #fff)), var(--primary-background-color, #fff);
  font-size: 14px;
  line-height: 1.35;
  font-family: inherit;
}
.ca-root *, .ca-root *::before, .ca-root *::after { box-sizing: border-box; }
.ca-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 4px 12px;
  padding: 8px 14px 4px;
}
.ca-code { font-size: 18px; font-weight: 600; }
.ca-name { font-size: 13px; color: var(--secondary-text-color, #727272); }
.ca-meta { font-size: 12px; color: var(--secondary-text-color, #727272); text-align: right; }
.ca-tabs {
  display: flex;
  gap: 2px;
  padding: 0 8px;
  overflow-x: auto;
  border-bottom: 1px solid var(--divider-color, #e0e0e0);
}
.ca-tab {
  flex: 0 0 auto;
  background: none;
  border: 0;
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  padding: 6px 10px;
  font: inherit;
  color: var(--secondary-text-color, #727272);
  cursor: pointer;
  white-space: nowrap;
}
.ca-tab.active {
  color: var(--primary-color, #03a9f4);
  border-bottom-color: var(--primary-color, #03a9f4);
  font-weight: 600;
}
.ca-panel { padding: 6px 14px 10px; }
.ca-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 8px;
  padding: 3px 0;
  border-bottom: 1px solid var(--divider-color, #e0e0e0);
}
.ca-label { color: var(--secondary-text-color, #727272); }
.ca-value {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
  margin-left: auto;
}
.ca-dominant { font-weight: 600; }
.ca-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 22px;
  width: 22px;
  height: 22px;
  border-radius: 3px;
  font-size: 12px;
  font-weight: 700;
  line-height: 1;
}
.ca-week {
  display: flex;
  justify-content: space-between;
  gap: 4px;
  margin: 6px 0 2px;
}
.ca-day {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  min-width: 0;
  flex: 1 1 0;
}
.ca-day-name {
  font-size: 11px;
  color: var(--secondary-text-color, #727272);
  white-space: nowrap;
}
.ca-trend { font-size: 13px; margin: 2px 0 4px; }
.ca-table-wrap { overflow-x: auto; margin-top: 4px; }
.ca-table {
  width: 100%;
  min-width: 320px;
  border-collapse: collapse;
  font-size: 12px;
}
.ca-table th, .ca-table td {
  border: 1px solid var(--divider-color, #e0e0e0);
  padding: 3px 5px;
  text-align: center;
  vertical-align: middle;
}
.ca-table th {
  font-weight: 600;
  color: var(--secondary-text-color, #727272);
}
.ca-table td.ca-name-cell { text-align: left; font-weight: 600; }
.ca-cell {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 1px 6px;
}
.ca-cell .ca-cell-time { flex-basis: 100%; text-align: center; }
.ca-cell-value { white-space: nowrap; }
.ca-cell-time {
  font-size: 10px;
  color: var(--secondary-text-color, #727272);
  white-space: nowrap;
}
.ca-note { font-size: 11px; color: var(--secondary-text-color, #727272); margin: 6px 0 2px; }
.ca-attribution { font-size: 11px; color: var(--secondary-text-color, #727272); margin: 2px 0 0; }
.ca-info { width: 100%; border-collapse: collapse; }
.ca-info th, .ca-info td {
  padding: 6px 4px;
  border-bottom: 1px solid var(--divider-color, #e0e0e0);
  text-align: left;
  vertical-align: top;
}
.ca-info th {
  width: 40%;
  padding-right: 8px;
  font-weight: 500;
  color: var(--secondary-text-color, #727272);
}
.ca-charts { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-start; }
.ca-chart-buttons { display: flex; flex-direction: column; gap: 4px; flex: 0 0 auto; }
.ca-chart-btn {
  background: none;
  border: 1px solid var(--divider-color, #e0e0e0);
  border-radius: 6px;
  padding: 4px 8px;
  font: inherit;
  font-size: 13px;
  text-align: left;
  color: var(--primary-text-color, #212121);
  cursor: pointer;
  white-space: nowrap;
}
.ca-chart-btn.active {
  border-color: var(--primary-color, #03a9f4);
  color: var(--primary-color, #03a9f4);
  font-weight: 600;
}
.ca-chart { flex: 1 1 260px; min-width: 0; }
.ca-svg { display: block; width: 100%; height: auto; max-height: 260px; }
.ca-svg text { fill: var(--secondary-text-color, #727272); font-size: 11px; }
.ca-svg .ca-grid { stroke: var(--divider-color, #e0e0e0); stroke-width: 1; }
.ca-svg .ca-axis { stroke: var(--secondary-text-color, #727272); stroke-width: 1; }
.ca-empty { color: var(--secondary-text-color, #727272); padding: 24px 0; text-align: center; }
.ca-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-top: 10px;
  font-size: 12px;
}
.ca-legend-item { display: inline-flex; align-items: center; gap: 5px; }
`;

function codeKey(code) {
  return code === null || code === undefined ? "missing" : String(code);
}

function num(value) {
  if (value === null || value === undefined || value === "") return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ESCAPES[ch]);
}

export function lang(hass) {
  return String(hass?.language ?? "").toLowerCase().startsWith("ro") ? "ro" : "en";
}

const ATTRIBUTION = {
  ro: "Sursa datelor: RNMCA (calitateaer.ro). Date obținute gratuit prin API-ul RNMCA, cu caracter informativ, neoficial. Indicii zilnici sunt calculați de această integrare din valorile orare.",
  en: "Data source: RNMCA (calitateaer.ro). Obtained free of charge through the RNMCA API. Informative, unofficial data. Daily indices are calculated by this integration from hourly values.",
};

export function attributionText(hass, fallback) {
  return fallback ? ATTRIBUTION[lang(hass)] : "";
}

export function pageLang() {
  let stored = "";
  try { stored = JSON.parse(localStorage.getItem("selectedLanguage") ?? "null") ?? ""; } catch (err) { stored = ""; }
  return lang({ language: stored || document.documentElement.lang || navigator.language });
}

export function t(hass, key) {
  return I18N[lang(hass)]?.[key] ?? I18N.en[key] ?? key;
}

export function gradeColor(code) {
  return GRADE_COLORS[codeKey(code)] ?? GRADE_COLORS.missing;
}

export function gradeSymbol(code) {
  const n = num(code);
  if (n === null) return "-";
  if (n === 0) return "~";
  if (Number.isInteger(n) && n >= 1 && n <= 6) return String(n);
  return "-";
}

export function textColor(code) {
  const n = num(code);
  return n !== null && DARK_TEXT_CODES.has(n) ? "#000" : "#fff";
}

export function gradeLabel(hass, code) {
  const n = num(code);
  return t(hass, n === null ? "grade_missing" : `grade_${n}`);
}

export function badge(hass, code) {
  const label = gradeLabel(hass, code);
  return `<span class="ca-badge" role="img" aria-label="${esc(label)}" title="${esc(label)}" style="background:${gradeColor(code)};color:${textColor(code)}">${esc(gradeSymbol(code))}</span>`;
}

export function legendHtml(hass) {
  const items = LEGEND_ORDER.map(
    (code) => `<span class="ca-legend-item">${badge(hass, code)}<span>${esc(gradeLabel(hass, code))}</span></span>`,
  ).join("");
  return `<div class="ca-legend">${items}</div>`;
}

function bucharestParts(value) {
  const ms = typeof value === "number" ? value : Date.parse(value);
  if (!Number.isFinite(ms)) return null;
  const parts = {};
  for (const part of TIME_FORMAT.formatToParts(new Date(ms))) {
    parts[part.type] = part.value;
  }
  return parts;
}

export function formatTime(hass, iso) {
  const p = bucharestParts(iso);
  if (!p) return "-";
  return `${p.year}/${p.month}/${p.day} ${p.hour}:${p.minute}`;
}

function weekdayShort(hass, date) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(date ?? ""));
  if (!m) return "";
  const when = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 12));
  const locale = lang(hass) === "ro" ? "ro-RO" : "en-GB";
  return new Intl.DateTimeFormat(locale, { weekday: "short", timeZone: BUCHAREST }).format(when);
}

function dayLabel(hass, ms) {
  const locale = lang(hass) === "ro" ? "ro-RO" : "en-GB";
  return new Intl.DateTimeFormat(locale, { day: "2-digit", month: "2-digit", timeZone: BUCHAREST }).format(new Date(ms));
}

export function loadMap(hass) {
  return hass.callWS({ type: `${DOMAIN}/map` });
}

export function loadStation(hass, stationId) {
  return hass.callWS({ type: `${DOMAIN}/station`, station_id: stationId });
}

function fmtAmount(value, unit) {
  const n = num(value);
  return n === null ? "-" : `${n.toFixed(2)}${unit ?? ""}`;
}

function valueCell(hass, cell, unit, withTime) {
  if (cell === null || cell === undefined) {
    return `<div class="ca-cell">${badge(hass, null)}</div>`;
  }
  const stamp = withTime && cell.time ? formatTime(hass, cell.time) : "";
  return `<div class="ca-cell">${badge(hass, cell.code ?? null)}<span class="ca-cell-value">${esc(fmtAmount(cell.value, unit))}</span>${stamp ? `<span class="ca-cell-time">${esc(stamp)}</span>` : ""}</div>`;
}

function indicesPanel(hass, d) {
  const tr = (key) => t(hass, key);
  const now = d.now ?? {};
  const pollutants = Array.isArray(d.pollutants) ? d.pollutants : [];
  const dominant = now.dominant
    ? pollutants.find((p) => p.key === now.dominant)?.label ?? now.dominant
    : "";
  const hourlyStamp = now.time ? formatTime(hass, now.time) : "";

  const row = (label, value) =>
    `<div class="ca-row"><span class="ca-label">${esc(label)}</span><span class="ca-value">${value}</span></div>`;

  const hourlyValue = [
    badge(hass, now.code ?? null),
    hourlyStamp ? `<span class="ca-cell-time">${esc(hourlyStamp)}</span>` : "",
    dominant ? `<span class="ca-dominant">${esc(dominant)}</span>` : "",
  ].join("");

  const days = Array.isArray(d.days) ? d.days : [];
  let week = "";
  if (days.length) {
    const cells = days
      .map((day, i) => {
        const name = i === days.length - 1 ? tr("today") : weekdayShort(hass, day?.date);
        return `<div class="ca-day">${badge(hass, day?.code ?? null)}<span class="ca-day-name">${esc(name)}</span></div>`;
      })
      .join("");
    const trendKey = { improved: "trend_improved", worse: "trend_worse", unchanged: "trend_unchanged" }[d.trend];
    week = `<div class="ca-week">${cells}</div>`;
    if (trendKey) week += `<div class="ca-trend">${esc(tr(trendKey))}</div>`;
  }

  const rows = pollutants
    .map(
      (p) => `<tr>
<td class="ca-name-cell">${esc(p.label ?? p.key)}</td>
<td>${valueCell(hass, p.hourly, p.unit, true)}</td>
<td>${valueCell(hass, p.today, p.unit, false)}</td>
<td>${valueCell(hass, p.yesterday, p.unit, false)}</td>
</tr>`,
    )
    .join("");

  return `
${row(tr("hourly_general"), hourlyValue)}
${row(tr("general_today"), badge(hass, d.today ?? null))}
${row(tr("general_yesterday"), badge(hass, d.yesterday ?? null))}
${week}
<div class="ca-table-wrap">
<table class="ca-table">
<thead><tr>
<th>${esc(tr("col_name"))}</th>
<th>${esc(tr("col_hourly"))}</th>
<th>${esc(tr("col_today"))}</th>
<th>${esc(tr("col_yesterday"))}</th>
</tr></thead>
<tbody>${rows}</tbody>
</table>
</div>
<p class="ca-note">${esc(tr("footnote"))}</p>
${d.attribution ? `<p class="ca-attribution">${esc(attributionText(hass, d.attribution))}</p>` : ""}`;
}

function infoPanel(hass, d) {
  const tr = (key) => t(hass, key);
  const lat = num(d.lat);
  const lon = num(d.lon);
  const alt = num(d.alt);
  let coords = "-";
  if (lat !== null && lon !== null) {
    coords = `${esc(tr("info_lat"))}: ${esc(lat)}&nbsp;&nbsp;${esc(tr("info_lon"))}: ${esc(lon)}`;
    if (alt !== null) coords += `&nbsp;&nbsp;${esc(tr("info_alt"))}: ${alt} m`;
  }
  const line = (label, value) => `<tr><th>${esc(label)}</th><td>${value}</td></tr>`;
  return `<table class="ca-info"><tbody>
${line(tr("info_name"), esc(d.name ?? "-"))}
${line(tr("info_code"), esc(d.code ?? "-"))}
${line(tr("info_coords"), coords)}
${line(tr("info_emission"), esc(d.emission ?? "-"))}
${line(tr("info_area"), esc(d.area ?? "-"))}
</tbody></table>`;
}

function seriesKeys(pollutants, series) {
  const has = (key) => Array.isArray(series[key]) && series[key].length > 0;
  const ordered = pollutants.map((p) => p.key).filter(has);
  const extra = Object.keys(series).filter((key) => has(key) && !ordered.includes(key));
  return [...new Set([...ordered, ...extra])];
}

function chartSvg(hass, points, bandRows, unit) {
  const data = points
    .filter((p) => Array.isArray(p) && num(p[0]) !== null && num(p[1]) !== null)
    .map((p) => ({ ms: Number(p[0]), value: Number(p[1]), code: p[2] ?? null }))
    .sort((a, b) => a.ms - b.ms);
  if (!data.length) {
    return `<div class="ca-empty">${esc(t(hass, "no_data"))}</div>`;
  }

  const W = 600;
  const H = 300;
  const L = 44;
  const R = 12;
  const T = 14;
  const B = 28;
  const plotW = W - L - R;
  const plotH = H - T - B;
  const t0 = data[0].ms;
  const t1 = data[data.length - 1].ms;

  const maxValue = Math.max(...data.map((p) => p.value));
  let yTop = maxValue * 1.15;
  const band = bandRows.find((row) => {
    const lo = num(row[0]);
    const hi = num(row[1]);
    return (lo === null || maxValue >= lo) && (hi === null || maxValue < hi);
  });
  if (band) {
    const bandMax = num(band[1]);
    if (bandMax !== null) yTop = Math.max(yTop, bandMax);
  }
  if (!(yTop > 0)) yTop = 1;

  const xOf = (ms) => L + (t1 === t0 ? plotW / 2 : ((ms - t0) / (t1 - t0)) * plotW);
  const yOf = (v) => T + plotH - (Math.min(Math.max(v, 0), yTop) / yTop) * plotH;
  const fmtTick = (v) => String(yTop < 10 ? Math.round(v * 10) / 10 : Math.round(v));

  const bandRects = bandRows
    .map((row) => {
      const lo = Math.max(num(row[0]) ?? 0, 0);
      const hi = Math.min(num(row[1]) ?? yTop, yTop);
      if (!(hi > lo)) return "";
      const top = yOf(hi);
      const height = yOf(lo) - top;
      return `<rect x="${L}" y="${top.toFixed(1)}" width="${plotW}" height="${height.toFixed(1)}" fill="${gradeColor(row[2])}" fill-opacity="0.18"/>`;
    })
    .join("");

  const ticks = [0, 1, 2, 3, 4]
    .map((i) => {
      const v = (yTop * i) / 4;
      const y = yOf(v);
      return `<line class="ca-grid" x1="${L}" x2="${L + plotW}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}"/>
<text x="${L - 6}" y="${(y + 4).toFixed(1)}" text-anchor="end">${esc(fmtTick(v))}</text>`;
    })
    .join("");

  const seen = new Set();
  const dayTicks = [];
  for (const p of data) {
    const parts = bucharestParts(p.ms);
    const key = `${parts.year}-${parts.month}-${parts.day}`;
    if (seen.has(key)) continue;
    seen.add(key);
    dayTicks.push(
      `<text x="${xOf(p.ms).toFixed(1)}" y="${H - 8}" text-anchor="${dayTicks.length ? "middle" : "start"}">${esc(dayLabel(hass, p.ms))}</text>`,
    );
  }

  const line = data.map((p) => `${xOf(p.ms).toFixed(1)},${yOf(p.value).toFixed(1)}`).join(" ");
  const dots = data
    .map((p) => {
      const stamp = formatTime(hass, p.ms);
      const title = `${stamp} · ${fmtAmount(p.value, unit)}`;
      return `<circle cx="${xOf(p.ms).toFixed(1)}" cy="${yOf(p.value).toFixed(1)}" r="2.5" fill="${gradeColor(p.code)}"><title>${esc(title)}</title></circle>`;
    })
    .join("");

  return `<svg class="ca-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(unit)}">
${bandRects}
${ticks}
<line class="ca-axis" x1="${L}" x2="${L}" y1="${T}" y2="${T + plotH}"/>
<line class="ca-axis" x1="${L}" x2="${L + plotW}" y1="${T + plotH}" y2="${T + plotH}"/>
<text x="${L}" y="${T - 4}" text-anchor="start">${esc(unit)}</text>
${dayTicks.join("\n")}
<polyline fill="none" stroke="${NAVY}" stroke-width="1.5" stroke-linejoin="round" points="${line}"/>
${dots}
</svg>`;
}

function chartsPanel(hass, d, state, pollutants, series, bands) {
  const keys = seriesKeys(pollutants, series);
  if (!keys.length) {
    return `<div class="ca-empty">${esc(t(hass, "no_data"))}</div>`;
  }
  if (!keys.includes(state.key)) state.key = keys[0];

  const buttons = keys
    .map((key) => {
      const label = pollutants.find((p) => p.key === key)?.label ?? key;
      return `<button type="button" class="ca-chart-btn${key === state.key ? " active" : ""}" data-key="${esc(key)}">${esc(label)}</button>`;
    })
    .join("");
  const selected = pollutants.find((p) => p.key === state.key) ?? {};
  const svg = chartSvg(
    hass,
    Array.isArray(series[state.key]) ? series[state.key] : [],
    Array.isArray(bands[state.key]) ? bands[state.key] : [],
    selected.unit ?? "",
  );
  return `<div class="ca-charts"><div class="ca-chart-buttons">${buttons}</div><div class="ca-chart">${svg}</div></div>`;
}

function renderBody(hass, d, state) {
  const tr = (key) => t(hass, key);
  const pollutants = Array.isArray(d.pollutants) ? d.pollutants : [];
  const series = d.series && typeof d.series === "object" ? d.series : {};
  const bands = d.bands && typeof d.bands === "object" ? d.bands : {};

  const meta = [d.emission, d.area].filter(Boolean).map(esc).join(" · ");
  const nameLine = d.name && d.name !== d.code ? `<div class="ca-name">${esc(d.name)}</div>` : "";
  const header = `<div class="ca-header"><div><div class="ca-code">${esc(d.code ?? d.name ?? "")}</div>${nameLine}</div>${meta ? `<div class="ca-meta">${meta}</div>` : ""}</div>`;

  const tabs = [
    ["indices", "tab_indices"],
    ["info", "tab_info"],
    ["charts", "tab_charts"],
  ]
    .map(
      ([id, key]) =>
        `<button type="button" role="tab" class="ca-tab${state.tab === id ? " active" : ""}" aria-selected="${state.tab === id}" data-tab="${id}">${esc(tr(key))}</button>`,
    )
    .join("");

  let panel;
  if (state.tab === "info") {
    panel = infoPanel(hass, d);
  } else if (state.tab === "charts") {
    panel = chartsPanel(hass, d, state, pollutants, series, bands);
  } else {
    panel = indicesPanel(hass, d);
  }

  return `${header}<div class="ca-tabs" role="tablist">${tabs}</div><div class="ca-panel">${panel}</div>`;
}

export function renderStation(container, hass, details) {
  const d = details ?? {};
  const state = { tab: "indices", key: null };

  for (const node of [...container.childNodes]) {
    if (node.nodeName !== "STYLE") node.remove();
  }
  const root = document.createElement("div");
  root.className = "ca-root";
  container.append(root);

  const draw = () => {
    root.innerHTML = renderBody(hass, d, state);
  };

  container.onclick = (event) => {
    const el = event.target?.closest?.("[data-tab],[data-key]");
    if (!el || !container.contains(el)) return;
    if (el.dataset.tab) state.tab = el.dataset.tab;
    if (el.dataset.key) state.key = el.dataset.key;
    draw();
  };

  draw();
}

export function markerLabel(station) {
  return String(station?.code || station?.name || "?");
}

export function markerWidth(label) {
  return Math.max(24, Math.round(label.length * 7 + 10));
}

