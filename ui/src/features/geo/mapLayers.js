/**
 * @module   features/geo/mapLayers
 * @layer    ui
 * @stability stable
 *
 * Leaflet layer builders for the alignment map: the road line, chainage ticks whose spacing follows the zoom
 * level, and severity pins with simple grid clustering. No React here; the component owns state and calls these.
 * All colours come from CSS classes that use design tokens.
 */
import { SEVERITIES, sevSvg, esc } from "../charts/severity";
import { formatChainage, pointAt, tickStep } from "./chainage";

/** Draw casing + design lines + centre line. @returns {any} Leaflet layer group. */
export function drawAlignment(L, map, D) {
  const g = L.layerGroup().addTo(map);
  const line = D.alignment.map(a => [a[0], a[1]]);
  L.polyline(line, { className: "aln-casing", weight: 8, interactive: false }).addTo(g);
  (D.lines || []).forEach(l => L.polyline(l, { className: "aln-design", weight: 1.5, interactive: false }).addTo(g));
  L.polyline(line, { className: "aln-line", weight: 4, interactive: false }).addTo(g);
  return g;
}

/**
 * Chainage ticks that thin out or densify with the zoom (labels never closer than ~96 px).
 * @returns {{update: () => void, remove: () => void}}
 */
export function createTicks(L, map, stations) {
  const g = L.layerGroup().addTo(map);
  const update = () => {
    g.clearLayers();
    const first = stations[0][2], last = stations[stations.length - 1][2];
    const step = tickStep(map.getZoom(), stations[0][0]);
    for (let ch = Math.ceil(first / step) * step; ch <= last; ch += step) {
      const p = pointAt(stations, ch);
      if (!p) continue;
      L.marker([p.lat, p.lon], {
        interactive: false, keyboard: false,
        icon: L.divIcon({ className: "tick-icon", html: `<span class="tick-dot"></span><span class="tick-label tnum">${formatChainage(ch)}</span>`, iconSize: [0, 0] }),
      }).addTo(g);
    }
  };
  map.on("zoomend", update);
  update();
  return { update, remove: () => { map.off("zoomend", update); g.remove(); } };
}

const worstOf = items => SEVERITIES.find(s => items.some(p => p.sev === s)) || "Advisory";
const pinLabel = p => `<b>${esc(p.sev)}</b> &middot; chainage ${esc(p.ch)}<br>${esc(p.title)}<br><span class="tip-hint">Click to open the observation</span>`;

/**
 * Severity pins with pixel-grid clustering. Re-clusters on zoom/pan. A pin is a shape+glyph marker, so severity
 * is readable without colour; clusters show the worst severity and the count.
 * @param {any} L Leaflet. @param {any} map Map instance.
 * @param {Array<object>} pins `/alignment` pins. @param {{onOpen:(id:string)=>void, cell?:number}} opts
 * @returns {{setVisible:(on:Record<string,boolean>)=>void, highlight:(id:string|null)=>void, remove:()=>void}}
 */
export function createPins(L, map, pins, { onOpen, cell = 92 }) {
  const g = L.layerGroup().addTo(map);
  let visible = Object.fromEntries(SEVERITIES.map(s => [s, true]));
  let highlighted = null;

  const MIN_GAP = 60;
  const centroid = items => {
    const pts = items.map(p => map.latLngToContainerPoint([p.lat, p.lon]));
    return { x: pts.reduce((a, q) => a + q.x, 0) / pts.length, y: pts.reduce((a, q) => a + q.y, 0) / pts.length };
  };

  const render = () => {
    g.clearLayers();
    const cells = new Map();
    pins.filter(p => visible[p.sev]).forEach(p => {
      const pt = map.latLngToContainerPoint([p.lat, p.lon]);
      const key = `${Math.floor(pt.x / cell)}:${Math.floor(pt.y / cell)}`;
      (cells.get(key) || cells.set(key, []).get(key)).push(p);
    });
    // Merge groups whose markers would overlap (neighbouring grid cells can still touch), so every marker keeps
    // a clear 24 px target for pointer and touch users.
    const groups = [...cells.values()].map(items => ({ items, pt: centroid(items) }));
    for (let merged = true; merged;) {
      merged = false;
      for (let i = 0; i < groups.length && !merged; i++) {
        for (let j = i + 1; j < groups.length; j++) {
          if (Math.hypot(groups[i].pt.x - groups[j].pt.x, groups[i].pt.y - groups[j].pt.y) < MIN_GAP) {
            groups[i].items = groups[i].items.concat(groups[j].items); groups[i].pt = centroid(groups[i].items);
            groups.splice(j, 1); merged = true; break;
          }
        }
      }
    }
    groups.forEach(({ items }) => (items.length === 1 ? single(items[0]) : cluster(items)));
  };

  /** Leaflet ignores `alt` for div icons: give the marker element its accessible name directly. */
  const nameMarker = (m, label) => { const el = m.getElement(); if (el) { el.setAttribute("aria-label", label); el.setAttribute("role", "button"); } };

  const single = p => {
    const cls = `pin-icon${p.id === highlighted ? " is-hot" : ""}`;
    const m = L.marker([p.lat, p.lon], {
      zIndexOffset: 1000, alt: `${p.sev} observation at chainage ${p.ch}: ${p.title}`, title: "", riseOnHover: true,
      icon: L.divIcon({ className: cls, html: sevSvg(p.sev, 30), iconSize: [30, 30], iconAnchor: [15, 15] }),
    }).addTo(g);
    nameMarker(m, `${p.sev} observation ${p.id} at chainage ${p.ch}: ${p.title}`);
    m.bindTooltip(pinLabel(p), { direction: "top", offset: [0, -14], className: "pin-tip" });
    m.on("click", () => onOpen(p.id));
  };

  const cluster = items => {
    const lat = items.reduce((a, p) => a + p.lat, 0) / items.length;
    const lon = items.reduce((a, p) => a + p.lon, 0) / items.length;
    const sev = worstOf(items);
    const m = L.marker([lat, lon], {
      zIndexOffset: 1000, alt: `${items.length} observations, worst ${sev}. Activate to zoom in.`,
      icon: L.divIcon({ className: `pin-icon cluster cl-${sev.toLowerCase()}`, html: `${sevSvg(sev, 40, false)}<b class="cluster-n tnum">${items.length}</b>`, iconSize: [40, 40], iconAnchor: [20, 20] }),
    }).addTo(g);
    nameMarker(m, `${items.length} observations, worst ${sev}. Activate to zoom in.`);
    m.bindTooltip(`<b>${items.length} observations</b> (worst: ${esc(sev)})<br><span class="tip-hint">Click to zoom in</span>`, { direction: "top", offset: [0, -18], className: "pin-tip" });
    m.on("click", () => map.fitBounds(L.latLngBounds(items.map(p => [p.lat, p.lon])).pad(0.4), { maxZoom: 18 }));
  };

  map.on("zoomend moveend resize", render);
  render();
  return {
    setVisible: v => { visible = { ...v }; render(); },
    highlight: id => { highlighted = id; render(); },
    remove: () => { map.off("zoomend moveend resize", render); g.remove(); },
  };
}
