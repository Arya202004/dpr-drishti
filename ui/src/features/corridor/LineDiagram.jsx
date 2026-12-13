/**
 * @module   features/corridor/LineDiagram
 * @layer    ui
 * @stability stable
 *
 * The Line Diagram (COPY_DECK B7.1, VIZ_SPEC 5): one ruler of the whole corridor with every data type at its
 * chainage - whole-corridor strip with realignment and bypass hatched, chainage ruler, cross-section (TCS) bands,
 * structures on three lanes with their agreement symbol, right of way (land lens), detected signs, observations by
 * grade at the one placement the server computed (`o.chainage`, with the SourceRef that states it; the count of
 * observations not placed is shown, the same number as the Overview) and drawing-sheet coverage. It is the navigation spine: its selection and cursor drive the map, the 3D view
 * and the Sheet view through the URL.
 *
 * Props: {data, ix, observations, rid, sel, ch, axis, lens, compact, onSelect(s), onCursor(m), onOpen(view, m)}
 *   axis "design" | "existing" (COR-06: existing items without a conversion are drawn dashed)
 *   compact  map / sheet views: no sheets, signs or land tracks
 *
 * Interaction: drag pans, Ctrl + wheel zooms, buttons zoom; keyboard on the plot: arrows pan, + and - zoom,
 * [ and ] previous / next structure, Home / End. The structure symbols are one tab stop (roving tabindex): arrow keys
 * move between them, Enter selects. Hover or focus on a symbol shows the structure card; click selects.
 * The track state follows the role lens and is reset when the lens changes (Act as, B3).
 * A selection outside the window scrolls the strip to it (app/motion.js tween; instant under reduced motion).
 * Budget: at most about 400 symbols (grouped per 14 px when more than 12 km are shown).
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Ch, GradeMark, Link } from "../../app/components";
import { chainage, chainageRange, chainageShort, metres } from "../../app/format";
import { GRADES, gradeOf } from "../../app/grades";
import { t } from "../../app/i18n";
import { tween } from "../../app/motion";
import StructureCard from "./StructureCard";
import { PlacedRef, RefLink, Sym } from "./parts";
import { SYMBOL, bandAt, clampWindow, kind, placedSpan, step, toDesign, toExisting, worst } from "./model";
import { classShort, classTitle, stateShort } from "./strings";

const LBL = 200;           // label column (px)
const RPAD = 18;
const H = { over: 62, ruler: 40, band: 36, lane: 34, land: 38, signs: 26, obs: 54, sheets: 30, cursor: 26 };
const TRACKS = [["cross", "LND-03"], ["structures", "LND-05"], ["observations", "LND-09"], ["sheets", "LND-10"], ["signs", "LND-08"], ["land", "LND-23"]];
const LANE_IDS = ["LND-30", "LND-30g", "LND-30c"];

const niceStep = span => [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000].find(s => span / s <= 8) || 10000;
const initialTracks = (lens, compact) => ({ ...(lens?.tracks || {}), ...(compact ? { sheets: false, signs: false, land: false } : {}) });

/**
 * The Line Diagram of a review's corridor.
 * @param {{data: object, ix: object, observations: object[], rid: string, sel?: string, ch?: number, axis: string,
 *          lens?: object, all?: boolean, compact?: boolean, onSelect: Function, onCursor: Function, onOpen: Function}} props
 * @returns {JSX.Element}
 */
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
  const [tracks, setTracks] = useState(() => initialTracks(lens, compact));
  const [hover, setHover] = useState(null); // {s, x, y}
  const [panel, setPanel] = useState(null); // "table" | "unplaced"
  const [rove, setRove] = useState(null); // key of the structure symbol holding the tab stop
  const keep = all || !lens ? null : { s: lens.structures && new Set(lens.structures), o: lens.observations && new Set(lens.observations) };
  const lensId = lens ? lens.id : "";
  useEffect(() => { setTracks(initialTracks(lens, compact)); }, [lensId]); // eslint-disable-line react-hooks/exhaustive-deps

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
  const obsList = useMemo(() => observations.map(o => ({ o, span: placedSpan(o) }))
    .filter(x => x.span && (!keep?.o || keep.o.has(x.o.id)))
    .map(x => ({ ...x, pm: P(x.span[0]), pe: P(x.span[1]) }))
    .filter(x => x.pm != null), [observations, existing, keep?.o]); // eslint-disable-line react-hooks/exhaustive-deps
  const obsNotPlaced = observations.filter(o => !o.chainage).length;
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
    const box = ev.currentTarget.getBoundingClientRect();
    setHover({ s, x: box.left - r.left + box.width / 2, y: box.bottom - r.top + 6 });
  };

  // ---- structure symbols (grouped when zoomed out); one tab stop among them (roving tabindex)
  const laneY = l => rows.structures + 14 + l * H.lane;
  const symbols = [];
  const roveOrder = [];
  const bins = new Map();
  if (tracks.structures) {
    if (grouped) {
      visS.forEach(x => {
        const key = `${x.s.lane}:${Math.floor(X(x.pm) / 14)}`;
        if (!bins.has(key)) bins.set(key, []);
        bins.get(key).push(x);
      });
      bins.forEach(list => {
        const x0 = X(list.reduce((tt, x) => tt + x.pm, 0) / list.length);
        if (list.length === 1) roveOrder.push({ key: list[0].s.id, x: x0 });
        else roveOrder.push({ key: `g${list[0].s.id}`, x: x0 });
      });
    } else visS.forEach(x => roveOrder.push({ key: x.s.id, x: X(x.pm) }));
  }
  roveOrder.sort((p, q) => p.x - q.x);
  const roveKeys = roveOrder.map(r => r.key);
  const tabKey = roveKeys.includes(rove) ? rove : roveKeys.includes(sel) ? sel : roveKeys[0];
  const onRove = (e, key) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return false;
    e.preventDefault();
    e.stopPropagation();
    const i = roveKeys.indexOf(key) + (e.key === "ArrowRight" ? 1 : -1);
    const next = roveKeys[Math.max(0, Math.min(roveKeys.length - 1, i))];
    setRove(next);
    requestAnimationFrame(() => plotRef.current?.querySelector(`[data-rove="${CSS.escape(next)}"]`)?.focus());
    return true;
  };
  if (tracks.structures) {
    if (grouped) {
      bins.forEach(list => {
        const x0 = X(list.reduce((tt, x) => tt + x.pm, 0) / list.length);
        const lane = list[0].s.lane;
        if (list.length === 1) symbols.push(glyph(list[0], x0, laneY(lane)));
        else symbols.push(group(list, x0, laneY(lane)));
      });
    } else visS.forEach(x => symbols.push(glyph(x, X(x.pm), laneY(x.s.lane))));
  }

  function glyph({ s, dashed }, x, yy) {
    const k = kind(s.st);
    const selected = s.id === sel;
    const name = `${s.label}, ${s.m != null ? chainage(s.m) : chainage(s.ex, true)}, ${s.al}${classTitle(s.cls) ? `. ${classTitle(s.cls)}` : ""}`;
    const showLabel = !grouped && span <= 8000 && (s.lane < 2 || k !== "ok");
    return (
      <g key={s.id} transform={`translate(${x.toFixed(1)},${yy})`}>
        <g data-hit="1" className={`ld-glyph ld-glyph--${k}${dashed ? " ld-glyph--dashed" : ""}${selected ? " is-selected" : ""}`}
          tabIndex={s.id === tabKey ? 0 : -1} role="button" aria-label={name} aria-pressed={selected} data-structure={s.id} data-rove={s.id}
          onClick={() => { setRove(s.id); onSelect(s); }}
          onKeyDown={e => { if (onRove(e, s.id)) return; if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); setRove(s.id); onSelect(s); } }}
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
          {showLabel ? <text className="ld-cls" y="19" textAnchor="middle">{classShort(s.cls)}</text> : null}
        </g>
      </g>
    );
  }

  function group(list, x, yy) {
    const w = worst(list.map(x2 => x2.s));
    const m0 = list[0].pm, m1 = list[list.length - 1].pm;
    const nd = list.filter(x2 => kind(x2.s.st) === "diff").length;
    const label = t("LND-14", { n: list.length, a: chainage(m0), b: chainage(m1), k: nd });
    const key = `g${list[0].s.id}`;
    return (
      <g key={key} data-hit="1" data-rove={key} className={`ld-group ld-group--${w}`} transform={`translate(${x.toFixed(1)},${yy})`} tabIndex={key === tabKey ? 0 : -1} role="button"
        aria-label={label} onClick={() => setWin(clampWindow(m0 - 300, m1 + 300, ext))}
        onKeyDown={e => { if (onRove(e, key)) return; if (e.key === "Enter") { e.stopPropagation(); setWin(clampWindow(m0 - 300, m1 + 300, ext)); } }}>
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
  const obsPlaced = placeLabels(obsList.filter(x => (x.pe ?? x.pm) >= a && x.pm <= b), X);
  const legendTitle = existing ? t("LND-21") : t("LND-21d");

  return (
    <section className="cor-panel ld" aria-labelledby="ld-h">
      <div className="ld-head">
        <h2 id="ld-h" className="cor-h2">{t("LND-01")}</h2>
        <span className="cor-meta">
          {t("COR-02", { s: data.structures.length, k: nDiff, d: data.documents_used.length })}
          {data.withheld ? <> &middot; {t("COR-02w", { j: data.withheld })}</> : null}
        </span>
        {!compact ? (
          <fieldset className="ld-tracks">
            <legend className="visually-hidden">{t("LND-11")}</legend>
            {TRACKS.filter(([id]) => id !== "land" || lens?.tracks?.land).map(([id, k]) => (
              <label key={id} className="cor-check">
                <input type="checkbox" checked={Boolean(tracks[id])} onChange={() => setTracks(v => ({ ...v, [id]: !v[id] }))} />{t(k)}
              </label>
            ))}
          </fieldset>
        ) : <span className="ld-tracks" />}
        <div className="ld-zoom">
          <button type="button" className="btn btn-secondary btn-sm" aria-label={t("LND-13i")} onClick={() => zoom(0.5)}>+</button>
          <button type="button" className="btn btn-secondary btn-sm" aria-label={t("LND-13o")} onClick={() => zoom(2)}>&minus;</button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={whole}>{t("LND-13w")}</button>
        </div>
      </div>

      <div className="ld-plot" ref={wrap} style={{ height: total }}>
        {/* track labels (HTML: they carry SourceRefs) */}
        <div className="ld-label" style={{ top: 2 }}>
          <strong>{t("LND-20")}</strong><span>{chainageRange(ext.from_m, ext.to_m)}</span>
        </div>
        <div className="ld-label" style={{ top: rows.ruler + 4 }}><strong>{t("LND-02")}</strong><span>{legendTitle}</span></div>
        {rows.cross != null ? (
          <div className="ld-label" style={{ top: rows.cross + 2 }}><strong>{t("LND-03")}</strong><RefLink refs={data.refs} id={(curBand || bands[0])?.ref} /></div>
        ) : null}
        {rows.structures != null ? (
          <div className="ld-label" style={{ top: rows.structures }}><strong>{t("LND-05")}</strong><span>{t("LND-22")}</span></div>
        ) : null}
        {rows.land != null ? <div className="ld-label" style={{ top: rows.land + 2 }}><strong>{t("LND-23")}</strong><span>{t("LND-23s")}</span></div> : null}
        {rows.signs != null ? <div className="ld-label" style={{ top: rows.signs }}><strong>{t("LND-08")}</strong><span>{t("LND-24")}</span></div> : null}
        {rows.observations != null ? (
          <div className="ld-label" style={{ top: rows.observations + 2 }}><strong>{t("LND-09")}</strong>
            <span>{t("LND-25")}</span><span className="ld-notplaced">{t("LND-32", { n: obsNotPlaced, total: observations.length })}</span></div>
        ) : null}
        {rows.sheets != null ? <div className="ld-label" style={{ top: rows.sheets + 2 }}><strong>{t("LND-10")}</strong><span>{t("LND-26")}</span></div> : null}
        {stretches.filter(r => r.pa != null).map(r => (
          <div key={r.ref} className="ld-stretch-label" style={{ left: (XO(r.pa) + XO(r.pb)) / 2, top: -16 }}>
            {r.kind === "bypass" ? `${t("LND-27")}${r.name ? ` (${r.name})` : ""}` : t("LND-27r")}, <RefLink refs={data.refs} id={r.ref} />
          </div>
        ))}

        <svg ref={plotRef} className="ld-svg" width={width} height={total} role="group" aria-label={t("LND-28", { a: chainage(a), b: chainage(b) })}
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
                  {big ? <text className="ld-km" x={X(m)} y={rows.ruler + 13} textAnchor={X(m) > Rx - 34 ? "end" : X(m) < Lx + 34 ? "start" : "middle"}>{chainageShort(m)}</text> : null}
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
                    aria-label={t("LND-36", { tcs: r.tcs, range: chainageRange(r.from_m, r.to_m), description: r.description })}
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
              {LANE_IDS.map((ln, i) => (
                <g key={ln}>
                  <line className="ld-lane" x1={Lx} x2={Rx} y1={laneY(i)} y2={laneY(i)} />
                  <text className="ld-lane-t" x={Lx - 6} y={laneY(i) + 4} textAnchor="end">{t(ln)}</text>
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
                    {x1 - x0 > 54 ? <text x={(x0 + x1) / 2} y={rows.land + 18} textAnchor="middle">{prow ? metres(Math.round(prow.mm / 1000)) : t("LND-35")}</text> : null}
                  </g>
                );
              })}
            </g>
          ) : null}
          {rows.signs != null ? (
            <g className="ld-signs">
              {span > 1500
                ? densityBins(signs, X, 8).map(([x, n]) => <rect key={x} x={x} y={rows.signs + 22 - Math.min(18, n * 3)} width={7} height={Math.min(18, n * 3)}><title>{t("LND-33", { n })}</title></rect>)
                : signs.map((x, i) => <circle key={i} cx={X(x.pm)} cy={rows.signs + 12} r={3}><title>{t("LND-34", { label: x.label, ch: chainage(x.m), err: x.err || 50 })}</title></circle>)}
            </g>
          ) : null}
          {rows.observations != null ? (
            <g className="ld-obs">
              {obsPlaced.map(x => (
                <g key={x.o.id}>
                  {x.pe != null && x.pe !== x.pm ? <line className="ld-obs-span" x1={X(Math.max(a, x.pm))} x2={X(Math.min(b, x.pe))} y1={rows.observations + 10 + x.row * 16} y2={rows.observations + 10 + x.row * 16} /> : null}
                  <GradeAt g={gradeOf(x.o)} x={X(Math.max(a, x.pm))} y={rows.observations + 10 + x.row * 16} s={11} />
                </g>
              ))}
            </g>
          ) : null}
          {rows.sheets != null ? (
            <g className="ld-sheets">
              {pnp.filter(r => r.pb > a && r.pa < b).map((r, i, arr) => {
                const x0 = X(Math.max(r.pa, a)), x1 = X(Math.min(r.pb, b));
                const prev = arr[i - 1];
                const ov = prev && prev.pb > r.pa ? [X(Math.max(r.pa, a)), X(Math.min(prev.pb, b))] : null;
                return (
                  <g key={r.ref} data-hit="1" className="ld-sheet" role="button" tabIndex={-1} aria-label={t("LND-37", { page: r.page, range: chainageRange(r.from_m, r.to_m) })}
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
              <text x={cursorX} y={bottom + 16} textAnchor="middle">{t("COR-07", { ch: chainage(cursorM), axis: existing ? t("COR-07e") : t("COR-07d") })}</text>
            </g>
          ) : null}
        </svg>
        {/* observation id links and the SourceRef that places each (HTML so they are real links) */}
        {rows.observations != null ? obsPlaced.map(x => (
          <span key={x.o.id} className="ld-obs-link" style={{ left: X(Math.max(a, x.pm)) + 8, top: rows.observations + 1 + x.row * 16 }}>
            <Link to={`/reviews/${rid}/observations/${x.o.id}`} title={`${x.o.id}: ${x.o.title} - ${x.o.chainage.label}`}>{x.o.id}</Link> <PlacedRef o={x.o} />
          </span>
        )) : null}
        {hover ? (
          <div className="ld-tip" role="tooltip" style={{ left: Math.min(Math.max(8, hover.x - 160), width - 340), top: hover.y }}>
            <StructureCard s={hover.s} data={data} ix={ix} rid={rid} compact />
          </div>
        ) : null}
      </div>

      <div className="ld-legend">
        <span><svg width="16" height="10" aria-hidden="true"><rect className="ld-shape-legend" x="1" y="2" width="14" height="6" /></svg>{t("LND-31")}</span>
        <span><svg width="16" height="12" aria-hidden="true"><path className="ld-arch-legend" d="M1 11V5A7 6 0 0 1 15 5V11" /></svg>{t("LND-31g")}</span>
        <span><svg width="10" height="10" aria-hidden="true"><rect className="ld-shape-legend" x="1" y="1" width="8" height="8" /></svg>{t("LND-31c")}</span>
        <span className="cor-meta">{t("LND-31a")}</span>
        {["CH_DIFFERS", "TYPE_DIFFERS", "ONE_SOURCE", "EXISTING_ONLY"].map(st => <span key={st}><Sym state={st} />{stateShort(st)}</span>)}
        <span className="ld-legend__sep" aria-hidden="true">|</span>
        {GRADES.map(g => <span key={g}><GradeMark grade={g} /></span>)}
        <span className="ld-legend__links">
          <button type="button" className="btn btn-link" aria-expanded={panel === "table"} onClick={() => setPanel(p => (p === "table" ? null : "table"))}>{t("LND-16")}</button>
          <button type="button" className="btn btn-link" aria-expanded={panel === "obs"} onClick={() => setPanel(p => (p === "obs" ? null : "obs"))}>{t("LND-17", { n: obsNotPlaced })}</button>
          <button type="button" className="btn btn-link" aria-expanded={panel === "unplaced"} onClick={() => setPanel(p => (p === "unplaced" ? null : "unplaced"))}>{t("LND-17s", { n: unplaced.length })}</button>
        </span>
      </div>
      {panel === "table" ? <WindowTable rows={visS.map(x => x.s)} a={a} b={b} onSelect={onSelect} data={data} /> : null}
      {panel === "obs" ? <ObsPlacement observations={observations} rid={rid} /> : null}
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

/** A grade shape at (x, y) inside the SVG: the same shapes as app/components/Icon (diamond, triangle, circle, dash). */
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
        <caption>{t("LND-16c", { a: chainage(a), b: chainage(b), n: rows.length })}</caption>
        <thead><tr><th scope="col">{t("LND-38")}</th><th scope="col">{t("LND-38t")}</th><th scope="col">{t("LND-38s")}</th><th scope="col">{t("LND-38f")}</th></tr></thead>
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

/** LND-17: observations placed on the corridor (with the SourceRef that states the chainage) and the count not placed. */
function ObsPlacement({ observations, rid }) {
  const placed = observations.filter(o => o.chainage);
  return (
    <div className="table-wrap ld-table">
      <table className="table compact">
        <caption>{`${t("LND-40", { n: placed.length })} · ${t("LND-17", { n: observations.length - placed.length })}`}</caption>
        <thead><tr><th scope="col">{t("LND-39")}</th><th scope="col">{t("LND-39p")}</th><th scope="col">{t("LND-39s")}</th></tr></thead>
        <tbody>
          {placed.map(o => (
            <tr key={o.id}>
              <td><Link to={`/reviews/${rid}/observations/${o.id}`} title={o.title}>{o.id}</Link> <GradeMark grade={gradeOf(o)} bare /></td>
              <td>{o.chainage.label}</td>
              <td><PlacedRef o={o} short={false} /></td>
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
        <caption>{t("LND-17s", { n: rows.length })}</caption>
        <thead><tr><th scope="col">{t("LND-38e")}</th><th scope="col">{t("LND-38t")}</th><th scope="col">{t("LND-38r")}</th><th scope="col">{t("LND-38o")}</th></tr></thead>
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
