/**
 * @module   features/corridor/Road3D
 * @layer    ui
 * @stability stable
 *
 * 3D view of the Corridor (COPY_DECK B7.3 "Road Preview", mockup 08): the proposed road as the documents describe it
 * at the chosen chainage, with what sits within the chosen window. Loaded as its own chunk only when the 3D view (or
 * the close-up in the selected-structure card) opens; drawn on a 2D canvas by renderer3d.js (no WebGL, no library).
 *
 *   default  <Road3DView data ix observations rid sel centre half vp onSelect onOpen />
 *            headline, the 3D stage with HTML callouts (each callout's source is a SourceRef), legend, and three
 *            cards: close-up of the selection, cross-section at the centre, "Within +/- n m" list.
 *   named    <CloseUp data ix s height />   the small oblique close-up used in the Corridor side card.
 *
 * Moving the centre animates the camera along the road (app/motion.js tween; instant under reduced motion).
 * Everything drawn says where it comes from: widths from the TCS sheets, positions from the register; heights and
 * the FOB form are schematic and labelled so; ground outside the formation has no terrain data (RPV-09).
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "../../app/components";
import { chainage, metres } from "../../app/format";
import { tween } from "../../app/motion";
import { GradeGlyph, ObsLink, RefLink, StateWords, Sym } from "./parts";
import { STATE_SHORT, gradeOf, kind, obsHere } from "./model";
import { buildScene, sectionParts } from "./scene3d";
import { project, render } from "./renderer3d";

/** Material colours of the 3D legend; state colours come from the tokens (read once per mount). */
function palette(el) {
  const cs = getComputedStyle(el || document.documentElement);
  const v = (n, d) => (cs.getPropertyValue(n) || "").trim() || d;
  return {
    sky: "#F7F8F9", ground: "#E6E9E1", prow: "#EEEDE6", water: "#B9D0DE", slopeL: "#D8CDB8", slopeR: "#CDBFA5",
    carriageway: "#3E4349", paved: "#7E868E", earthen: "#CDBB98", footpath: "#DAD5C8", median: "#9FA6AD",
    barrier: "#B9BEC3", barrier2: "#C9CDD1", barrierTop: "#E4E6E8", opening: "#3E4349", apron: "#C9CDD1", deck: "#C4C9CE",
    steel: "#8F98A1", steelTop: "#AEB5BC", steelSide: "#7E878F", edge: "#5B6068",
    diff: v("--review", "#A0467A"), ink: v("--ink", "#1A2027"), ink2: v("--ink-2", "#4A5561"), line: v("--ink-2", "#4A5561"),
    mono: v("--font-mono", "monospace"),
  };
}

function useSize(ref) {
  const [size, setSize] = useState({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    setSize({ w: el.clientWidth, h: el.clientHeight });
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

/** Animated centre: follows `centre` with a camera move along the road. */
function useAnimatedCentre(centre) {
  const [c, setC] = useState(centre);
  const cur = useRef(centre);
  useEffect(() => {
    const stop = tween(cur.current, centre, v => { cur.current = v; setC(v); });
    return stop;
  }, [centre]);
  return c;
}

/** Callout layout: the left half of the anchors in a left column, the rest on the right, by height, never overlapping. */
function layout(items, W, H, boxW) {
  const byX = [...items].sort((p, q) => p.p[0] - q.p[0]);
  const left = byX.slice(0, Math.ceil(byX.length / 2)), right = byX.slice(Math.ceil(byX.length / 2));
  const place = (list, x) => {
    list.sort((p, q) => p.p[1] - q.p[1]);
    let y = 14;
    return list.map(it => {
      const top = Math.max(y, Math.min(H - it.h - 8, it.p[1] - it.h / 2 - 60));
      y = top + it.h + 8;
      return { ...it, x, y: top };
    });
  };
  return [...place(left, 12), ...place(right, W - boxW - 12)];
}

export default function Road3DView({ data, ix, observations, rid, sel, centre, half, vp, onSelect, onOpen }) {
  const stage = useRef(null);
  const canvas = useRef(null);
  const { w, h } = useSize(stage);
  const c = useAnimatedCentre(centre);
  const pal = useMemo(() => palette(), []);
  const built = useMemo(() => buildScene({ data, ix, centre: c, half, sel, palette: pal }), [data, ix, c, half, sel, pal]);
  useEffect(() => { if (canvas.current && w && h) render(canvas.current, built.scene, vp); }, [built, vp, w, h]);
  const selS = sel ? ix.byId.get(sel) : null;
  const a = centre - half, b = centre + half;
  const here = obsHere(observations, data, a, b, built.sections);
  const located = Object.entries(data.obs_ch || {}).filter(([, m]) => m >= a && m <= b).map(([id, m]) => ({ o: ix.obs.get(id), m })).filter(x => x.o);

  // callouts: selection, ghosts, section change, PROW, formation, located observations, nearest structures
  const BOX = 250;
  const callouts = useMemo(() => {
    if (!w || !h) return [];
    const pick = [];
    const nearest = built.anchors.filter(x => x.type === "structure" && !x.selected).sort((p, q) => Math.abs(p.at[2]) - Math.abs(q.at[2])).slice(0, 3);
    built.anchors.forEach(x => { if (x.type !== "structure" || x.selected || nearest.includes(x)) pick.push(x); });
    located.forEach(({ o, m }) => pick.push({ id: `o${o.id}`, type: "obs", o, at: [0, 1.6, m - c] }));
    const items = pick
      .map(x => ({ ...x, p: project(built.scene, vp, w, h, x.at), h: x.type === "obs" ? 28 : x.type === "ghost" ? 60 : 42 }))
      .filter(x => x.p[2] > 0 && x.p[0] > -40 && x.p[0] < w + 40 && x.p[1] > -40 && x.p[1] < h + 40);
    return layout(items, w, h, BOX);
  }, [built, vp, w, h, located.length]); // eslint-disable-line react-hooks/exhaustive-deps

  const diffs = selS ? selS.src.filter(x => x.facet === "proposed" && x.m != null && Math.abs(x.m - selS.m) > 2) : [];
  const cur = built.current;
  const curSec = cur ? sectionParts(data.sections?.[cur.tcs]) : null;
  const usedSecs = built.sections.map(t => ({ t, ref: data.sections?.[t]?.ref })).filter(x => x.ref);

  return (
    <>
      <section className="cor-panel r3" aria-labelledby="r3-h">
        <div className="r3-head">
          <div>
            <h2 id="r3-h" className="cor-h2 r3-title">What the proposed road looks like at {chainage(centre)}, and what sits within &plusmn;{half} m</h2>
            {selS && diffs.length ? (
              <p className="r3-sub"><Sym state={selS.st} /> {selS.label} placed {metres(Math.abs(diffs[0].m - selS.m))} apart: {selS.src[0].doc} <b className="cor-ch">{chainage(selS.m).replace("Km ", "")}</b> {diffs[0].doc} <b className="cor-ch cor-ch--diff">{chainage(diffs[0].m).replace("Km ", "")}</b></p>
            ) : <p className="r3-sub cor-meta">Proposed design, from the documents.</p>}
          </div>
          <div className="r3-links">
            <button type="button" className="btn btn-link" onClick={() => onOpen("line", centre)}>Line Diagram here</button>
            <button type="button" className="btn btn-link" onClick={() => onOpen("map", centre)}>Map here</button>
          </div>
        </div>
        <div className="r3-stage" ref={stage}>
          <canvas ref={canvas} className="r3-canvas" role="img"
            aria-label={`3D view of the proposed road from ${chainage(a)} to ${chainage(b)}: ${built.inWindow.length} structures, cross-section ${cur ? cur.tcs : "not stated"}. The callouts list the same items.`} />
          <svg className="r3-leaders" width={w} height={h} aria-hidden="true">
            {callouts.map(x => {
              const ex = x.x < w / 2 ? x.x + BOX : x.x;
              return <line key={x.id} className={x.type === "ghost" ? "is-ghost" : ""} x1={x.p[0]} y1={x.p[1]} x2={ex} y2={x.y + x.h / 2} />;
            })}
            {callouts.map(x => <circle key={`d${x.id}`} cx={x.p[0]} cy={x.p[1]} r={2.4} className={x.type === "ghost" ? "is-ghost" : ""} />)}
          </svg>
          {callouts.map(x => <Callout key={x.id} x={x} box={BOX} data={data} rid={rid} onSelect={onSelect} />)}
        </div>
        <div className="r3-legend">
          <span><i className="r3-sw r3-sw--cw" />Carriageway</span><span><i className="r3-sw r3-sw--ps" />Paved shoulder</span>
          <span><i className="r3-sw r3-sw--es" />Earthen shoulder</span><span><i className="r3-sw r3-sw--fp" />Footpath-cum-drain</span>
          <span><i className="r3-dash" />PROW line</span><span><i className="r3-ghost" />Position in another source</span>
          <span className="r3-legend__src">
            Widths: {usedSecs.map((x, i) => <span key={x.t}>{i ? " " : ""}{x.t} <RefLink refs={data.refs} id={x.ref} /></span>)}
            {" "}&middot; heights and FOB form schematic &middot; no terrain data
          </span>
        </div>
        {built.notes.length ? <p className="cor-meta r3-notes">Not stated on the sheets, so not drawn: {built.notes.join("; ")}.</p> : null}
      </section>

      <div className="r3-cards">
        <section className="cor-panel r3-card" aria-labelledby="r3-cu">
          <h3 id="r3-cu" className="cor-h3">Close-up: {selS ? selS.label : "no structure selected"}{selS && kind(selS.st) === "diff" ? <span className="r3-cu-state"><Sym state={selS.st} /> {selS.d ? `${metres(selS.d)} between sources` : selS.al}</span> : null}</h3>
          {selS && selS.m != null ? <CloseUp data={data} ix={ix} s={selS} height={250} /> : <p className="cor-meta">Select a structure on the Line Diagram, the map or in the list to see it close up.</p>}
        </section>
        <section className="cor-panel r3-card" aria-labelledby="r3-cs">
          <h3 id="r3-cs" className="cor-h3">Cross-section {cur ? cur.tcs : ""} <span className="cor-meta">m</span>{cur && data.sections?.[cur.tcs] ? <span className="r3-card__ref"><RefLink refs={data.refs} id={data.sections[cur.tcs].ref} /></span> : null}</h3>
          {cur ? <CrossSection band={cur} p={curSec} refs={data.refs} /> : <p className="cor-meta">No cross-section is stated at {chainage(centre)}.</p>}
        </section>
        <section className="cor-panel r3-card" aria-labelledby="r3-wi">
          <h3 id="r3-wi" className="cor-h3">Within &plusmn;{half} m</h3>
          <table className="r3-list">
            <caption className="visually-hidden">Structures and section changes within the window</caption>
            <tbody>
              {built.inWindow.map(s => (
                <tr key={s.id} className={s.id === sel ? "is-sel" : ""}>
                  <td className="cor-ch">{chainage(s.m).replace("Km ", "")}</td>
                  <td><button type="button" className="btn btn-link" onClick={() => onSelect(s)}>{s.label}</button></td>
                  <td><StateWords state={s.st} label={s.al} /></td>
                </tr>
              ))}
              {built.anchors.filter(x => x.type === "change").map(x => (
                <tr key={x.id}>
                  <td className="cor-ch">{chainage(x.to.from_m).replace("Km ", "")}</td>
                  <td>{x.from.tcs} to {x.to.tcs}</td>
                  <td><RefLink refs={data.refs} id={x.to.ref} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          <h3 className="cor-h3 r3-obs-h">Observations here <span className="cor-meta">{here.length}</span></h3>
          {here.length ? (
            <ul className="r3-obs">
              {here.map(o => <li key={o.id}><ObsLink rid={rid} o={o} glyph={false} /><GradeGlyph grade={gradeOf(o)} /><span className="r3-obs__t" title={o.title}>{o.title}</span></li>)}
            </ul>
          ) : <p className="cor-meta">No observation cites this stretch, its structures or its cross-section sheet.</p>}
        </section>
      </div>
    </>
  );
}

function Callout({ x, box, data, rid, onSelect }) {
  const style = { left: x.x, top: x.y, width: box };
  if (x.type === "structure") {
    const s = x.s;
    return (
      <div className={`r3-call${x.selected ? " is-sel" : ""}`} style={style}>
        <button type="button" className="r3-call__t" onClick={() => onSelect(s)}>{s.label} <span className="cor-ch">Km {chainage(s.m).replace("Km ", "")}</span></button>
        <div className="r3-call__s">{kind(s.st) === "ok" ? "Sources agree" : <><Sym state={s.st} /> {s.d ? metres(s.d) : STATE_SHORT[s.st]}</>} &middot; <RefLink refs={data.refs} id={s.src[0]?.ref} short /></div>
      </div>
    );
  }
  if (x.type === "ghost") {
    return (
      <div className="r3-call r3-call--ghost" style={style}>
        <div className="r3-call__t">{x.src.doc}: Km <span className="cor-ch">{chainage(x.src.m).replace("Km ", "")}</span></div>
        <div className="r3-call__s">{metres(Math.abs(x.src.m - x.s.m))} from {x.s.src[0].doc}</div>
        <div className="r3-call__s"><RefLink refs={data.refs} id={x.src.ref} short /></div>
      </div>
    );
  }
  if (x.type === "change") {
    return (
      <div className="r3-call" style={style}>
        <div className="r3-call__t">{x.from.tcs} | {x.to.tcs} <span className="cor-ch">Km {chainage(x.to.from_m).replace("Km ", "")}</span></div>
        <div className="r3-call__s"><RefLink refs={data.refs} id={x.to.ref} short /></div>
      </div>
    );
  }
  if (x.type === "prow" || x.type === "formation") {
    const p = x.seg.sec;
    const val = x.type === "prow" ? p.prow : p.formation;
    const ref = x.type === "prow" ? p.prowRef : p.formationRef;
    if (!val) return null;
    return (
      <div className="r3-call" style={style}>
        <div className="r3-call__t">{x.type === "prow" ? "PROW" : "Formation"} {val.toFixed(2)} m</div>
        <div className="r3-call__s">{x.seg.band.tcs} &middot; <RefLink refs={data.refs} id={ref} short /></div>
      </div>
    );
  }
  if (x.type === "obs") {
    return (
      <div className="r3-call r3-call--obs" style={style}>
        <GradeGlyph grade={gradeOf(x.o)} /> <Link to={`/reviews/${rid}/observations/${x.o.id}`}>{x.o.id}</Link> <span className="r3-call__ot" title={x.o.title}>{x.o.title}</span>
      </div>
    );
  }
  return null;
}

/** The small oblique close-up of one structure (+/- 60 m), with its other-source ghost when there is one. */
export function CloseUp({ data, ix, s, height = 220 }) {
  const box = useRef(null);
  const canvas = useRef(null);
  const { w } = useSize(box);
  const pal = useMemo(() => palette(), []);
  const half = Math.max(60, ...s.src.filter(x => x.m != null && x.facet === "proposed").map(x => Math.abs(x.m - s.m) + 30));
  const built = useMemo(() => buildScene({ data, ix, centre: s.m, half, sel: s.id, palette: pal }), [data, ix, s, half, pal]);
  useEffect(() => { if (canvas.current && w) render(canvas.current, built.scene, "oblique"); }, [built, w]);
  const tags = built.anchors.filter(x => (x.type === "structure" && x.selected) || x.type === "ghost").map(x => ({ ...x, p: project(built.scene, "oblique", w || 1, height, x.at) }));
  return (
    <div className="r3-closeup" ref={box} style={{ height }}>
      <canvas ref={canvas} className="r3-canvas" role="img" aria-label={`Close-up of ${s.label} at ${chainage(s.m)}${tags.length > 1 ? ", with its position in another source dashed" : ""}.`} />
      {tags.filter(t => t.p[2] > 0).map(t => (
        <span key={t.id} className={`r3-tag${t.type === "ghost" ? " r3-tag--ghost" : ""}`} style={{ left: Math.min(Math.max(4, t.p[0] - 50), (w || 200) - 130), top: Math.max(4, t.p[1] - 46) }}>
          {t.type === "ghost" ? `${t.src.doc} ${chainage(t.src.m).replace("Km ", "")}` : `${s.src[0]?.doc || ""} ${chainage(s.m).replace("Km ", "")}`}
        </span>
      ))}
    </div>
  );
}

/** Cross-section at the centre, to scale across, with each width and its source (RPV-05..08). */
function CrossSection({ band, p, refs }) {
  const W = 380, H = 150;
  const parts = [...p.half, ...(p.median ? [{ key: "median", w: p.median, label: "Median", kind: "median", ref: p.medianRef }] : []), ...p.half.slice().reverse()];
  const drawn = parts.reduce((t, x) => t + x.w, 0);
  const span = Math.max(p.prow || drawn, drawn) + 4;
  const k = (W - 20) / span;
  const x0 = W / 2 - (drawn * k) / 2;
  let x = x0;
  const yRoad = 78;
  const outside = (p.half.find(e => e.key === "footpath_drain")?.w || 0) * 2;
  return (
    <div>
      <svg className="r3-xs" viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`${band.tcs} cross-section: ${parts.map(e => `${e.label} ${e.w.toFixed(2)} m`).join(", ")}${p.prow ? `, PROW ${p.prow.toFixed(2)} m` : ""}.`}>
        {p.prow ? (
          <g className="r3-xs__prow">
            <line x1={W / 2 - (p.prow * k) / 2} x2={W / 2 - (p.prow * k) / 2} y1={22} y2={yRoad + 26} />
            <line x1={W / 2 + (p.prow * k) / 2} x2={W / 2 + (p.prow * k) / 2} y1={22} y2={yRoad + 26} />
            <text x={W / 2} y={16} textAnchor="middle">PROW {p.prow.toFixed(2)}</text>
          </g>
        ) : null}
        <path className="r3-xs__emb" d={`M${x0 - 24} ${yRoad + 26} L${x0} ${yRoad + 6} L${x0 + drawn * k} ${yRoad + 6} L${x0 + drawn * k + 24} ${yRoad + 26}Z`} />
        {parts.map((e, i) => {
          const r = <rect key={i} className={`r3-xs__p r3-xs__p--${e.kind}`} x={x} y={yRoad} width={e.w * k} height={6} />;
          const label = e.kind === "carriageway" || e.kind === "median"
            ? <text key={`t${i}`} x={x + (e.w * k) / 2} y={yRoad - 8} textAnchor="middle">{e.w.toFixed(2)}</text>
            : <text key={`t${i}`} x={x + (e.w * k) / 2} y={yRoad + (e.kind === "paved" ? 20 : 34)} textAnchor="middle">{e.w.toFixed(2)}</text>;
          x += e.w * k;
          return [r, label];
        })}
        {p.formation ? <text className="r3-xs__f" x={W / 2} y={H - 10} textAnchor="middle">Formation {p.formation.toFixed(2)}</text> : null}
      </svg>
      <p className="cor-meta r3-xs__note">
        {band.tcs}: {band.description}. <RefLink refs={refs} id={band.ref} />
        {p.formation && Math.abs(drawn - outside - p.formation) > 0.01 ? <> Widths drawn add to {(drawn - outside).toFixed(2)} m; the sheet states formation {p.formation.toFixed(2)} m.</> : null}
        {outside ? <> Plus {(outside / 2).toFixed(2)} m footpath-cum-drain each side, {(drawn).toFixed(2)} m in all.</> : null}
        {p.missing.length ? <> Not stated: {p.missing.join(", ").toLowerCase()}.</> : null}
      </p>
    </div>
  );
}

