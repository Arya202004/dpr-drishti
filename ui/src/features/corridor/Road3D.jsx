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
 * Observations are called out at the placement the server computed (`o.chainage`) with the SourceRef that states it.
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Ch, GradeMark, Link, ObsLink } from "../../app/components";
import { chainage, chainageShort, metres } from "../../app/format";
import { gradeOf } from "../../app/grades";
import { t } from "../../app/i18n";
import { tween } from "../../app/motion";
import { PlacedRef, RefLink, StateWords, Sym } from "./parts";
import { kind, obsHere, placedSpan } from "./model";
import { stateShort } from "./strings";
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

/**
 * The 3D view (see module header).
 * @param {{data: object, ix: object, observations: object[], rid: string, sel?: string, centre: number, half: number,
 *          vp: string, onSelect: Function, onOpen: Function}} props
 * @returns {JSX.Element}
 */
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
  const located = observations.map(o => ({ o, span: placedSpan(o) }))
    .filter(x => x.span && x.span[1] >= a && x.span[0] <= b)
    .map(x => ({ o: x.o, m: Math.max(a, Math.min(b, x.span[0])) }));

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
  const usedSecs = built.sections.map(tcs => ({ t: tcs, ref: data.sections?.[tcs]?.ref })).filter(x => x.ref);

  return (
    <>
      <section className="cor-panel r3" aria-labelledby="r3-h">
        <div className="r3-head">
          <div>
            <h2 id="r3-h" className="cor-h2 r3-title">{t("RPV-01", { ch: chainage(centre), half })}</h2>
            {selS && diffs.length ? (
              <p className="r3-sub"><Sym state={selS.st} /> {t("RPV-31", { label: selS.label, d: metres(Math.abs(diffs[0].m - selS.m)) })} {selS.src[0].doc} <Ch m={selS.m} strong /> {diffs[0].doc} <Ch m={diffs[0].m} strong className="ch--diff" /></p>
            ) : <p className="r3-sub cor-meta">{t("RPV-02")}</p>}
          </div>
          <div className="r3-links">
            <button type="button" className="btn btn-link" onClick={() => onOpen("line", centre)}>{t("RPV-20")}</button>
            <button type="button" className="btn btn-link" onClick={() => onOpen("map", centre)}>{t("RPV-21")}</button>
          </div>
        </div>
        <div className="r3-stage" ref={stage}>
          <canvas ref={canvas} className="r3-canvas" role="img"
            aria-label={t("RPV-32", { a: chainage(a), b: chainage(b), n: built.inWindow.length, tcs: cur ? cur.tcs : t("LND-35") })} />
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
          <span><i className="r3-sw r3-sw--cw" />{t("RPV-06c")}</span><span><i className="r3-sw r3-sw--ps" />{t("RPV-06p")}</span>
          <span><i className="r3-sw r3-sw--es" />{t("RPV-06e")}</span><span><i className="r3-sw r3-sw--fp" />{t("RPV-06f")}</span>
          <span><i className="r3-dash" />{t("RPV-06w")}</span><span><i className="r3-ghost" />{t("RPV-06g")}</span>
          <span className="r3-legend__src">
            {t("RPV-22")} {usedSecs.map((x, i) => <span key={x.t}>{i ? " " : ""}{x.t} <RefLink refs={data.refs} id={x.ref} /></span>)}
            {" "}&middot; {t("RPV-09")}
          </span>
        </div>
        {built.notes.length ? <p className="cor-meta r3-notes">{t("RPV-23", { list: built.notes.join("; ") })}</p> : null}
      </section>

      <div className="r3-cards">
        <section className="cor-panel r3-card" aria-labelledby="r3-cu">
          <h3 id="r3-cu" className="cor-h3">{t("RPV-24", { label: selS ? selS.label : t("RPV-24n") })}{selS && kind(selS.st) === "diff" ? <span className="r3-cu-state"><Sym state={selS.st} /> {selS.d ? t("RPV-24b", { d: metres(selS.d) }) : selS.al}</span> : null}</h3>
          {selS && selS.m != null ? <CloseUp data={data} ix={ix} s={selS} height={250} /> : <p className="cor-meta">{t("RPV-24s")}</p>}
        </section>
        <section className="cor-panel r3-card" aria-labelledby="r3-cs">
          <h3 id="r3-cs" className="cor-h3">{t("RPV-25", { tcs: cur ? cur.tcs : "" })} <span className="cor-meta">m</span>{cur && data.sections?.[cur.tcs] ? <span className="r3-card__ref"><RefLink refs={data.refs} id={data.sections[cur.tcs].ref} /></span> : null}</h3>
          {cur ? <CrossSection band={cur} p={curSec} refs={data.refs} /> : <p className="cor-meta">{t("RPV-25n", { ch: chainage(centre) })}</p>}
        </section>
        <section className="cor-panel r3-card" aria-labelledby="r3-wi">
          <h3 id="r3-wi" className="cor-h3">{t("RPV-26", { half })}</h3>
          <table className="r3-list">
            <caption className="visually-hidden">{t("RPV-26c")}</caption>
            <tbody>
              {built.inWindow.map(s => (
                <tr key={s.id} className={s.id === sel ? "is-sel" : ""}>
                  <td><Ch m={s.m} /></td>
                  <td><button type="button" className="btn btn-link" onClick={() => onSelect(s)}>{s.label}</button></td>
                  <td><StateWords state={s.st} label={s.al} /></td>
                </tr>
              ))}
              {built.anchors.filter(x => x.type === "change").map(x => (
                <tr key={x.id}>
                  <td><Ch m={x.to.from_m} /></td>
                  <td>{t("RPV-27", { a: x.from.tcs, b: x.to.tcs })}</td>
                  <td><RefLink refs={data.refs} id={x.to.ref} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          <h3 className="cor-h3 r3-obs-h">{t("RPV-28")} <span className="cor-meta">{here.length}</span></h3>
          {here.length ? (
            <ul className="r3-obs">
              {here.map(o => <li key={o.id}><ObsLink rid={rid} id={o.id} title={o.title} /><GradeMark grade={gradeOf(o)} bare /><span className="r3-obs__t" title={o.title}>{o.title}</span>{o.chainage ? <> <PlacedRef o={o} /></> : null}</li>)}
            </ul>
          ) : <p className="cor-meta">{t("RPV-28n")}</p>}
        </section>
      </div>
    </>
  );
}

/** One HTML callout of the 3D stage (structure, ghost position, section change, PROW / formation or observation). */
function Callout({ x, box, data, rid, onSelect }) {
  const style = { left: x.x, top: x.y, width: box };
  if (x.type === "structure") {
    const s = x.s;
    return (
      <div className={`r3-call${x.selected ? " is-sel" : ""}`} style={style}>
        <button type="button" className="r3-call__t" onClick={() => onSelect(s)}>{s.label} <Ch m={s.m} /></button>
        <div className="r3-call__s">{kind(s.st) === "ok" ? t("RPV-29") : <><Sym state={s.st} /> {s.d ? metres(s.d) : stateShort(s.st)}</>} &middot; <RefLink refs={data.refs} id={s.src[0]?.ref} short /></div>
      </div>
    );
  }
  if (x.type === "ghost") {
    return (
      <div className="r3-call r3-call--ghost" style={style}>
        <div className="r3-call__t">{x.src.doc}: <Ch m={x.src.m} /></div>
        <div className="r3-call__s">{t("RPV-30", { d: metres(Math.abs(x.src.m - x.s.m)), doc: x.s.src[0].doc })}</div>
        <div className="r3-call__s"><RefLink refs={data.refs} id={x.src.ref} short /></div>
      </div>
    );
  }
  if (x.type === "change") {
    return (
      <div className="r3-call" style={style}>
        <div className="r3-call__t">{x.from.tcs} | {x.to.tcs} <Ch m={x.to.from_m} /></div>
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
        <div className="r3-call__t">{x.type === "prow" ? "PROW" : t("RPV-34")} {val.toFixed(2)} m</div>
        <div className="r3-call__s">{x.seg.band.tcs} &middot; <RefLink refs={data.refs} id={ref} short /></div>
      </div>
    );
  }
  if (x.type === "obs") {
    return (
      <div className="r3-call r3-call--obs" style={style}>
        <GradeMark grade={gradeOf(x.o)} bare /> <Link to={`/reviews/${rid}/observations/${x.o.id}`}>{x.o.id}</Link> <PlacedRef o={x.o} /> <span className="r3-call__ot" title={x.o.title}>{x.o.title}</span>
      </div>
    );
  }
  return null;
}

/**
 * The small oblique close-up of one structure (+/- 60 m), with its other-source ghost when there is one.
 * @param {{data: object, ix: object, s: object, height?: number}} props
 * @returns {JSX.Element}
 */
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
      <canvas ref={canvas} className="r3-canvas" role="img" aria-label={t(tags.length > 1 ? "RPV-33g" : "RPV-33", { label: s.label, ch: chainage(s.m) })} />
      {tags.filter(tg => tg.p[2] > 0).map(tg => (
        <span key={tg.id} className={`r3-tag${tg.type === "ghost" ? " r3-tag--ghost" : ""}`} style={{ left: Math.min(Math.max(4, tg.p[0] - 50), (w || 200) - 130), top: Math.max(4, tg.p[1] - 46) }}>
          {tg.type === "ghost" ? `${tg.src.doc} ${chainageShort(tg.src.m)}` : `${s.src[0]?.doc || ""} ${chainageShort(s.m)}`}
        </span>
      ))}
    </div>
  );
}

/** Cross-section at the centre, to scale across, with each width and its source (RPV-05..08). */
function CrossSection({ band, p, refs }) {
  const W = 380, H = 150;
  const parts = [...p.half, ...(p.median ? [{ key: "median", w: p.median, label: t("RPV-06m"), kind: "median", ref: p.medianRef }] : []), ...p.half.slice().reverse()];
  const drawn = parts.reduce((sum, x) => sum + x.w, 0);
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
        {p.formation ? <text className="r3-xs__f" x={W / 2} y={H - 10} textAnchor="middle">{t("RPV-34")} {p.formation.toFixed(2)}</text> : null}
      </svg>
      <p className="cor-meta r3-xs__note">
        {band.tcs}: {band.description}. <RefLink refs={refs} id={band.ref} />
        {p.formation && Math.abs(drawn - outside - p.formation) > 0.01 ? <> {t("RPV-07", { a: (drawn - outside).toFixed(2), b: p.formation.toFixed(2) })}</> : null}
        {outside ? <> {t("RPV-07f", { w: (outside / 2).toFixed(2), all: drawn.toFixed(2) })}</> : null}
        {p.missing.length ? <> {t("RPV-08", { list: p.missing.join(", ").toLowerCase() })}</> : null}
      </p>
    </div>
  );
}

