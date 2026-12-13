/**
 * @module   features/corridor/LineDiagram
 * @layer    ui
 * @stability stable
 *
 * The Line Diagram (COPY_DECK B7.1, VIZ_SPEC 5): one ruler of the whole corridor with every data type at its
 * chainage - whole-corridor strip with realignment and bypass hatched, chainage ruler, cross-section (TCS) bands,
 * structures on three lanes with their agreement symbol, right of way (land lens), detected signs, observations by
 * grade and drawing-sheet coverage. It is the navigation spine: its selection and cursor drive the map, the 3D view
 * and the Sheet view through the URL.
 *
 * Props: {data, ix, observations, rid, sel, ch, axis, lens, compact, onSelect(s), onCursor(m), onOpen(view, m)}
 *   axis "design" | "existing" (COR-06: existing items without a conversion are drawn dashed)
 *   compact  map / sheet views: no sheets, signs or land tracks
 *
 * Interaction: drag pans, Ctrl + wheel zooms, buttons zoom; keyboard on the plot: arrows pan, + and - zoom,
 * [ and ] previous / next structure, Home / End. Hover or focus on a symbol shows the structure card; click selects.
 * A selection outside the window scrolls the strip to it (app/motion.js tween; instant under reduced motion).
 * Budget: at most about 400 symbols (grouped per 14 px when more than 12 km are shown).
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "../../app/components";
import { chainage, chainageRange, plural } from "../../app/format";
import { tween } from "../../app/motion";
import StructureCard from "./StructureCard";
import { Ch, GradeGlyph, RefLink, Sym } from "./parts";
import {
  CLASS_SHORT, CLASS_TITLE, LANES, SYMBOL, bandAt, clampWindow, gradeOf, kind, step, toDesign, toExisting, worst,
} from "./model";

const LBL = 200;           // label column (px)
const RPAD = 18;
const H = { over: 62, ruler: 40, band: 36, lane: 34, land: 38, signs: 26, obs: 54, sheets: 30, cursor: 26 };
const TRACKS = [
  { id: "cross", label: "Cross-section" },
  { id: "structures", label: "Structures" },
  { id: "observations", label: "Observations" },
  { id: "sheets", label: "Drawing sheets" },
  { id: "signs", label: "Signs" },
  { id: "land", label: "Right of way" },
];

const niceStep = span => [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000].find(s => span / s <= 8) || 10000;
const km = m => `${Math.floor(m / 1000)}+${String(Math.round(m) % 1000).padStart(3, "0")}`;

export default function LineDiagram({ data, ix, observations, rid, sel, ch, axis, lens, all, compact = false, onSelect, onCursor, onOpen }) {
  const wrap = useRef(null);
  const [width, setWidth] = useState(1200);
  const knots = data.crosswalk?.knots || [];
  const existing = axis === "existing";
  /** position of a design chainage on the current axis */
  const P = m => (m == null ? null : existing ? toExisting(knots, m) : m);
  const ext = useMemo(() => {
    const e = data.extent;
    return existing ? { from_m: toExisting(knots, e.from_m) ?? e.from_m, to_m: toExisting(knots, e.to_m) ?? e.to_m } : e;
  }, [data, existing]); // eslint-disable-line react-hooks/exhaustive-deps
  const selS = sel ? ix.byId.get(sel) : null;
  const focusM = P(selS?.m ?? ch) ?? null;
  const [win, setWin] = useState(() => initialWindow(focusM, ext));
  const [tracks, setTracks] = useState(() => ({ ...(lens?.tracks || {}), ...(compact ? { sheets: false, signs: false, land: false } : {}) }));
  const [hover, setHover] = useState(null); // {s, x, y}
  const [panel, setPanel] = useState(null); // "table" | "unplaced"
  const keep = all || !lens ? null : { s: lens.structures && new Set(lens.structures), o: lens.observations && new Set(lens.observations) };

  useLayoutEffect(() => {
    const el = wrap.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setWidth(Math.max(640, el.clientWidth)));
    ro.observe(el);
    setWidth(Math.max(640, el.clientWidth));
    return () => ro.disconnect();
  }, []);

  // axis switch: keep the same stretch of road in view
  const prevAxis = useRef(axis);
  useEffect(() => {
    if (prevAxis.current === axis) return;
    const conv = axis === "existing" ? m => toExisting(knots, m) : m => toDesign(knots, m);
    const a = conv(win[0]), b = conv(win[1]);
    setWin(a != null && b != null && b > a ? clampWindow(a, b, ext) : initialWindow(null, ext));
    prevAxis.current = axis;
  }, [axis]); // eslint-disable-line react-hooks/exhaustive-deps

  // strip scroll to the selection / cursor when it leaves the window (spatial continuity)
  const winRef = useRef(win);
  winRef.current = win;
  useEffect(() => {
    if (focusM == null) return undefined;
    const [a, b] = winRef.current;
    const span = b - a;
    if (focusM > a + span * 0.08 && focusM < b - span * 0.08) return undefined;
    const target = clampWindow(focusM - span / 2, focusM + span / 2, ext);
    return tween(a, target[0], v => setWin([v, v + span]));
  }, [focusM]); // eslint-disable-line react-hooks/exhaustive-deps

  const [a, b] = win;
  const span = b - a;
  const Lx = LBL + 10, Rx = width - RPAD;
  const X = m => Lx + ((m - a) / span) * (Rx - Lx);
  const XO = m => Lx + ((m - ext.from_m) / (ext.to_m - ext.from_m)) * (Rx - Lx);
  const fromX = x => a + ((x - Lx) / (Rx - Lx)) * span;

  const zoom = (f, centre = (a + b) / 2) => {
    const w = Math.max(200, Math.min(ext.to_m - ext.from_m, span * f));
    setWin(clampWindow(centre - (centre - a) * (w / span), centre + (b - centre) * (w / span), ext));
  };
  const pan = d => setWin(clampWindow(a + d, b + d, ext));
  const whole = () => setWin([ext.from_m, ext.to_m]);

  // ---- items on the current axis
  const placedS = useMemo(() => data.structures.map(s => {
    let pm = P(s.m);
    let dashed = false;
    if (existing && s.m == null && s.ex != null) { pm = s.ex; dashed = true; }
    return pm == null ? null : { s, pm, dashed };
  }).filter(Boolean).filter(x => !keep?.s || keep.s.has(x.s.id)).sort((p, q) => p.pm - q.pm), [data, existing, keep?.s]); // eslint-disable-line react-hooks/exhaustive-deps
  const visS = placedS.filter(x => x.pm >= a && x.pm <= b);
  const obsList = useMemo(() => Object.entries(data.obs_ch || {})
    .map(([id, m]) => ({ o: ix.obs.get(id), pm: P(m), m }))
    .filter(x => x.o && x.pm != null && (!keep?.o || keep.o.has(x.o.id))), [data, ix, existing, keep?.o]); // eslint-disable-line react-hooks/exhaustive-deps
  const bands = (data.bands || []).map(r => ({ ...r, pa: P(r.from_m), pb: P(r.to_m) })).filter(r => r.pa != null && r.pb != null);
  const pnp = (data.sheets?.PnP || []).map(r => ({ ...r, pa: P(r.from_m), pb: P(r.to_m) })).filter(r => r.pa != null && r.pb != null);
  const stretches = (data.stretches || []).map(r => ({ ...r, pa: existing ? r.existing_from_m : r.from_m, pb: existing ? r.existing_to_m : r.to_m }));
  const grouped = span > 12000;
  const nDiff = data.structures.filter(s => kind(s.st) === "diff").length;
  const unplaced = data.structures.filter(s => s.m == null);
  const cursorM = ch != null ? P(ch) : focusM;

  // ---- vertical layout
  let y = H.over + 8;
  const rows = {};
  const add = (id, h) => { rows[id] = y; y += h; };
  add("ruler", H.ruler);
  if (tracks.cross && bands.length) add("cross", H.band);
  if (tracks.structures) add("structures", H.lane * 3 + 6);
  if (tracks.land) add("land", H.land);
  if (tracks.signs) add("signs", H.signs);
  if (tracks.observations) add("observations", H.obs);
  if (tracks.sheets && pnp.length) add("sheets", H.sheets);
  const bottom = y;
  const total = bottom + H.cursor;

  // ---- pointer: drag pans, click sets the cursor
  const drag = useRef(null);
  const onDown = e => {
    if (e.button !== 0 || e.target.closest("[data-hit]")) return;
    drag.current = { x: e.clientX, a, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const onMove = e => {
    const d = drag.current;
    if (!d) return;
    const dx = e.clientX - d.x;
    if (Math.abs(dx) > 3) d.moved = true;
    if (d.moved) setWin(clampWindow(d.a - (dx / (Rx - Lx)) * span, d.a - (dx / (Rx - Lx)) * span + span, ext));
  };
  const onUp = e => {
    const d = drag.current;
    drag.current = null;
    if (d && !d.moved) {
      const r = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - r.left;
      if (x >= Lx && x <= Rx && e.clientY - r.top > H.over) {
        const m = fromX(x);
        onCursor(existing ? toDesign(knots, m) ?? m : m);
      }
    }
  };
  const onWheel = e => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    const r = e.currentTarget.getBoundingClientRect();
    zoom(e.deltaY > 0 ? 1.25 : 0.8, fromX(e.clientX - r.left));
  };
  const plotRef = useRef(null);
  useEffect(() => {
    const el = plotRef.current;
    if (!el) return undefined;
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  });
  const onKey = e => {
    const k = e.key;
    if (k === "ArrowLeft" || k === "ArrowRight") { e.preventDefault(); pan((k === "ArrowLeft" ? -0.1 : 0.1) * span); }
    else if (k === "+" || k === "=") { e.preventDefault(); zoom(0.5); }
    else if (k === "-") { e.preventDefault(); zoom(2); }
    else if (k === "Home") { e.preventDefault(); setWin(clampWindow(ext.from_m, ext.from_m + span, ext)); }
    else if (k === "End") { e.preventDefault(); setWin(clampWindow(ext.to_m - span, ext.to_m, ext)); }
    else if (k === "[" || k === "]") {
      e.preventDefault();
      const from = selS?.m ?? (existing ? toDesign(knots, (a + b) / 2) : (a + b) / 2);
      const n = step(ix.placed.filter(s => !keep?.s || keep.s.has(s.id)), from, k === "]" ? 1 : -1);
      if (n) onSelect(n);
    }
  };

  const showCard = (s, ev) => {
    const r = wrap.current.getBoundingClientRect();
    const t = ev.currentTarget.getBoundingClientRect();
    setHover({ s, x: t.left - r.left + t.width / 2, y: t.bottom - r.top + 6 });
  };

  // ---- structure symbols (grouped when zoomed out)
  const laneY = l => rows.structures + 14 + l * H.lane;
  const symbols = [];
  if (tracks.structures) {
    if (grouped) {
      const bins = new Map();
      visS.forEach(x => {
        const key = `${x.s.lane}:${Math.floor(X(x.pm) / 14)}`;
        if (!bins.has(key)) bins.set(key, []);
        bins.get(key).push(x);
      });
      bins.forEach(list => {
        const x0 = X(list.reduce((t, x) => t + x.pm, 0) / list.length);
        const lane = list[0].s.lane;
        if (list.length === 1) symbols.push(glyph(list[0], x0, laneY(lane)));
        else symbols.push(group(list, x0, laneY(lane)));
      });
    } else visS.forEach(x => symbols.push(glyph(x, X(x.pm), laneY(x.s.lane))));
  }

  function glyph({ s, dashed }, x, yy) {
    const k = kind(s.st);
    const selected = s.id === sel;
    const name = `${s.label}, ${s.m != null ? chainage(s.m) : chainage(s.ex, true)}, ${s.al}${CLASS_TITLE[s.cls] ? `. ${CLASS_TITLE[s.cls]}` : ""}`;
    const showLabel = !grouped && span <= 8000 && (s.lane < 2 || k !== "ok");
    return (
      <g key={s.id} transform={`translate(${x.toFixed(1)},${yy})`}>
        <g data-hit="1" className={`ld-glyph ld-glyph--${k}${dashed ? " ld-glyph--dashed" : ""}${selected ? " is-selected" : ""}`}
          tabIndex={0} role="button" aria-label={name} aria-pressed={selected} data-structure={s.id}
          onClick={() => onSelect(s)} onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(s); } }}
          onMouseEnter={e => showCard(s, e)} onMouseLeave={() => setHover(null)} onFocus={e => showCard(s, e)} onBlur={() => setHover(null)}>
          <rect className="ld-hit" x="-12" y="-12" width="24" height="24" />
          {selected ? <circle className="ld-ring" r="13" /> : null}
          {s.lane === 0 ? <rect className="ld-shape" x="-7" y="-3" width="14" height="6" />
            : s.lane === 1 ? <path className="ld-shape ld-shape--arch" d="M-7 5V-1A7 6 0 0 1 7 -1V5" />
              : <rect className="ld-shape" x="-4" y="-4" width="8" height="8" />}
        </g>
        <g aria-hidden="true" className="ld-deco">
          {k !== "ok" ? (
            <g transform={`translate(${selected ? 20 : 12},${selected ? -12 : -10})`} className={`ld-sym ld-sym--${k}`}>
              <rect x="-7" y="-7" width="14" height="14" rx="2" />
              <text y="4" textAnchor="middle">{SYMBOL[s.st]}</text>
            </g>
          ) : null}
          {showLabel ? <text className="ld-cls" y="19" textAnchor="middle">{CLASS_SHORT[s.cls] || s.cls}</text> : null}
        </g>
      </g>
    );
  }

  function group(list, x, yy) {
    const w = worst(list.map(x2 => x2.s));
    const m0 = list[0].pm, m1 = list[list.length - 1].pm;
    const nd = list.filter(x2 => kind(x2.s.st) === "diff").length;
    const label = `${list.length} structures in ${chainageRange(m0, m1)}; ${nd} with differences. Zoom in to see each.`;
    return (
      <g key={`g${list[0].s.id}`} data-hit="1" className={`ld-group ld-group--${w}`} transform={`translate(${x.toFixed(1)},${yy})`} tabIndex={0} role="button"
        aria-label={label} onClick={() => setWin(clampWindow(m0 - 300, m1 + 300, ext))}
        onKeyDown={e => { if (e.key === "Enter") setWin(clampWindow(m0 - 300, m1 + 300, ext)); }}>
        <title>{label}</title>
        <rect className="ld-hit" x="-12" y="-12" width="24" height="24" />
        <rect className="ld-group__box" x="-9" y="-8" width="18" height="16" rx="2" />
        <text y="4" textAnchor="middle">{list.length}</text>
      </g>
    );
  }

  // ---- ruler ticks
  const st = niceStep(span);
  const ticks = [];
  for (let m = Math.ceil(a / (st / 5)) * (st / 5); m <= b; m += st / 5) ticks.push(m);
  const cursorX = cursorM != null && cursorM >= a && cursorM <= b ? X(cursorM) : null;
  const curBand = cursorM != null ? bandAt(bands.map(r => ({ ...r, from_m: r.pa, to_m: r.pb })), cursorM) : null;
  const signs = (data.signs?.located || []).map(([m, label, ref, err]) => ({ m, pm: P(m), label, ref, err })).filter(x => x.pm != null && x.pm >= a && x.pm <= b);
  const obsPlaced = placeLabels(obsList.filter(x => x.pm >= a && x.pm <= b), X);
  const legendTitle = existing ? "Existing chainage, km" : "Design, km";

  return (
    <section className="cor-panel ld" aria-labelledby="ld-h">
      <div className="ld-head">
        <h2 id="ld-h" className="cor-h2">Line Diagram</h2>
        <span className="cor-meta">
          {plural(data.structures.length, "structure")} &middot; {nDiff} differ between documents &middot; built from {plural(data.documents_used.length, "document")}
          {data.withheld ? <> &middot; {data.withheld} not shown because they have no source</> : null}
        </span>
        {!compact ? (
          <fieldset className="ld-tracks">
            <legend className="visually-hidden">Show tracks</legend>
            {TRACKS.filter(t => t.id !== "land" || lens?.tracks?.land).map(t => (
              <label key={t.id} className="cor-check">
                <input type="checkbox" checked={Boolean(tracks[t.id])} onChange={() => setTracks(v => ({ ...v, [t.id]: !v[t.id] }))} />{t.label}
              </label>
            ))}
          </fieldset>
        ) : <span className="ld-tracks" />}
        <div className="ld-zoom">
          <button type="button" className="btn btn-secondary btn-sm" aria-label="Zoom in" onClick={() => zoom(0.5)}>+</button>
          <button type="button" className="btn btn-secondary btn-sm" aria-label="Zoom out" onClick={() => zoom(2)}>&minus;</button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={whole}>Whole</button>
        </div>
      </div>

      <div className="ld-plot" ref={wrap} style={{ height: total }}>
        {/* track labels (HTML: they carry SourceRefs) */}
        <div className="ld-label" style={{ top: 2 }}>
          <strong>Whole corridor</strong><span>{chainageRange(ext.from_m, ext.to_m)}</span>
        </div>
        <div className="ld-label" style={{ top: rows.ruler + 4 }}><strong>Chainage</strong><span>{legendTitle}</span></div>
        {rows.cross != null ? (
          <div className="ld-label" style={{ top: rows.cross + 2 }}><strong>Cross-section (TCS)</strong><RefLink refs={data.refs} id={(curBand || bands[0])?.ref} /></div>
        ) : null}
        {rows.structures != null ? (
          <div className="ld-label" style={{ top: rows.structures }}><strong>Structures</strong><span>Register; symbol = agreement</span></div>
        ) : null}
        {rows.land != null ? <div className="ld-label" style={{ top: rows.land + 2 }}><strong>Right of way</strong><span>PROW from the TCS sheets</span></div> : null}
        {rows.signs != null ? <div className="ld-label" style={{ top: rows.signs }}><strong>Signs</strong><span>Detected from drawing - check</span></div> : null}
        {rows.observations != null ? <div className="ld-label" style={{ top: rows.observations + 2 }}><strong>Observations</strong><span>citing a design chainage</span></div> : null}
        {rows.sheets != null ? <div className="ld-label" style={{ top: rows.sheets + 2 }}><strong>Drawing sheets</strong><span>PnP; overlaps hatched</span></div> : null}
        {stretches.filter(r => r.pa != null).map(r => (
          <div key={r.ref} className="ld-stretch-label" style={{ left: (XO(r.pa) + XO(r.pb)) / 2, top: -16 }}>
            {r.kind === "bypass" ? `Bypass${r.name ? ` (${r.name})` : ""}` : "Realignment"}, <RefLink refs={data.refs} id={r.ref} />
          </div>
        ))}

        <svg ref={plotRef} className="ld-svg" width={width} height={total} role="group" aria-label={`Line Diagram, ${chainageRange(a, b)} shown. Arrow keys pan, plus and minus zoom, brackets step between structures.`}
          tabIndex={0} onKeyDown={onKey} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp}>
          <defs>
            <pattern id="ld-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" /></pattern>
          </defs>
          {/* whole corridor */}
          <g className="ld-over">
            <rect className="ld-over__bg" x={Lx} y={4} width={Rx - Lx} height={30} onClick={e => {
              const r = e.currentTarget.ownerSVGElement.getBoundingClientRect();
              const m = ext.from_m + ((e.clientX - r.left - Lx) / (Rx - Lx)) * (ext.to_m - ext.from_m);
              setWin(clampWindow(m - span / 2, m + span / 2, ext));
            }} />
            {stretches.filter(r => r.pa != null).map(r => <rect key={r.ref} className="ld-hatch" x={XO(r.pa)} y={4} width={XO(r.pb) - XO(r.pa)} height={30} />)}
            {placedS.filter(x => kind(x.s.st) === "diff").map(x => <line key={x.s.id} className="ld-over__diff" x1={XO(x.pm)} x2={XO(x.pm)} y1={7} y2={17} />)}
            {obsList.map(x => <GradeAt key={x.o.id} g={gradeOf(x.o)} x={XO(x.pm)} y={26} s={8} />)}
            <rect className="ld-over__frame" x={XO(a)} y={2} width={Math.max(3, XO(b) - XO(a))} height={34} />
            {Array.from({ length: 13 }, (_, i) => Math.ceil(ext.from_m / 5000) * 5000 + i * 5000).filter(m => m <= ext.to_m).map(m => (
              <g key={m}><line className="ld-tick" x1={XO(m)} x2={XO(m)} y1={34} y2={39} /><text className="ld-tick-t" x={XO(m)} y={50} textAnchor="middle">{m / 1000}</text></g>
            ))}
          </g>
          <line className="ld-sep" x1={0} x2={width} y1={H.over} y2={H.over} />
          {/* ruler */}
          <g className="ld-ruler">
            {ticks.map(m => {
              const big = Math.abs(m / st - Math.round(m / st)) < 1e-6;
              return (
                <g key={m}>
                  <line className="ld-tick" x1={X(m)} x2={X(m)} y1={rows.ruler + 28 - (big ? 10 : 5)} y2={rows.ruler + 28} />
                  {big ? <text className="ld-km" x={X(m)} y={rows.ruler + 13} textAnchor={X(m) > Rx - 34 ? "end" : X(m) < Lx + 34 ? "start" : "middle"}>{km(m)}</text> : null}
                </g>
              );
            })}
            <line className="ld-tick" x1={Lx} x2={Rx} y1={rows.ruler + 28} y2={rows.ruler + 28} />
          </g>
          {rows.cross != null ? (
            <g className="ld-bands">
              {bands.filter(r => r.pb > a && r.pa < b).map(r => {
                const x0 = X(Math.max(r.pa, a)), x1 = X(Math.min(r.pb, b));
                const on = curBand && curBand.ref === r.ref;
                return (
                  <g key={r.ref} data-hit="1" className={`ld-band${on ? " is-on" : ""}`} role="button" tabIndex={-1}
                    aria-label={`${r.tcs}, ${chainageRange(r.from_m, r.to_m)}: ${r.description}. Opens the 3D view here.`}
                    onClick={() => onOpen("3d", (r.from_m + r.to_m) / 2)}>
                    <title>{`${r.tcs}: ${r.description} (${chainageRange(r.from_m, r.to_m)})`}</title>
                    <rect x={x0} y={rows.cross + 2} width={Math.max(0.5, x1 - x0)} height={24} />
                    {x1 - x0 > 44 ? <text x={(x0 + x1) / 2} y={rows.cross + 18} textAnchor="middle">{r.tcs}</text> : null}
                  </g>
                );
              })}
            </g>
          ) : null}
          {rows.structures != null ? (
            <g>
              {LANES.map((ln, i) => (
                <g key={ln}>
                  <line className="ld-lane" x1={Lx} x2={Rx} y1={laneY(i)} y2={laneY(i)} />
                  <text className="ld-lane-t" x={Lx - 6} y={laneY(i) + 4} textAnchor="end">{ln}</text>
                </g>
              ))}
              {symbols}
            </g>
          ) : null}
          {rows.land != null ? (
            <g className="ld-land">
              {bands.filter(r => r.pb > a && r.pa < b).map(r => {
                const prow = data.sections?.[r.tcs]?.elements?.prow;
                const x0 = X(Math.max(r.pa, a)), x1 = X(Math.min(r.pb, b));
                return (
                  <g key={r.ref}>
                    <rect className={prow ? "" : "is-missing"} x={x0} y={rows.land + 4} width={Math.max(0.5, x1 - x0)} height={20} />
                    {x1 - x0 > 54 ? <text x={(x0 + x1) / 2} y={rows.land + 18} textAnchor="middle">{prow ? `${(prow.mm / 1000).toFixed(0)} m` : "not stated"}</text> : null}
                  </g>
                );
              })}
            </g>
          ) : null}
          {rows.signs != null ? (
            <g className="ld-signs">
              {span > 1500
                ? densityBins(signs, X, 8).map(([x, n]) => <rect key={x} x={x} y={rows.signs + 22 - Math.min(18, n * 3)} width={7} height={Math.min(18, n * 3)}><title>{`${n} signs detected near here`}</title></rect>)
                : signs.map((x, i) => <circle key={i} cx={X(x.pm)} cy={rows.signs + 12} r={3}><title>{`${x.label}, about ${chainage(x.m)} (detected, about ${x.err || 50} m)`}</title></circle>)}
            </g>
          ) : null}
          {rows.observations != null ? (
            <g className="ld-obs">
              {obsPlaced.map(x => <GradeAt key={x.o.id} g={gradeOf(x.o)} x={X(x.pm)} y={rows.observations + 10 + x.row * 16} s={11} />)}
            </g>
          ) : null}
          {rows.sheets != null ? (
            <g className="ld-sheets">
              {pnp.filter(r => r.pb > a && r.pa < b).map((r, i, arr) => {
                const x0 = X(Math.max(r.pa, a)), x1 = X(Math.min(r.pb, b));
                const prev = arr[i - 1];
                const ov = prev && prev.pb > r.pa ? [X(Math.max(r.pa, a)), X(Math.min(prev.pb, b))] : null;
                return (
                  <g key={r.ref} data-hit="1" className="ld-sheet" role="button" tabIndex={-1} aria-label={`p. ${r.page}: plan and profile sheet, ${chainageRange(r.from_m, r.to_m)}. Opens the Sheet view.`}
                    onClick={() => onOpen("sheet", Math.max(r.from_m, Math.min(r.to_m, ch ?? (r.from_m + r.to_m) / 2)))}>
                    <rect x={x0} y={rows.sheets + 2} width={Math.max(0.5, x1 - x0)} height={22} />
                    {ov && ov[1] > ov[0] ? <rect className="ld-hatch" x={ov[0]} y={rows.sheets + 2} width={ov[1] - ov[0]} height={22} /> : null}
                    {x1 - x0 > 36 ? <text x={(x0 + x1) / 2} y={rows.sheets + 17} textAnchor="middle">p. {r.page}</text> : null}
                  </g>
                );
              })}
            </g>
          ) : null}
          {cursorX != null ? (
            <g className="ld-cursor" aria-hidden="true">
              <line x1={cursorX} x2={cursorX} y1={rows.ruler + 28} y2={bottom + 2} />
              <rect x={cursorX - 70} y={bottom + 2} width={140} height={19} rx={2} />
              <text x={cursorX} y={bottom + 16} textAnchor="middle">{`${chainage(existing ? cursorM : cursorM)} (${existing ? "existing" : "design"})`}</text>
            </g>
          ) : null}
        </svg>
        {/* observation id links (HTML so they are real links) */}
        {rows.observations != null ? obsPlaced.map(x => (
          <Link key={x.o.id} to={`/reviews/${rid}/observations/${x.o.id}`} className="ld-obs-link" style={{ left: X(x.pm) + 8, top: rows.observations + 1 + x.row * 16 }} title={`${x.o.id}: ${x.o.title}`}>{x.o.id}</Link>
        )) : null}
        {hover ? (
          <div className="ld-tip" role="tooltip" style={{ left: Math.min(Math.max(8, hover.x - 160), width - 340), top: hover.y }}>
            <StructureCard s={hover.s} data={data} ix={ix} rid={rid} compact />
          </div>
        ) : null}
      </div>

      <div className="ld-legend">
        <span><svg width="16" height="10" aria-hidden="true"><rect className="ld-shape-legend" x="1" y="2" width="14" height="6" /></svg>Bridge</span>
        <span><svg width="16" height="12" aria-hidden="true"><path className="ld-arch-legend" d="M1 11V5A7 6 0 0 1 15 5V11" /></svg>Grade separator</span>
        <span><svg width="10" height="10" aria-hidden="true"><rect className="ld-shape-legend" x="1" y="1" width="8" height="8" /></svg>Culvert</span>
        <span className="cor-meta">Grey: sources agree</span>
        <span><Sym state="CH_DIFFERS" />Chainage</span><span><Sym state="TYPE_DIFFERS" />Type</span><span><Sym state="ONE_SOURCE" />One source</span>
        <span><Sym state="EXISTING_ONLY" />Existing only</span>
        <span className="ld-legend__sep" aria-hidden="true">|</span>
        {["Critical", "Major", "Minor", "Advisory"].map(g => <span key={g}><GradeGlyph grade={g} />{g}</span>)}
        <span className="ld-legend__links">
          <button type="button" className="btn btn-link" aria-expanded={panel === "table"} onClick={() => setPanel(p => (p === "table" ? null : "table"))}>Table</button>
          <button type="button" className="btn btn-link" aria-expanded={panel === "unplaced"} onClick={() => setPanel(p => (p === "unplaced" ? null : "unplaced"))}>Not placed ({unplaced.length})</button>
        </span>
      </div>
      {panel === "table" ? <WindowTable rows={visS.map(x => x.s)} a={a} b={b} onSelect={onSelect} data={data} /> : null}
      {panel === "unplaced" ? <Unplaced rows={unplaced} data={data} onSelect={onSelect} /> : null}
    </section>
  );
}

function initialWindow(m, ext) {
  const w = Math.min(6000, ext.to_m - ext.from_m);
  if (m == null) {
    const s = Math.ceil(ext.from_m / 1000) * 1000;
    return clampWindow(s, s + w, ext);
  }
  return clampWindow(m - w / 2, m + w / 2, ext);
}

/** Observation labels on three rows: a label moves down when it would overlap the one before it on its row. */
function placeLabels(items, X) {
  const last = [-1e9, -1e9, -1e9];
  return [...items].sort((p, q) => p.pm - q.pm).map(x => {
    const px = X(x.pm);
    let row = last.findIndex(l => px - l >= 44);
    if (row < 0) row = last.indexOf(Math.min(...last));
    last[row] = px;
    return { ...x, row };
  });
}

function densityBins(items, X, px) {
  const bins = new Map();
  items.forEach(x => { const k = Math.floor(X(x.pm) / px) * px; bins.set(k, (bins.get(k) || 0) + 1); });
  return [...bins.entries()];
}

/** A grade shape at (x, y) inside the SVG. */
function GradeAt({ g, x, y, s }) {
  const h = s / 2;
  const cls = `ld-grade ld-grade--${(g || "Advisory").toLowerCase()}`;
  if (g === "Critical") return <path className={cls} d={`M${x} ${y - h}L${x + h} ${y}L${x} ${y + h}L${x - h} ${y}Z`} />;
  if (g === "Major") return <path className={cls} d={`M${x} ${y - h}L${x + h} ${y + h}L${x - h} ${y + h}Z`} />;
  if (g === "Minor") return <circle className={cls} cx={x} cy={y} r={h * 0.9} />;
  return <rect className={cls} x={x - h} y={y - 1.6} width={s} height={3.2} />;
}

/** LND-16: the structures in the window as a table (screen-reader equivalent of the symbols). */
function WindowTable({ rows, a, b, onSelect, data }) {
  return (
    <div className="table-wrap ld-table">
      <table className="table compact">
        <caption>{`Structures shown, ${chainageRange(a, b)}: ${rows.length}`}</caption>
        <thead><tr><th scope="col">Design chainage</th><th scope="col">Type</th><th scope="col">State</th><th scope="col">First source</th></tr></thead>
        <tbody>
          {rows.map(s => (
            <tr key={s.id}>
              <td><button type="button" className="btn btn-link" onClick={() => onSelect(s)}><Ch m={s.m} /></button></td>
              <td>{s.label}</td>
              <td><Sym state={s.st} />{s.al}</td>
              <td><RefLink refs={data.refs} id={s.src[0]?.ref} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** LND-17: structures with no design chainage, with the reason and the source. */
function Unplaced({ rows, data, onSelect }) {
  return (
    <div className="table-wrap ld-table">
      <table className="table compact">
        <caption>{`Not placed on the Line Diagram (${rows.length})`}</caption>
        <thead><tr><th scope="col">Existing chainage</th><th scope="col">Type</th><th scope="col">Reason</th><th scope="col">Source</th></tr></thead>
        <tbody>
          {rows.map(s => (
            <tr key={s.id}>
              <td><button type="button" className="btn btn-link" onClick={() => onSelect(s)}><Ch m={s.ex} existing /></button></td>
              <td>{s.label}</td>
              <td>{s.unplaced}</td>
              <td><RefLink refs={data.refs} id={s.src[0]?.ref} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
