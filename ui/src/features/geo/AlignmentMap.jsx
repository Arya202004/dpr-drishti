/**
 * @module   features/geo/AlignmentMap
 * @layer    ui
 * @stability stable
 *
 * 2D alignment map (Leaflet, vendored and loaded on first open). Shows the road line, chainage ticks that follow
 * the zoom, severity pins (shape + glyph + label, clustered when crowded), satellite/street layers, go-to-chainage,
 * fit-to-corridor, a KMZ export for Google Earth and a legend. Everything is operable from the keyboard:
 * on-screen +/- buttons, arrow keys pan, and a list of located observations mirrors the pins.
 *
 * Props: {run: {id, findings}, onOpenFinding?: (finding) => void}.
 * Side effects: GET /api/runs/<id>/alignment; loads vendor/leaflet; requests map tiles (failures tolerated).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button, Card, Icon } from "../../app/ui";
import { useApi } from "../../app/api";
import { usePrefersReducedMotion } from "../../app/motion";
import { SEVERITIES, esc, findingById } from "../charts/severity";
import { injectStyles } from "../charts/injectStyles";
import { SevGlyph, VizError, VizSkeleton, useVizStyles } from "../charts/shared";
import { loadLeaflet } from "./loadLeaflet";
import { TILES } from "./mapTiles";
import { createPins, createTicks, drawAlignment } from "./mapLayers";
import { formatChainage, parseChainage, pointAt } from "./chainage";
import { takeFocus } from "../review/focus";
import { GEO_CSS, GEO_CSS_ID } from "./geoStyles";

injectStyles(GEO_CSS_ID, GEO_CSS);

export default function AlignmentMap({ run, onOpenFinding }) {
  useVizStyles();
  const { data: D, error, loading } = useApi(run?.id ? `/api/runs/${run.id}/alignment` : null);
  const reduced = usePrefersReducedMotion();
  const el = useRef(null);
  const live = useRef({});                       // map, layers, flag marker (imperative Leaflet objects)
  const [ready, setReady] = useState(false);
  const [libErr, setLibErr] = useState("");
  const [tile, setTile] = useState("sat");
  const [on, setOn] = useState(() => Object.fromEntries(SEVERITIES.map(s => [s, true])));
  const [q, setQ] = useState("");
  const [msg, setMsg] = useState("");
  const [tileNote, setTileNote] = useState(false);

  const open = useCallback(id => onOpenFinding && onOpenFinding(findingById(run, id)), [run, onOpenFinding]);
  const openRef = useRef(open);
  openRef.current = open;
  const motion = useMemo(() => ({ animate: !reduced, duration: 0.9 }), [reduced]);

  // create the map once the alignment is known
  useEffect(() => {
    if (!D?.available || !el.current) return undefined;
    let dead = false;
    loadLeaflet().then(L => {
      if (dead || !el.current) return;
      const map = L.map(el.current, { zoomControl: false, preferCanvas: false, keyboardPanDelta: 120, zoomAnimation: !reduced, fadeAnimation: !reduced, markerZoomAnimation: !reduced });
      map.attributionControl.setPrefix(false);
      drawAlignment(L, map, D);
      map.fitBounds(D.bounds, { padding: [40, 40], animate: false });
      live.current = { L, map, ticks: createTicks(L, map, D.alignment), pins: createPins(L, map, D.pins, { onOpen: id => openRef.current(id) }) };
      setReady(true);
    }).catch(e => !dead && setLibErr(String(e.message || e)));
    return () => {
      dead = true;
      live.current.map?.remove();
      live.current = {};
      setReady(false);
    };
  }, [D]);                                       // eslint-disable-line react-hooks/exhaustive-deps

  // base layer; tile failures never break the map, they only add a note
  useEffect(() => {
    const { L, map } = live.current;
    if (!ready || !map) return undefined;
    let errors = 0, loaded = 0;
    setTileNote(false);
    const t = TILES[tile];
    const layer = L.tileLayer(t.url, { attribution: t.attr, maxZoom: t.max, crossOrigin: true }).addTo(map);
    layer.bringToBack();
    layer.on("tileerror", () => { errors += 1; if (errors >= 3 && !loaded) setTileNote(true); });
    layer.on("tileload", () => { loaded += 1; setTileNote(false); });
    return () => layer.remove();
  }, [ready, tile]);

  useEffect(() => { live.current.pins?.setVisible(on); }, [on, ready]);

  // "Show on map" from the evidence drawer: fly to the requested observation once the map is up
  useEffect(() => {
    if (!ready) return;
    const fx = takeFocus("map"); const p = fx && D?.pins?.find(x => x.id === fx.id);
    if (p) { live.current.map?.flyTo([p.lat, p.lon], 17, { animate: false }); live.current.pins?.highlight(p.id); setMsg(`Showing ${p.id} at chainage ${p.ch}.`); }
  }, [ready]);                                   // eslint-disable-line react-hooks/exhaustive-deps

  const flyTo = (lat, lon, zoom = 16) => live.current.map?.flyTo([lat, lon], zoom, motion);
  const goto = e => {
    e.preventDefault();
    const ch = parseChainage(q);
    if (ch == null) { setMsg("Enter a chainage such as 120+400."); return; }
    const p = pointAt(D.alignment, ch);
    if (!p) { setMsg(`Outside the surveyed alignment (${D.range_label[0]} to ${D.range_label[1]}).`); return; }
    setMsg("");
    const { L, map } = live.current;
    live.current.flag?.remove();
    live.current.flag = L.marker([p.lat, p.lon], {
      keyboard: false, interactive: false,
      icon: L.divIcon({ className: "flag-icon", html: `<div class="flag"><span class="tnum">Ch ${esc(formatChainage(ch))}</span><i></i></div>`, iconSize: [0, 0] }),
    }).addTo(map);
    flyTo(p.lat, p.lon, 16);
  };
  const fit = () => live.current.map?.fitBounds(D.bounds, { padding: [40, 40], animate: !reduced });
  const toggle = s => setOn(o => ({ ...o, [s]: !o[s] }));
  const showPin = p => { flyTo(p.lat, p.lon, 17); live.current.pins?.highlight(p.id); };

  if (loading) return <Card><VizSkeleton height={420} label="Loading the alignment map" /></Card>;
  if (error) return <VizError>The alignment could not be loaded ({String(error).slice(0, 100)}). The rest of the review is unaffected.</VizError>;
  if (!D?.available) {
    return (
      <Card><div className="empty"><Icon name="map" size={36} className="empty-icon" /><h3>No alignment on the map yet</h3>
        <p>{D?.reason || "Add the alignment KMZ/KML under Supporting documents to see the corridor and where each observation sits."}</p></div></Card>
    );
  }
  const counts = Object.fromEntries(SEVERITIES.map(s => [s, D.pins.filter(p => p.sev === s).length]));
  const sorted = [...D.pins].sort((a, b) => a.ch_m - b.ch_m);
  return (
    <Card>
      <div className="viz-head">
        <h3><Icon name="map" /> Alignment map</h3>
        <span className="viz-sub tnum">{D.source} &middot; {D.range_label[0]} to {D.range_label[1]}</span>
        <span className="spacer" />
        <Button variant="secondary" size="sm" icon="download" href={`/api/runs/${run.id}/observations.kmz`}>Open in Google Earth (.kmz)</Button>
      </div>
      <div className="geo-bar">
        <div className="seg" role="group" aria-label="Map layer">
          {Object.entries(TILES).map(([k, t]) => <button key={k} type="button" aria-pressed={tile === k} onClick={() => setTile(k)}>{t.label}</button>)}
        </div>
        <div className="viz-filters" role="group" aria-label="Show severities" style={{ margin: 0 }}>
          {SEVERITIES.map(s => (
            <button key={s} type="button" className="viz-chip" aria-pressed={on[s]} onClick={() => toggle(s)}>
              <SevGlyph sev={s} size={14} /> {s} <b>{counts[s]}</b>
            </button>
          ))}
        </div>
        <form className="geo-goto" onSubmit={goto}>
          <label className="sr-only" htmlFor="geo-goto">Go to chainage</label>
          <input id="geo-goto" value={q} onChange={e => setQ(e.target.value)} placeholder="Go to 12+400" inputMode="text" autoComplete="off" aria-describedby="geo-msg" />
          <button type="submit" className="viz-btn"><Icon name="search" size={16} /> Go</button>
        </form>
      </div>
      <div id="geo-msg" className="geo-msg" role="status" aria-live="polite">{msg}</div>
      <div className="geo-stage">
        <div ref={el} className="geo-map" role="region" aria-label="Alignment map. Arrow keys pan, plus and minus zoom." />
        {!ready && !libErr && <div className="geo-skel"><VizSkeleton height={200} label="Loading map" /></div>}
        {libErr && <div className="geo-note" role="alert">{libErr} The observation list below still works.</div>}
        {tileNote && <div className="geo-note" role="status">Map imagery could not be loaded (offline?). The alignment and pins are shown on a plain background.</div>}
        <div className="geo-hint">Focus the map, then arrow keys pan and + / - zoom.</div>
        <div className="geo-ctl">
          <button type="button" className="viz-btn" aria-label="Zoom in" onClick={() => live.current.map?.zoomIn()}>+</button>
          <button type="button" className="viz-btn" aria-label="Zoom out" onClick={() => live.current.map?.zoomOut()}>&minus;</button>
          <button type="button" className="viz-btn" aria-label="Fit the whole corridor" onClick={fit}><Icon name="route" size={18} /></button>
        </div>
        <div className="geo-legend" aria-label="Legend">
          <ul>
            <li><span className="sw-line" aria-hidden="true" /> Alignment</li>
            {SEVERITIES.map(s => <li key={s}><SevGlyph sev={s} size={15} label /></li>)}
            <li>Numbered marker = several close observations</li>
          </ul>
        </div>
      </div>
      <p className="viz-note"><b>{D.pins.length} of {D.total}</b> observations quote a chainage inside the surveyed alignment and are placed on the map; {D.unmapped} are not tied to a location.</p>
      <details className="viz-details geo-list">
        <summary>Observations on the map ({sorted.length})</summary>
        <ul>
          {sorted.map(p => (
            <li key={p.id}>
              <button type="button" onClick={() => showPin(p)} aria-label={`Show ${p.sev} observation ${p.id} at chainage ${p.ch} on the map`}>
                <SevGlyph sev={p.sev} /> <span className="ch tnum">{p.ch}</span><span className="ttl">{p.title}</span>
              </button>
              <button type="button" className="viz-btn" onClick={() => open(p.id)} aria-label={`Open observation ${p.id}`}>Open</button>
            </li>
          ))}
        </ul>
      </details>
    </Card>
  );
}
