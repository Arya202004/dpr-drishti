/**
 * @module   features/drawings/usePanZoom
 * @layer    ui
 * @stability stable
 *
 * Pan/zoom state for the page canvas. Every pointer gesture has a single-pointer, non-drag equivalent
 * (WCAG 2.5.7): wheel / double-click / buttons / keyboard / on-screen d-pad all call the same functions.
 *
 * The "world" is the page at fit-to-container size (scale 1); the transform is translate(x,y) scale(s).
 */
import { useCallback, useEffect, useRef, useState } from "react";

const MIN = 1, MAX = 10;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

/**
 * @param {{w:number,h:number}|null} world Page size at scale 1 (px). @param {{w:number,h:number}} view Container size.
 * @returns {{t:{s:number,x:number,y:number}, smooth:boolean, bind:object, zoomBy:(f:number, cx?:number, cy?:number)=>void,
 *   panBy:(dx:number, dy:number)=>void, onWheel:(e:WheelEvent)=>void, fit:()=>void, zoomTo:(s:number)=>void}}
 */
export function usePanZoom(world, view) {
  const [t, setT] = useState({ s: 1, x: 0, y: 0 });
  const [smooth, setSmooth] = useState(false);
  const timer = useRef(0);
  const drag = useRef(null);

  const limit = useCallback((s, x, y) => {
    if (!world) return { s, x, y };
    const w = world.w * s, h = world.h * s, keep = 80;       // always keep at least 80 px of the page in view
    return { s, x: clamp(x, keep - w, view.w - keep), y: clamp(y, keep - h, view.h - keep) };
  }, [world, view.w, view.h]);

  const centre = useCallback(s => ({ s, x: (view.w - (world?.w || 0) * s) / 2, y: (view.h - (world?.h || 0) * s) / 2 }), [world, view.w, view.h]);
  const animate = fn => { setSmooth(true); clearTimeout(timer.current); fn(); timer.current = setTimeout(() => setSmooth(false), 220); };

  const fit = useCallback(() => animate(() => setT(centre(1))), [centre]);
  useEffect(() => { setT(centre(1)); }, [world, view.w, view.h]);   // eslint-disable-line react-hooks/exhaustive-deps

  const zoomBy = useCallback((f, cx = view.w / 2, cy = view.h / 2, quick = false) => {
    const apply = () => setT(p => {
      const s = clamp(p.s * f, MIN, MAX);
      if (s === MIN) return centre(1);
      return limit(s, cx - ((cx - p.x) * s) / p.s, cy - ((cy - p.y) * s) / p.s);
    });
    quick ? apply() : animate(apply);
  }, [centre, limit, view.w, view.h]);

  const zoomTo = useCallback(s => zoomBy(s / t.s), [zoomBy, t.s]);
  const panBy = useCallback((dx, dy) => animate(() => setT(p => limit(p.s, p.x + dx, p.y + dy))), [limit]);

  const bind = {
    onDoubleClick: e => { const r = e.currentTarget.getBoundingClientRect(); zoomBy(t.s > 1.5 ? 0.01 : 2.2, e.clientX - r.left, e.clientY - r.top); },
    onPointerDown: e => { if (e.button !== 0 || e.target.closest("[data-pin],button")) return; drag.current = { x: e.clientX, y: e.clientY, t }; e.currentTarget.setPointerCapture(e.pointerId); },
    onPointerMove: e => { const d = drag.current; if (!d) return; setT(limit(d.t.s, d.t.x + e.clientX - d.x, d.t.y + e.clientY - d.y)); },
    onPointerUp: () => { drag.current = null; },
    onKeyDown: e => {
      const step = 80, k = e.key;
      const map = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
      if (map[k]) { e.preventDefault(); panBy(...map[k]); }
      else if (k === "+" || k === "=") { e.preventDefault(); zoomBy(1.4); }
      else if (k === "-" || k === "_") { e.preventDefault(); zoomBy(1 / 1.4); }
      else if (k === "0") { e.preventDefault(); fit(); }
    },
  };
  /** Wheel zoom about the cursor. Attach with `addEventListener("wheel", fn, {passive:false})` (React's onWheel is passive). */
  const onWheel = e => {
    e.preventDefault();
    const r = e.currentTarget.getBoundingClientRect();
    zoomBy(e.deltaY < 0 ? 1.18 : 1 / 1.18, e.clientX - r.left, e.clientY - r.top, true);
  };
  return { t, smooth, bind, onWheel, zoomBy, zoomTo, panBy, fit };
}
