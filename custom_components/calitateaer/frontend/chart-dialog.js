import { gradeColor, gradeLabel, lang, textColor } from "./station-popup.js";

const TAG = "calitateaer-chart-dialog";
const TZ = "Europe/Bucharest";
const SVG_NS = "http://www.w3.org/2000/svg";
const VB_W = 720;
const VB_H = 260;
const PAD = { l: 34, r: 10, t: 10, b: 28 };
const PW = VB_W - PAD.l - PAD.r;
const PH = VB_H - PAD.t - PAD.b;
const HOUR = 3600000;
const SCORE_MIN = 1;
const SCORE_MAX = 7;

const STR = {
  en: {
    subtitle: "Air quality score",
    h24: "24 hours",
    h7: "7 days",
    loading: "Loading...",
    error: "Could not load data",
    noData: "No data for this period",
    avg: "Average",
    min: "Lowest",
    max: "Highest",
    close: "Close",
  },
  ro: {
    subtitle: "Scorul calității aerului",
    h24: "24 de ore",
    h7: "7 zile",
    loading: "Se încarcă...",
    error: "Datele nu au putut fi încărcate",
    noData: "Nu există date pentru această perioadă",
    avg: "Media",
    min: "Minim",
    max: "Maxim",
    close: "Închide",
  },
};

const CSS = `
:host { position: fixed; inset: 0; z-index: 1000; display: block; font-family: var(--paper-font-body1_-_font-family, inherit); }
[hidden] { display: none !important; }
.backdrop { position: absolute; inset: 0; background: rgba(0, 0, 0, 0.5); display: flex; align-items: center; justify-content: center; box-sizing: border-box; }
.panel { position: relative; box-sizing: border-box; width: min(760px, 94vw); max-height: 90vh; overflow: auto; padding: 16px; border-radius: 12px; background: linear-gradient(var(--card-background-color, #fff), var(--card-background-color, #fff)), var(--primary-background-color, #fff); color: var(--primary-text-color, #212121); box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4); }
h2 { margin: 0; font-size: 16px; font-weight: 500; padding-right: 36px; }
.sub { margin-top: 2px; font-size: 12px; color: var(--secondary-text-color, #727272); }
.close { position: absolute; top: 8px; right: 10px; border: 0; background: none; color: inherit; font: inherit; font-size: 24px; line-height: 1; padding: 4px 8px; cursor: pointer; }
.ranges { display: flex; gap: 8px; margin: 14px 0 10px; }
.ranges button { border: 1px solid var(--divider-color, #ddd); background: transparent; color: inherit; border-radius: 16px; padding: 4px 12px; font: inherit; font-size: 13px; cursor: pointer; }
.ranges button.active { background: var(--primary-color, #03a9f4); border-color: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
.status { padding: 48px 0; text-align: center; font-size: 14px; color: var(--secondary-text-color, #727272); }
.chart-wrap { position: relative; width: 100%; }
svg { display: block; width: 100%; height: auto; touch-action: pan-y; }
.tip { position: absolute; pointer-events: none; padding: 6px 8px; border-radius: 6px; font-size: 12px; line-height: 1.4; white-space: nowrap; background: var(--primary-background-color, #fff); color: var(--primary-text-color, #212121); border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4)); box-shadow: 0 2px 6px rgba(0, 0, 0, 0.3); }
.tip .chip { display: inline-block; padding: 1px 6px; margin-left: 4px; border-radius: 8px; }
.summary { margin-top: 8px; text-align: center; font-size: 13px; color: var(--secondary-text-color, #727272); }
`;

const esc = (s) =>
  String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const finiteOrNull = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);

const svgEl = (name, attrs = {}) => {
  const n = document.createElementNS(SVG_NS, name);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  return n;
};

const svgText = (x, y, str, attrs = {}) => {
  const n = svgEl("text", { x, y, ...attrs });
  n.textContent = str;
  return n;
};

const SECONDARY = "fill:var(--secondary-text-color,#727272)";

let current = null;

class ChartDialog extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._title = "";
    this._load = null;
    this._strings = STR.en;
    this._loc = "en-GB";
    this._reqId = 0;
    this._chart = null;
    this._closed = false;
    this._downOnBackdrop = false;
    this._onKey = (e) => {
      if (e.key === "Escape") this.close();
    };
  }

  configure(hass, title, load) {
    this._hass = hass;
    const l = lang(hass);
    this._strings = STR[l];
    this._loc = l === "ro" ? "ro-RO" : "en-GB";
    this._title = title;
    this._load = load;
    this._build();
    document.addEventListener("keydown", this._onKey);
    this._select(168);
  }

  close() {
    if (this._closed) return;
    this._closed = true;
    this._reqId++;
    document.removeEventListener("keydown", this._onKey);
    this.remove();
    if (current === this) current = null;
  }

  _build() {
    const s = this._strings;
    const root = this.shadowRoot;
    root.innerHTML = `
<style>${CSS}</style>
<div class="backdrop">
  <div class="panel" role="dialog" aria-modal="true" aria-label="${esc(this._title)}">
    <button class="close" type="button" aria-label="${esc(s.close)}">&times;</button>
    <header>
      <h2>${esc(this._title)}</h2>
      <div class="sub">${esc(s.subtitle)}</div>
    </header>
    <div class="ranges">
      <button type="button" data-h="24">${esc(s.h24)}</button>
      <button type="button" data-h="168">${esc(s.h7)}</button>
    </div>
    <div class="status" hidden></div>
    <div class="chart-wrap">
      <svg viewBox="0 0 ${VB_W} ${VB_H}" preserveAspectRatio="xMidYMid meet"></svg>
      <div class="tip" hidden></div>
    </div>
    <div class="summary"></div>
  </div>
</div>`;
    this._backdrop = root.querySelector(".backdrop");
    this._status = root.querySelector(".status");
    this._wrap = root.querySelector(".chart-wrap");
    this._svg = root.querySelector("svg");
    this._tip = root.querySelector(".tip");
    this._summary = root.querySelector(".summary");
    this._rangeBtns = [...root.querySelectorAll(".ranges button")];

    this._backdrop.addEventListener("pointerdown", (e) => {
      this._downOnBackdrop = e.target === this._backdrop;
    });
    this._backdrop.addEventListener("click", (e) => {
      if (this._downOnBackdrop && e.target === this._backdrop) this.close();
    });
    root.querySelector(".close").addEventListener("click", () => this.close());
    this._rangeBtns.forEach((b) =>
      b.addEventListener("click", () => this._select(Number(b.dataset.h)))
    );
    this._svg.addEventListener("pointermove", (e) => this._onMove(e));
    this._svg.addEventListener("pointerleave", () => this._hideHover());
  }

  async _select(hours) {
    this._rangeBtns.forEach((b) => {
      const on = Number(b.dataset.h) === hours;
      b.setAttribute("aria-pressed", String(on));
      b.classList.toggle("active", on);
    });
    const id = ++this._reqId;
    this._hideHover();
    this._setStatus(this._strings.loading);

    let res;
    try {
      res = await this._load(hours);
    } catch (err) {
      if (id === this._reqId && !this._closed) this._setStatus(this._strings.error);
      return;
    }
    if (id !== this._reqId || this._closed) return;
    const raw = Array.isArray(res?.points) ? res.points : [];
    this._showChart(raw, hours);
  }

  _setStatus(text) {
    this._chart = null;
    this._status.textContent = text;
    this._status.hidden = false;
    this._wrap.hidden = true;
    this._summary.textContent = "";
  }

  _showChart(raw, hours) {
    const s = this._strings;
    const pts = raw
      .map((p) => ({
        ts: Date.parse(p?.t),
        score: finiteOrNull(p?.score),
        grade: p?.grade ?? null,
        dominant: p?.dominant ?? null,
      }))
      .filter((p) => Number.isFinite(p.ts));

    this._status.hidden = true;
    this._wrap.hidden = false;

    const t0 = pts.length ? Math.min(...pts.map((p) => p.ts)) : 0;
    const t1 = pts.length ? Math.max(...pts.map((p) => p.ts)) : 0;
    const span = t1 - t0;
    const xOf = (ts) => PAD.l + (span > 0 ? (ts - t0) / span : 0.5) * PW;
    const yOf = (sc) => PAD.t + ((SCORE_MAX - sc) / (SCORE_MAX - SCORE_MIN)) * PH;

    const svg = this._svg;
    svg.replaceChildren();

    for (let g = 1; g <= 6; g++) {
      svg.append(
        svgEl("rect", {
          x: PAD.l,
          y: yOf(g + 1),
          width: PW,
          height: PH / 6,
          fill: gradeColor(g),
          "fill-opacity": 0.18,
        }),
        svgText(8, yOf(g + 0.5) + 4, String(g), { style: `font-size:11px;${SECONDARY}` })
      );
    }

    const dayFmt = new Intl.DateTimeFormat(this._loc, { weekday: "short", timeZone: TZ });
    const hourFmt = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hourCycle: "h23", timeZone: TZ });
    const minFmt = new Intl.DateTimeFormat("en-GB", { minute: "2-digit", timeZone: TZ });
    const fmtTime = (ts) => `${dayFmt.format(ts)} ${hourFmt.format(ts)}:${minFmt.format(ts).padStart(2, "0")}`;

    if (pts.length) {
      for (let ts = Math.ceil(t0 / HOUR) * HOUR; ts <= t1; ts += HOUR) {
        const hh = hourFmt.format(ts);
        if (hours === 168) {
          if (hh !== "00") continue;
          const x = xOf(ts);
          svg.append(
            svgEl("line", {
              x1: x,
              x2: x,
              y1: PAD.t,
              y2: PAD.t + PH,
              style: "stroke:var(--divider-color,#e0e0e0)",
              "stroke-opacity": 0.6,
            }),
            svgText(x, VB_H - 8, dayFmt.format(ts), { "text-anchor": "middle", style: `font-size:11px;${SECONDARY}` })
          );
        } else if (Number(hh) % 3 === 0) {
          svg.append(
            svgText(xOf(ts), VB_H - 8, `${hh}:00`, { "text-anchor": "middle", style: `font-size:11px;${SECONDARY}` })
          );
        }
      }
    }

    let d = "";
    let open = false;
    for (const p of pts) {
      if (p.score === null) {
        open = false;
        continue;
      }
      const sc = clamp(p.score, SCORE_MIN, SCORE_MAX);
      d += `${open ? "L" : "M"}${xOf(p.ts).toFixed(1)},${yOf(sc).toFixed(1)}`;
      open = true;
    }
    if (d) {
      svg.append(svgEl("path", { d, fill: "none", "stroke-width": 2, style: "stroke:var(--primary-text-color,#212121)" }));
    }

    if (hours === 24) {
      for (const p of pts) {
        if (p.score === null) continue;
        const sc = clamp(p.score, SCORE_MIN, SCORE_MAX);
        svg.append(svgEl("circle", { cx: xOf(p.ts), cy: yOf(sc), r: 3, fill: gradeColor(p.grade) }));
      }
    }

    const guide = svgEl("line", {
      y1: PAD.t,
      y2: PAD.t + PH,
      style: "stroke:var(--secondary-text-color,#727272)",
      "stroke-width": 1,
      display: "none",
    });
    const dot = svgEl("circle", { r: 4.5, stroke: "#fff", "stroke-width": 1.5, display: "none" });
    svg.append(guide, dot);

    this._chart = { pts, xOf, yOf, fmtTime, guide, dot };

    const vals = pts.map((p) => p.score).filter((v) => v !== null);
    if (vals.length) {
      const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
      const lo = Math.min(...vals);
      const hi = Math.max(...vals);
      this._summary.textContent = `${s.avg} ${avg.toFixed(1)} · ${s.min} ${lo.toFixed(1)} · ${s.max} ${hi.toFixed(1)}`;
    } else {
      this._summary.textContent = s.noData;
    }
  }

  _hideHover() {
    this._tip.hidden = true;
    if (!this._chart) return;
    this._chart.guide.setAttribute("display", "none");
    this._chart.dot.setAttribute("display", "none");
  }

  _onMove(e) {
    const c = this._chart;
    if (!c) return;
    const cands = c.pts.filter((p) => p.score !== null);
    const rect = this._svg.getBoundingClientRect();
    if (!cands.length || !rect.width) return this._hideHover();

    const vx = (e.clientX - rect.left) * (VB_W / rect.width);
    let best = cands[0];
    let bestD = Infinity;
    for (const p of cands) {
      const dd = Math.abs(c.xOf(p.ts) - vx);
      if (dd < bestD) {
        bestD = dd;
        best = p;
      }
    }

    const sc = clamp(best.score, SCORE_MIN, SCORE_MAX);
    const x = c.xOf(best.ts);
    const y = c.yOf(sc);
    c.guide.setAttribute("x1", x);
    c.guide.setAttribute("x2", x);
    c.guide.removeAttribute("display");
    c.dot.setAttribute("cx", x);
    c.dot.setAttribute("cy", y);
    c.dot.setAttribute("fill", gradeColor(best.grade));
    c.dot.removeAttribute("display");
    this._showTip(best, x, y, rect);
  }

  _showTip(p, x, y, svgRect) {
    const tip = this._tip;
    tip.replaceChildren();

    const when = document.createElement("div");
    when.textContent = this._chart.fmtTime(p.ts);

    const row = document.createElement("div");
    const score = document.createElement("span");
    score.textContent = p.score.toFixed(1);
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = gradeLabel(this._hass, p.grade);
    chip.style.background = gradeColor(p.grade);
    chip.style.color = textColor(p.grade);
    row.append(score, chip);
    tip.append(when, row);

    if (p.dominant) {
      const dom = document.createElement("div");
      dom.textContent = String(p.dominant);
      tip.append(dom);
    }
    tip.hidden = false;

    const wrapRect = this._wrap.getBoundingClientRect();
    const sx = svgRect.left - wrapRect.left + x * (svgRect.width / VB_W);
    const sy = svgRect.top - wrapRect.top + y * (svgRect.height / VB_H);
    const tw = tip.offsetWidth;
    const th = tip.offsetHeight;
    const ww = this._wrap.clientWidth;
    const wh = this._wrap.clientHeight;

    let left = sx + 12;
    if (left + tw > ww) left = sx - tw - 12;
    left = clamp(left, 0, Math.max(0, ww - tw));
    let top = sy - th - 10;
    if (top < 0) top = sy + 12;
    top = clamp(top, 0, Math.max(0, wh - th));

    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }
}

if (!customElements.get(TAG)) customElements.define(TAG, ChartDialog);

export function openChart(hass, { title, load }) {
  if (current) current.close();
  const dlg = document.createElement(TAG);
  dlg.configure(hass, title, load);
  document.body.appendChild(dlg);
  current = dlg;
}
