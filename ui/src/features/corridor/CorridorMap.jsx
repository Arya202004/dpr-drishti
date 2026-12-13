/**
 * @module   features/corridor/CorridorMap
 * @layer    ui
 * @stability stable
 *
 * Corridor Map (COPY_DECK B7.2, VIZ_SPEC 6). Loaded as its own chunk; Leaflet itself (src/vendor/leaflet, copied to
 * dist/vendor) is added by a script tag the first time a map mounts, so no other screen pays for it.
 *
 * Draws the design chainage axis (sampled every 50 m along the KMZ centreline on the server), kilometre labels,
 * structures (glyph by class + agreement colour, 24 px targets) and observations at the placement the server computed
 * (`o.chainage`; each listed under the map with the SourceRef that states it). Markers closer
 * than 24 px are grouped into a numbered cluster below zoom 16 (click zooms in); from zoom 16 each member of a close
 * group is drawn apart on a short leader line to its true position, so neighbouring structures (culverts 30 m apart)
 * are never merged or stacked. Positions are derived from design chainage and never presented as surveyed (MAP-06).
 *
 * Props: {data, ix, observations, rid, sel, ch, lens, all, height, onSelect(s)}
 * Mounted only when the Map view opens (Corridor.jsx), so neither this chunk nor Leaflet loads with the Line Diagram.
 * Selection changes fly the map to the structure (duration within the 240 ms motion rule; none under reduced motion).
 * Tiles: Street (OSM, the default: plain base, no imagery request on open) or Satellite (Esri), the CSP-allowed
 * hosts; failures leave a neutral background and a note. The "Differences only" filter follows the role lens and is
 * reset when the lens changes (B3).
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { GradeMark, Link, Segmented } from "../../app/components";
import { chainage } from "../../app/format";
import { gradeOf } from "../../app/grades";
import { t } from "../../app/i18n";
import { DUR, reducedMotion } from "../../app/motion";
import { navigate } from "../../app/router";
import StructureCard from "./StructureCard";
import { PlacedRef, RefLink } from "./parts";
import { SYMBOL, kind, placedSpan } from "./model";

const TILES = {
  street: { label: "MAP-02s", url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", attr: "&copy; OpenStreetMap contributors", max: 19 },
  sat: { label: "MAP-02i", url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", attr: "Imagery &copy; Esri", max: 19 },
};
const SPREAD_ZOOM = 16;
const CELL = 24;

let leafletPending = null;
/** Load the vendored Leaflet once (script + stylesheet); resolves to window.L. */
function loadLeaflet() {
  if (window.L) return Promise.resolve(window.L);
  if (leafletPending) return leafletPending;
  leafletPending = new Promise((resolve, reject) => {
    if (!document.querySelector("link[data-leaflet]")) {
      const css = document.createElement("link");
      css.rel = "stylesheet";
      css.href = "/vendor/leaflet/leaflet.css";
      css.dataset.leaflet = "1";
      document.head.appendChild(css);
    }
    const s = document.createElement("script");
    s.src = "/vendor/leaflet/leaflet.js";
    s.onload = () => resolve(window.L);
    s.onerror = () => { leafletPending = null; reject(new Error(t("MAP-23"))); };
    document.head.appendChild(s);
  });
  return leafletPending;
}

/** Point on the axis at design chainage m (linear between the 50 m samples). */
function pointAt(axis, m) {
  const pts = axis.points;
  if (m == null || m < pts[0][0] || m > pts[pts.length - 1][0]) return null;
  let lo = 0, hi = pts.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (pts[mid][0] <= m) lo = mid; else hi = mid; }
  const a = pts[lo], b = pts[hi];
  const f = (m - a[0]) / ((b[0] - a[0]) || 1);
  return [a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])];
}

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

/** Marker HTML of a structure: class shape, agreement class and symbol. */
function structureHtml(s, selected) {
  const k = kind(s.st);
  const shape = s.lane === 0 ? '<rect x="5" y="9" width="14" height="6"/>'
    : s.lane === 1 ? '<path d="M5 17V11A7 6 0 0 1 19 11V17" fill="none" stroke-width="2.4"/>'
      : '<rect x="8" y="8" width="8" height="8"/>';
  const sym = k === "ok" ? "" : `<span class="cm-sym cm-sym--${k}">${esc(SYMBOL[s.st] || "")}</span>`;
  return `<span class="cm-m cm-m--${k}${selected ? " is-selected" : ""}"><svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">${shape}</svg>${sym}</span>`;
}
/** Marker HTML of an observation: its grade shape (the shapes of app/components/Icon). */
function obsHtml(o) {
  const g = gradeOf(o);
  const shape = g === "Critical" ? '<path d="M12 5 19 12 12 19 5 12Z"/>' : g === "Major" ? '<path d="M12 5 19 18H5Z"/>' : g === "Minor" ? '<circle cx="12" cy="12" r="6"/>' : '<rect x="5" y="10" width="14" height="4"/>';
  return `<span class="cm-o cm-o--${g.toLowerCase()}"><svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">${shape}</svg></span>`;
}

/**
 * The Corridor Map (Leaflet, loaded on first mount).
 * @param {{data: object, ix: object, observations: object[], rid: string, sel?: string, ch?: number, lens?: object,
 *          all?: boolean, height?: number, onSelect: Function}} props
 * @returns {JSX.Element}
 */
export default function CorridorMap({ data, ix, observations = [], rid, sel, ch, lens, all, height = 440, onSelect }) {
  const el = useRef(null);
  const live = useRef({});
  const [ready, setReady] = useState(false);
  const [err, setErr] = useState("");
  const [tile, setTile] = useState("street");
  const [tileNote, setTileNote] = useState(false);
  const [layers, setLayers] = useState({ structures: true, observations: true, sheets: false });
  const [diffOnly, setDiffOnly] = useState(Boolean(lens?.diff_only) && !all);
  const lensKey = `${lens ? lens.id : ""}|${all ? 1 : 0}`;
  useEffect(() => { setDiffOnly(Boolean(lens?.diff_only) && !all); }, [lensKey]); // eslint-disable-line react-hooks/exhaustive-deps
  const [hover, setHover] = useState(null);
  const [showUnplaced, setShowUnplaced] = useState(false);
  const axis = data.axis;
  const keep = all || !lens ? null : { s: lens.structures && new Set(lens.structures), o: lens.observations && new Set(lens.observations) };

  const items = useMemo(() => {
    if (!axis) return [];
    const out = [];
    if (layers.structures) {
      data.structures.forEach(s => {
        if (!s.geo || (diffOnly && kind(s.st) !== "diff" && s.id !== sel) || (keep?.s && !keep.s.has(s.id))) return;
        out.push({ id: s.id, type: "s", s, ll: [s.geo[0], s.geo[1]], m: s.m });
      });
    }
    if (layers.observations) {
      observations.forEach(o => {
        const span = placedSpan(o);
        const ll = span && pointAt(axis, span[0]);
        if (ll && (!keep?.o || keep.o.has(o.id))) out.push({ id: `o:${o.id}`, type: "o", o, ll, m: span[0] });
      });
    }
    return out;
  }, [data, observations, axis, layers, diffOnly, sel, keep?.s, keep?.o]); // eslint-disable-line react-hooks/exhaustive-deps

  // create the map once
  useEffect(() => {
    if (!axis || !el.current) return undefined;
    let dead = false;
    loadLeaflet().then(L => {
      if (dead || !el.current) return;
      const reduce = reducedMotion();
      const map = L.map(el.current, { zoomControl: true, keyboardPanDelta: 120, zoomAnimation: !reduce, fadeAnimation: !reduce, markerZoomAnimation: !reduce, minZoom: 9 });
      map.attributionControl.setPrefix(false);
      L.control.scale({ imperial: false, position: "bottomleft" }).addTo(map);
      const line = axis.points.map(p => [p[1], p[2]]);
      L.polyline(line, { color: getComputedStyle(el.current).getPropertyValue("--ink-2").trim() || "#4A5561", weight: 4, opacity: 0.9, interactive: false }).addTo(map);
      const km = L.layerGroup().addTo(map);
      axis.points.filter(p => p[0] % 1000 === 0).forEach(p => {
        L.circleMarker([p[1], p[2]], { radius: 3, color: "#4A5561", weight: 1.5, fillColor: "#fff", fillOpacity: 1, interactive: false }).addTo(km);
        L.marker([p[1], p[2]], { interactive: false, keyboard: false, icon: L.divIcon({ className: "cm-km", html: `<span>${p[0] / 1000}+000</span>`, iconSize: [0, 0] }) }).addTo(km);
      });
      map.fitBounds(L.latLngBounds(line), { padding: [24, 24], animate: false });
      live.current = { L, map, km, markers: L.layerGroup().addTo(map), extra: L.layerGroup().addTo(map) };
      const onZoom = () => { const z = map.getZoom(); el.current?.classList.toggle("cm-zoomed-out", z < 13); };
      map.on("zoomend", onZoom);
      onZoom();
      setReady(true);
    }).catch(e => !dead && setErr(e.message));
    return () => {
      dead = true;
      live.current.map?.remove();
      live.current = {};
      setReady(false);
    };
  }, [axis]);

  // base tiles (decoration only; failures tolerated)
  useEffect(() => {
    const { L, map } = live.current;
    if (!ready || !map) return undefined;
    let errors = 0, loaded = 0;
    setTileNote(false);
    const base = TILES[tile];
    const layer = L.tileLayer(base.url, { attribution: base.attr, maxZoom: base.max, maxNativeZoom: 18, crossOrigin: true }).addTo(map);
    layer.bringToBack();
    layer.on("tileerror", () => { errors += 1; if (errors >= 3 && !loaded) setTileNote(true); });
    layer.on("tileload", () => { loaded += 1; setTileNote(false); });
    return () => layer.remove();
  }, [ready, tile]);

  // markers: cluster below SPREAD_ZOOM, spread close groups above it; rebuilt on zoom / move
  const selRef = useRef(sel);
  selRef.current = sel;
  useEffect(() => {
    const { L, map, markers, extra } = live.current;
    if (!ready || !map) return undefined;
    const draw = () => {
      markers.clearLayers();
      extra.clearLayers();
      const z = map.getZoom();
      const bounds = map.getBounds().pad(0.2);
      const vis = items.filter(it => bounds.contains(it.ll)).map(it => ({ ...it, pt: map.latLngToLayerPoint(it.ll) }));
      const groups = [];
      vis.sort((p, q) => (p.m ?? 0) - (q.m ?? 0)).forEach(it => {
        const g = groups.find(gr => gr.pt.distanceTo(it.pt) < CELL);
        if (g) g.items.push(it); else groups.push({ pt: it.pt, items: [it] });
      });
      groups.forEach(g => {
        if (g.items.length === 1 || z >= SPREAD_ZOOM) {
          const n = g.items.length;
          g.items.forEach((it, i) => {
            let ll = it.ll;
            if (n > 1) {
              const ang = -Math.PI / 2 + (i - (n - 1) / 2) * (Math.PI / Math.max(3, n));
              const p = it.pt.add(L.point(Math.cos(ang) * 34, Math.sin(ang) * 34));
              ll = map.layerPointToLatLng(p);
              L.polyline([it.ll, ll], { color: "#4A5561", weight: 1, interactive: false }).addTo(extra);
              L.circleMarker(it.ll, { radius: 2, color: "#4A5561", weight: 1, fillOpacity: 1, interactive: false }).addTo(extra);
            }
            addMarker(it, ll);
          });
        } else {
          const ss = g.items.filter(it => it.type === "s").map(it => it.s);
          const w = ss.some(s => kind(s.st) === "diff") ? "diff" : "ok";
          const ll = map.layerPointToLatLng(g.pt);
          const label = t("MAP-21", { n: g.items.length, s: ss.length });
          const mk = L.marker(ll, { title: label, alt: label, keyboard: true, icon: L.divIcon({ className: "cm-cluster-icon", html: `<span class="cm-cluster cm-cluster--${w}">${g.items.length}</span>`, iconSize: [26, 26], iconAnchor: [13, 13] }) });
          mk.on("click", () => {
            const b = L.latLngBounds(g.items.map(it => it.ll));
            map.flyToBounds(b.pad(0.5), { maxZoom: SPREAD_ZOOM, duration: reducedMotion() ? 0 : DUR.slow / 1000, animate: !reducedMotion() });
          });
          mk.addTo(markers);
        }
      });
    };
    const addMarker = (it, ll) => {
      const { L: Lf, markers: layer, map: m } = live.current;
      if (it.type === "s") {
        const s = it.s;
        const name = `${s.label}, ${chainage(s.m)}, ${s.al}`;
        const mk = Lf.marker(ll, { title: name, alt: name, keyboard: true, riseOnHover: true, zIndexOffset: s.id === selRef.current ? 1000 : 0,
          icon: Lf.divIcon({ className: "cm-icon", html: structureHtml(s, s.id === selRef.current), iconSize: [24, 24], iconAnchor: [12, 12] }) });
        mk.on("click", () => onSelect(s));
        mk.on("mouseover focus", () => { const p = m.latLngToContainerPoint(ll); setHover({ s, x: p.x, y: p.y }); });
        mk.on("mouseout blur", () => setHover(null));
        mk.addTo(layer);
        const icon = mk.getElement();
        if (icon) { icon.setAttribute("role", "button"); icon.setAttribute("aria-label", name); icon.dataset.structure = s.id; }
      } else {
        const name = t("MAP-22", { id: it.o.id, label: it.o.chainage.label, title: it.o.title });
        const mk = Lf.marker(ll, { title: `${it.o.id}: ${it.o.chainage.label} (${it.o.chainage.basis})`, alt: name, keyboard: true, icon: Lf.divIcon({ className: "cm-icon", html: obsHtml(it.o), iconSize: [24, 24], iconAnchor: [12, 12] }) });
        mk.on("click", () => navigate(`/reviews/${rid}/observations/${it.o.id}`));
        mk.addTo(layer);
        const icon = mk.getElement();
        if (icon) { icon.setAttribute("role", "link"); icon.setAttribute("aria-label", name); }
      }
    };
    draw();
    map.on("zoomend moveend", draw);
    return () => map.off("zoomend moveend", draw);
  }, [ready, items, sel, rid, onSelect]);

  // drawing sheet boundaries (layer "Sheets")
  useEffect(() => {
    const { L, map } = live.current;
    if (!ready || !map || !layers.sheets) return undefined;
    const g = L.layerGroup().addTo(map);
    (data.sheets?.PnP || []).forEach(r => {
      const ll = pointAt(axis, r.from_m);
      if (ll) L.marker(ll, { interactive: false, keyboard: false, icon: L.divIcon({ className: "cm-sheet", html: `<span>p. ${r.page}</span>`, iconSize: [0, 0] }) }).addTo(g);
    });
    return () => g.remove();
  }, [ready, layers.sheets, data, axis]);

  // fly to the selection, or mark the cursor
  useEffect(() => {
    const { L, map } = live.current;
    if (!ready || !map) return undefined;
    const s = sel ? ix.byId.get(sel) : null;
    const ll = s?.geo ? [s.geo[0], s.geo[1]] : pointAt(axis, ch);
    if (!ll) return undefined;
    const reduce = reducedMotion();
    const z = Math.max(map.getZoom(), s ? 16 : 14);
    if (reduce) map.setView(ll, z, { animate: false });
    else map.flyTo(ll, z, { duration: DUR.slow / 1000 });
    if (s) return undefined;
    const ring = L.circleMarker(ll, { radius: 12, color: getComputedStyle(el.current).getPropertyValue("--accent").trim() || "#0B5C8E", weight: 2.5, fill: false, interactive: false }).addTo(map);
    return () => ring.remove();
  }, [ready, sel, ch, axis, ix]);

  if (!axis) {
    return <div className="cor-empty">{t("MAP-10")}</div>;
  }
  const placed = data.structures.filter(s => s.geo).length;
  const unplaced = data.structures.filter(s => !s.geo);
  const obsPlaced = items.filter(it => it.type === "o");
  return (
    <div className="cm">
      <div className="cm-bar">
        <fieldset className="ld-tracks">
          <legend className="visually-hidden">{t("MAP-03")}</legend>
          {[["structures", "MAP-04s"], ["observations", "MAP-04o"], ["sheets", "MAP-04d"]].map(([k, l]) => (
            <label key={k} className="cor-check"><input type="checkbox" checked={layers[k]} onChange={() => setLayers(v => ({ ...v, [k]: !v[k] }))} />{t(l)}</label>
          ))}
        </fieldset>
        <label className="cor-check cm-diff"><input type="checkbox" checked={diffOnly} onChange={() => setDiffOnly(v => !v)} />{t("MAP-05")}</label>
        <Segmented label={t("MAP-02")} size="sm" value={tile} onChange={setTile} items={Object.entries(TILES).map(([k, x]) => ({ id: k, label: t(x.label) }))} />
      </div>
      <div className="cm-map" ref={el} style={{ height }} role="region" aria-label={t("MAP-01", { file: axis.source || "KMZ" })}>
        {err ? <div className="cor-empty">{err}</div> : null}
        {hover ? (
          <div className="ld-tip cm-tip" role="tooltip" style={{ left: Math.max(8, hover.x - 160), top: hover.y + 16 }}>
            <StructureCard s={hover.s} data={data} ix={ix} rid={rid} compact />
          </div>
        ) : null}
      </div>
      <div className="cm-foot">
        <span>{t("MAP-06", { p: placed, n: data.structures.length })}{tileNote ? ` · ${t("MAP-06t")}` : ""}</span>
        <button type="button" className="btn btn-link" aria-expanded={showUnplaced} onClick={() => setShowUnplaced(v => !v)}>{t("MAP-07", { u: unplaced.length })}</button>
      </div>
      {obsPlaced.length ? (
        <ul className="cm-obs" aria-label={t("LND-40", { n: obsPlaced.length })}>
          {obsPlaced.map(({ o }) => (
            <li key={o.id}><GradeMark grade={gradeOf(o)} bare /> <Link to={`/reviews/${rid}/observations/${o.id}`} title={o.title}>{o.id}</Link> {o.chainage.label} <PlacedRef o={o} /></li>
          ))}
        </ul>
      ) : null}
      {showUnplaced ? (
        <ul className="cm-unplaced">
          {unplaced.map(s => (
            <li key={s.id}>
              <button type="button" className="btn btn-link" onClick={() => onSelect(s)}>{s.label} {s.ex != null ? chainage(s.ex, true) : ""}</button>
              <span className="cor-meta"> {s.unplaced}</span> <RefLink refs={data.refs} id={s.src[0]?.ref} />
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
