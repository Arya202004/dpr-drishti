/**
 * @module   features/geo/Corridor3D
 * @layer    ui
 * @stability stable
 *
 * 3D corridor viewer (three.js, imported only when this tab opens). Modes: orbit, fly-along, drive-through, with
 * play/pause, speed, a position scrubber, previous/next observation, a road-width exaggeration slider, a HUD with
 * the current chainage and nearest observation, and clickable beacons. Keyboard: WASD/arrows move, +/- zoom,
 * Space pauses, 1/2/3 switch mode, H toggles help. Falls back to a message with a link to the 2D map when WebGL
 * is unavailable. Under reduced motion tours start paused.
 *
 * Props: {run: {id, findings}, onOpenFinding?: (finding) => void}.
 * Side effects: GET /api/runs/<id>/alignment; creates and disposes a WebGL context; may request satellite tiles.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Card, Icon } from "../../app/ui";
import { useApi } from "../../app/api";
import { usePrefersReducedMotion } from "../../app/motion";
import { SEVERITIES, findingById } from "../charts/severity";
import { injectStyles } from "../charts/injectStyles";
import { SevGlyph, VizError, VizSkeleton, useVizStyles } from "../charts/shared";
import { formatChainage } from "./chainage";
import { GEO_CSS, GEO_CSS_ID } from "./geoStyles";
import { CORRIDOR_CSS, CORRIDOR_CSS_ID } from "./corridorStyles";

injectStyles(GEO_CSS_ID, GEO_CSS);
injectStyles(CORRIDOR_CSS_ID, CORRIDOR_CSS);

const MODES = [["orbit", "Orbit", "1"], ["fly", "Fly-along", "2"], ["drive", "Drive-through", "3"]];
const SPEEDS = [[20, "Slow"], [60, "Normal"], [150, "Fast"], [400, "Very fast"]];
const HELP = {
  orbit: "Drag to rotate, scroll to zoom. WASD or arrow keys move, + / - zoom.",
  fly: "Camera follows the road from above. A / D or arrow keys step along, Space pauses.",
  drive: "Eye-level view along the road. A / D or arrow keys step along, Space pauses.",
};

/** True when a WebGL context can be created. */
function hasWebGL() {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch { return false; }
}

export default function Corridor3D({ run, onOpenFinding }) {
  useVizStyles();
  const { data: D, error, loading } = useApi(run?.id ? `/api/runs/${run.id}/alignment` : null);
  const reduced = usePrefersReducedMotion();
  const host = useRef(null), api = useRef(null);
  const openRef = useRef(null);
  openRef.current = pin => onOpenFinding && onOpenFinding(findingById(run, pin.id));
  const [hud, setHud] = useState(null);
  const [mode, setMode] = useState("orbit");
  const [exag, setExag] = useState(14);
  const [on, setOn] = useState(() => Object.fromEntries(SEVERITIES.map(s => [s, true])));
  const [tex, setTex] = useState("Loading satellite imagery...");
  const [err, setErr] = useState("");
  const [help, setHelp] = useState(true);
  const gl = useRef(null);
  if (gl.current === null) gl.current = hasWebGL();

  useEffect(() => {
    if (!D?.available || !gl.current || !host.current) return undefined;
    let dead = false, inst = null;
    import("./corridorScene").then(m => {
      if (dead || !host.current) return;
      inst = m.createCorridor(host.current, D, {
        reduced, onTexture: setTex, onPick: p => openRef.current(p),
        onFrame: s => setHud(h => (h && h.view === s.view && h.playing === s.playing && Math.abs(h.frac - s.frac) < 0.0005 && Math.round(h.ch) === Math.round(s.ch) ? h : s)),
      });
      api.current = inst;
    }).catch(e => !dead && setErr(String(e.message || e)));
    return () => { dead = true; api.current = null; inst?.dispose(); setHud(null); };
  }, [D]);                                       // eslint-disable-line react-hooks/exhaustive-deps

  const switchMode = useCallback(m => { setMode(m); api.current?.setView(m); api.current?.focus(); }, []);
  const toggle = () => { if (hud) api.current?.play(!hud.playing); };
  const step = dir => {
    if (!D?.pins.length || !hud) return;
    const pins = [...D.pins].sort((a, b) => a.ch_m - b.ch_m);
    const next = dir > 0 ? pins.find(p => p.ch_m > hud.ch + 1) || pins[0] : [...pins].reverse().find(p => p.ch_m < hud.ch - 1) || pins[pins.length - 1];
    api.current?.jumpToPin(next);
  };
  const onKey = e => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
    const k = e.key.toLowerCase();
    if (k === " ") { e.preventDefault(); toggle(); }
    else if (k === "h") setHelp(v => !v);
    else if (["1", "2", "3"].includes(k)) switchMode(MODES[Number(k) - 1][0]);
  };

  if (loading) return <Card><VizSkeleton height={420} label="Loading 3D corridor" /></Card>;
  if (error) return <VizError>The corridor could not be loaded ({String(error).slice(0, 100)}).</VizError>;
  if (!D?.available) {
    return <Card><div className="empty"><Icon name="route" size={36} className="empty-icon" /><h3>No alignment to model</h3><p>{D?.reason || "Add the alignment KMZ/KML under Supporting documents to see the corridor in 3D."}</p></div></Card>;
  }
  if (!gl.current || err) {
    return (
      <Card><div className="empty"><Icon name="map" size={36} className="empty-icon" /><h3>3D view is not available here</h3>
        <p>{err || "This browser or device cannot create a WebGL context."} The 2D alignment map shows the same corridor and observations.</p>
        <a className="btn secondary" href={`#/review/${run.id}/map`}>Open the 2D map</a></div></Card>
    );
  }
  const tour = mode !== "orbit";
  return (
    <Card>
      <div className="viz-head">
        <h3><Icon name="route" /> 3D corridor</h3>
        <span className="viz-sub tnum">{D.range_label[0]} to {D.range_label[1]} &middot; flat terrain, road width exaggerated</span>
      </div>
      <div className="geo-bar">
        <div className="seg" role="group" aria-label="View mode">
          {MODES.map(([k, label, key]) => <button key={k} type="button" aria-pressed={mode === k} aria-keyshortcuts={key} onClick={() => switchMode(k)}>{label}</button>)}
        </div>
        <div className="viz-filters" role="group" aria-label="Show severities" style={{ margin: 0 }}>
          {SEVERITIES.map(s => (
            <button key={s} type="button" className="viz-chip" aria-pressed={on[s]} onClick={() => { const n = { ...on, [s]: !on[s] }; setOn(n); api.current?.setSev(n); }}>
              <SevGlyph sev={s} size={14} /> {s}
            </button>
          ))}
        </div>
        <label className="c3-range">Road width &times;{exag}
          <input type="range" min="1" max="30" value={exag} onChange={e => { setExag(+e.target.value); api.current?.setExag(+e.target.value); }} aria-label="Road width exaggeration" />
        </label>
      </div>
      <div className="geo-stage tall" onKeyDown={onKey}>
        <div ref={host} className="geo-canvas" />
        {!hud && <div className="geo-skel"><VizSkeleton height={200} label="Building the 3D scene" /></div>}
        {hud && (
          <div className="c3-hud" aria-live="off">
            <div><small>Chainage</small><b className="tnum">{formatChainage(hud.ch)}</b></div>
            {hud.near && (
              <button type="button" className="c3-near" onClick={() => openRef.current(hud.near)}>
                <small>Nearest observation, {Math.abs(Math.round(hud.near.ch_m - hud.ch))} m {hud.near.ch_m >= hud.ch ? "ahead" : "behind"}</small>
                <span><SevGlyph sev={hud.near.sev} label /> <span className="tnum">{hud.near.ch}</span> &middot; {hud.near.title}</span>
              </button>
            )}
          </div>
        )}
        {help && <div className="geo-hint c3-help"><b>{MODES.find(m => m[0] === mode)[1]}.</b> {HELP[mode]} <span>1/2/3 mode, H hides this.</span></div>}
        <div className="geo-note c3-tex" role="status">{tex}</div>
      </div>
      <div className="c3-tour" role="group" aria-label="Tour controls">
        <button type="button" className="viz-btn" onClick={toggle} disabled={!tour} aria-label={hud?.playing ? "Pause" : "Play"}>
          {hud?.playing ? <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.5" height="12" rx="1" fill="currentColor" /><rect x="9.5" y="2" width="3.5" height="12" rx="1" fill="currentColor" /></svg> : <Icon name="play" size={16} />}{hud?.playing ? "Pause" : "Play"}
        </button>
        <button type="button" className="viz-btn" onClick={() => step(-1)} aria-label="Previous observation"><Icon name="back" size={16} /> Previous</button>
        <button type="button" className="viz-btn" onClick={() => step(1)} aria-label="Next observation">Next <Icon name="next" size={16} /></button>
        <label className="c3-range">Speed
          <select disabled={!tour} defaultValue="60" onChange={e => api.current?.setSpeed(+e.target.value)}>{SPEEDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        </label>
        <label className="c3-scrub">Position
          <input type="range" min="0" max="1000" value={Math.round((hud?.frac ?? 0) * 1000)} disabled={!tour}
            onChange={e => api.current?.seek(+e.target.value / 1000)} aria-label="Position along the corridor" aria-valuetext={hud ? `Chainage ${formatChainage(hud.ch)}` : ""} />
        </label>
        <button type="button" className="viz-btn" onClick={() => { switchMode("orbit"); api.current?.reset(); }}>Reset view</button>
      </div>
      <p className="viz-note">Beacon shapes: diamond = Critical, cone = Major, cube = Minor, sphere = Advisory. {tex} Click a beacon to open its observation.</p>
    </Card>
  );
}
