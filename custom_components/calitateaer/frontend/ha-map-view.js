
const TILE = 256;
const LOAD_TIMEOUT_MS = 15000;
const CLICK_SLOP_PX = 6;

const mercX = (lon) => (lon + 180) / 360;
const mercY = (lat) => {
  const s = Math.sin((lat * Math.PI) / 180);
  return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
};
const latFromMercY = (y) => (Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180) / Math.PI;

export const MAP_VIEW_CSS = `
.hmv { position: relative; overflow: hidden; }
.hmv-map { position: absolute; inset: 0; display: block; width: 100%; height: 100%; }
.hmv-overlay { position: absolute; inset: 0; pointer-events: none; overflow: hidden; z-index: 1; }
.hmv-mk { position: absolute; left: 0; top: 0; will-change: transform; }
.hmv-msg {
  position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  padding: 16px; text-align: center; color: var(--secondary-text-color, #727272);
}
`;

let loading = null;

export function loadHaMap() {
  if (customElements.get("ha-map")) return Promise.resolve(true);
  if (!loading) {
    loading = (async () => {
      try {
        const helpers = await window.loadCardHelpers?.();

        await helpers?.createCardElement({ type: "map", entities: [] });
      } catch (err) {
        console.warn("CalitateAer: could not load the Home Assistant map", err);
      }
      const timeout = new Promise((resolve) => setTimeout(() => resolve(false), LOAD_TIMEOUT_MS));
      return Promise.race([customElements.whenDefined("ha-map").then(() => true), timeout]);
    })();
  }
  return loading;
}

export class HaMapView {
  constructor(container, { unavailableText = "Map unavailable", themeMode = "light" } = {}) {

    this._themeMode = themeMode;
    this._box = container;
    this._box.classList.add("hmv");
    this._overlay = document.createElement("div");
    this._overlay.className = "hmv-overlay";
    this._box.append(this._overlay);
    this._map = null;
    this._hass = null;
    this._markers = new Set();
    this._raf = 0;
    this._rev = 0;
    this._last = "";
    this._pendingView = null;
    this._down = null;

    this._box.addEventListener("pointerdown", (e) => (this._down = [e.clientX, e.clientY]), true);
    this._box.addEventListener("click", (e) => this._onClick(e), true);
    this._box.addEventListener("pointermove", (e) => this._onHover(e));

    loadHaMap().then((ok) => {
      if (ok) this._mount();
      else this._showMessage(unavailableText);
    });
  }

  setHass(hass) {
    this._hass = hass;
    if (this._map) this._map.hass = hass;
  }

  group() {
    const own = new Set();
    return {
      clear: () => {
        for (const mk of own) {
          mk.el.remove();
          this._markers.delete(mk);
        }
        own.clear();
        this._rev++;
      },
      add: ({ lat, lon, html, z = 0, title = "", onClick = null }) => {
        const el = document.createElement("div");
        el.className = "hmv-mk";
        el.innerHTML = html;
        el.style.zIndex = String(z);
        const mk = { el, lat, lon, z, title, onClick };
        own.add(mk);
        this._markers.add(mk);
        this._overlay.append(el);
        this._rev++;
        return {
          update: (changes) => {
            if (changes.html != null) el.innerHTML = changes.html;
            if (changes.z != null) {
              mk.z = changes.z;
              el.style.zIndex = String(changes.z);
            }
          },
        };
      },
    };
  }

  fitBounds([[south, west], [north, east]], pad = 12) {
    this._whenSized(() => {
      const w = this._box.clientWidth - 2 * pad;
      const h = this._box.clientHeight - 2 * pad;
      const dx = (mercX(east) - mercX(west)) * TILE;
      const dy = (mercY(south) - mercY(north)) * TILE;
      const zoom = Math.log2(Math.min(w / dx, h / dy));
      const center = [latFromMercY((mercY(south) + mercY(north)) / 2), (west + east) / 2];
      this._map.setView(center, Math.round(zoom * 4) / 4);
    });
  }

  setView(latlng, zoom) {
    this._whenSized(() => this._map.setView(latlng, zoom));
  }

  invalidateSize() {
    this._rev++;
  }

  start() {
    if (this._raf || !this._map) return;
    const tick = () => {
      this._raf = 0;
      if (!this._box.isConnected || !this._map) return;
      this._layout();
      this._raf = requestAnimationFrame(tick);
    };
    this._raf = requestAnimationFrame(tick);
  }

  stop() {
    if (this._raf) cancelAnimationFrame(this._raf);
    this._raf = 0;
  }

  _mount() {
    const map = document.createElement("ha-map");
    map.className = "hmv-map";
    map.autoFit = false;
    map.fitZones = false;
    map.interactiveZones = false;
    map.entities = [];
    map.themeMode = this._themeMode;
    if (this._hass) map.hass = this._hass;
    this._box.insertBefore(map, this._overlay);
    this._map = map;
    const pending = this._pendingView;
    this._pendingView = null;
    if (pending) this._whenSized(pending);
    this.start();
  }

  _whenSized(run) {
    if (!this._map || !this._box.clientWidth || !this._box.clientHeight) {
      this._pendingView = run;
      if (this._map) requestAnimationFrame(() => this._pendingView && this._whenSized(this._pendingView));
      return;
    }
    this._pendingView = null;
    run();
  }

  _showMessage(text) {
    const msg = document.createElement("div");
    msg.className = "hmv-msg";
    msg.textContent = text;
    this._box.append(msg);
  }

  _layout() {
    const view = this._map.getView?.();
    if (!view?.center) return;
    const w = this._box.clientWidth;
    const h = this._box.clientHeight;
    const key = `${view.center[0]},${view.center[1]},${view.zoom},${w},${h},${this._rev}`;
    if (key === this._last) return;
    this._last = key;
    const size = TILE * 2 ** view.zoom;
    const cx = mercX(view.center[1]) * size;
    const cy = mercY(view.center[0]) * size;
    for (const mk of this._markers) {
      const x = mercX(mk.lon) * size - cx + w / 2;
      const y = mercY(mk.lat) * size - cy + h / 2;
      const inside = x > -80 && x < w + 80 && y > -40 && y < h + 40;
      mk.el.style.display = inside ? "" : "none";
      if (inside) mk.el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -50%)`;
    }
  }

  _hit(e) {
    let best = null;
    for (const mk of this._markers) {
      if (!mk.onClick || mk.el.style.display === "none") continue;
      const r = (mk.el.firstElementChild ?? mk.el).getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) continue;
      if (!best || mk.z >= best.z) best = mk;
    }
    return best;
  }

  _onClick(e) {
    const down = this._down;
    this._down = null;
    if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > CLICK_SLOP_PX) return;
    const hit = this._hit(e);
    if (hit) hit.onClick();
  }

  _onHover(e) {
    if (this._hoverRaf) return;
    this._hoverRaf = requestAnimationFrame(() => {
      this._hoverRaf = 0;
      const hit = this._hit(e);
      this._box.style.cursor = hit ? "pointer" : "";
      this._box.title = hit?.title ?? "";
    });
  }
}
