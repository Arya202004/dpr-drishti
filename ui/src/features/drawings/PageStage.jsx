/**
 * @module   features/drawings/PageStage
 * @layer    ui
 * @stability stable
 *
 * The pan/zoom canvas for one document page with observation pins overlaid at their evidence location.
 * Pins with a bounding box are outlined on the page; pins without one appear as page-level chips (the evidence is
 * on this page but its exact spot is unknown). Includes zoom buttons, an on-screen d-pad (non-drag alternative),
 * a minimap and fit-to-page. Keyboard: arrows pan, + / - zoom, 0 fits.
 *
 * Props: {docid, page, pins, hot, onHot, onOpen}. `pins` are `/drawing-pins` pins:
 * {finding_id, severity, title, bbox:[x0,y0,x1,y1]|null, role, value}.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "../../app/ui";
import { sevVar } from "../charts/severity";
import { SevGlyph } from "../charts/shared";
import { pageImage } from "./pageImage";
import { usePanZoom } from "./usePanZoom";

/** Track an element's content box size. */
function useSize(ref) {
  const [size, setSize] = useState({ w: 0, h: 0 });
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

export default function PageStage({ docid, page, pins, hot, onHot, onOpen }) {
  const stage = useRef(null);
  const view = useSize(stage);
  const [img, setImg] = useState({ src: null, ar: 1.414, err: "" });
  useEffect(() => {
    let live = true;
    setImg(i => ({ ...i, src: null, err: "" }));
    pageImage(docid, page, 1500, true).then(src => {
      const im = new Image();
      im.onload = () => live && setImg({ src, ar: im.naturalHeight / im.naturalWidth, err: "" });
      im.src = src;
    }, e => live && setImg({ src: null, ar: 1.414, err: String(e.message || e) }));
    return () => { live = false; };
  }, [docid, page]);

  const world = useMemo(() => {
    if (!view.w || !view.h) return null;
    const w = Math.min(view.w - 16, (view.h - 16) / img.ar);
    return { w, h: w * img.ar };
  }, [view.w, view.h, img.ar]);
  const pz = usePanZoom(world, view);
  const wheel = useRef(pz.onWheel);
  wheel.current = pz.onWheel;
  useEffect(() => {
    const el = stage.current;
    const h = e => wheel.current(e);
    el.addEventListener("wheel", h, { passive: false });
    return () => el.removeEventListener("wheel", h);
  }, []);
  const boxed = pins.filter(p => p.bbox), loose = pins.filter(p => !p.bbox);
  const pct = v => `${(v * 100).toFixed(3)}%`;

  return (
    <div className="dv-stage-wrap">
      {loose.length > 0 && (
        <div className="dv-chips" role="group" aria-label="Observations on this page without an exact location">
          <span className="viz-label">On this page, exact spot unknown:</span>
          {loose.slice(0, 4).map((p, i) => (
            <button key={`${p.finding_id}-${i}`} type="button" onClick={() => onOpen(p)} onMouseEnter={() => onHot(p.finding_id)} onMouseLeave={() => onHot(null)}>
              <SevGlyph sev={p.severity} size={14} /> <span className="t">{p.finding_id}: {p.title}</span>
            </button>
          ))}
          {loose.length > 4 && <button type="button" disabled>+{loose.length - 4} more on this page</button>}
        </div>
      )}
      <div ref={stage} className="dv-stage" tabIndex={0} role="application" aria-label={`Page ${page}. Arrow keys pan, plus and minus zoom, 0 fits the page.`} {...pz.bind}>
        {world && img.src && (
          <div className={`dv-world ${pz.smooth ? "smooth" : ""}`} style={{ width: world.w, height: world.h, transform: `translate(${pz.t.x}px, ${pz.t.y}px) scale(${pz.t.s})`, "--inv": 1 / pz.t.s }}>
            <img src={img.src} alt={`Rendered page ${page}`} draggable={false} />
            {boxed.map((p, i) => (
              <button key={`${p.finding_id}-${i}`} type="button" data-pin className={`dv-pin ${hot === p.finding_id ? "hot" : ""}`}
                style={{ left: pct(p.bbox[0]), top: pct(p.bbox[1]), width: pct(Math.max(0.01, p.bbox[2] - p.bbox[0])), height: pct(Math.max(0.008, p.bbox[3] - p.bbox[1])), "--pc": sevVar(p.severity) }}
                aria-label={`${p.severity} observation ${p.finding_id}: ${p.title}`} onClick={() => onOpen(p)}
                onMouseEnter={() => onHot(p.finding_id)} onMouseLeave={() => onHot(null)} onFocus={() => onHot(p.finding_id)} onBlur={() => onHot(null)}>
                <span className="badge-pin"><SevGlyph sev={p.severity} size={13} /> {p.finding_id}</span>
              </button>
            ))}
          </div>
        )}
        {!img.src && !img.err && <div className="dv-msg" role="status">Rendering page {page}...</div>}
        {img.err && <div className="dv-msg" role="alert">This page could not be shown ({img.err.slice(0, 80)}). Observations for it are listed beside the viewer.</div>}
        <div className="dv-ctl" onPointerDown={e => e.stopPropagation()}>
          <button type="button" className="viz-btn" aria-label="Zoom in" onClick={() => pz.zoomBy(1.4)}>+</button>
          <button type="button" className="viz-btn" aria-label="Zoom out" onClick={() => pz.zoomBy(1 / 1.4)}>&minus;</button>
          <button type="button" className="viz-btn" aria-label="Fit page to view" onClick={pz.fit}><Icon name="scan" size={18} /></button>
        </div>
        {pz.t.s > 1.05 && (
          <div className="dv-dpad" role="group" aria-label="Pan" onPointerDown={e => e.stopPropagation()}>
            <button type="button" className="viz-btn u" aria-label="Pan up" onClick={() => pz.panBy(0, 120)}>&uarr;</button>
            <button type="button" className="viz-btn l" aria-label="Pan left" onClick={() => pz.panBy(120, 0)}>&larr;</button>
            <button type="button" className="viz-btn r" aria-label="Pan right" onClick={() => pz.panBy(-120, 0)}>&rarr;</button>
            <button type="button" className="viz-btn d" aria-label="Pan down" onClick={() => pz.panBy(0, -120)}>&darr;</button>
          </div>
        )}
        {world && img.src && pz.t.s > 1.05 && (
          <div className="dv-mini" aria-hidden="true">
            <img src={img.src} alt="" />
            <i style={{ left: pct(Math.max(0, -pz.t.x / (world.w * pz.t.s))), top: pct(Math.max(0, -pz.t.y / (world.h * pz.t.s))),
              width: pct(Math.min(1, view.w / (world.w * pz.t.s))), height: pct(Math.min(1, view.h / (world.h * pz.t.s))) }} />
          </div>
        )}
      </div>
    </div>
  );
}
