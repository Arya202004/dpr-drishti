/**
 * @module   app/Tour
 * @layer    ui
 * @stability stable
 *
 * Guided tour: a spotlight overlay stepping through Upload, Sample, Verify, Decide and Approve. Targets are
 * elements carrying `data-tour="<id>"` (rendered by pages/Home). The pop-over is position-aware: it sits below
 * the target when there is room, otherwise above, otherwise beside it, and never over the sticky header or the
 * target itself. The layer does not block the page (header menus stay usable). Closes on Esc or "Skip tour";
 * arrows move between steps. Remembered in localStorage `tour_done`. Reduced motion: no movement transitions.
 *
 * Exports: default <Tour open onClose/>, tourSeen(), markTourSeen(), useAutoTour(onStart).
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "./ui";

export const STEPS = [
  { id: "upload", title: "Upload", body: "Drop the DPR and its technical schedules here. Your files stay on this server. AI is optional: when it is on, only short text excerpts (never the files, and no page images unless the operator enables that) go to the Gemini model; with AI off nothing is sent." },
  { id: "sample", title: "Or try the sample", body: "No documents handy? One click runs a built-in sample DPR with planted defects so you can see the whole flow." },
  { id: "review", title: "Verify", body: "Each observation is graded Critical, Major, Minor or Advisory with a confidence level. “Insufficient evidence” is a valid outcome." },
  { id: "evidence", title: "Decide", body: "Every claim opens the exact page, table, value and clause it came from. You decide: accept or dismiss." },
  { id: "approval", title: "Approve", body: "A four-level workflow with a tamper-evident activity log. The tool assists - it never approves." },
];
export const tourSeen = () => { try { return localStorage.getItem("tour_done") === "1"; } catch { return true; } };
export const markTourSeen = () => { try { localStorage.setItem("tour_done", "1"); } catch { /* ignore */ } };

/**
 * Start the tour once, only after the page has settled: a quiet 2.2 s after load with no user input.
 * Any click, key press or scroll cancels the automatic start (the officer is already busy); the tour stays
 * available from its button.
 * @param {()=>void} onStart Called when the tour should open.
 */
export function useAutoTour(onStart) {
  useEffect(() => {
    if (tourSeen()) return undefined;
    const evs = ["pointerdown", "keydown", "wheel", "touchstart"];
    const stop = () => clearTimeout(t);
    const t = setTimeout(() => { evs.forEach(e => window.removeEventListener(e, stop)); onStart(); }, 2200);
    evs.forEach(e => window.addEventListener(e, stop, { once: true, passive: true }));
    return () => { clearTimeout(t); evs.forEach(e => window.removeEventListener(e, stop)); };
  }, [onStart]);
}

/**
 * Where to put the pop-over so it never covers the target or the header.
 * @returns {{top:number,left:number}} viewport coordinates.
 */
export function placePop(rect, size, view, topMin) {
  const gap = 14, m = 12, { w: pw, h: ph } = size, { w: vw, h: vh } = view;
  const clampX = x => Math.min(Math.max(m, x), Math.max(m, vw - pw - m));
  if (!rect) return { top: Math.max(topMin, vh / 2 - ph / 2), left: clampX(vw / 2 - pw / 2) };
  if (vh - (rect.y + rect.h) - gap - m >= ph) return { top: rect.y + rect.h + gap, left: clampX(rect.x) };
  if (rect.y - gap - topMin >= ph) return { top: rect.y - ph - gap, left: clampX(rect.x) };
  const top = Math.min(Math.max(topMin, rect.y), vh - ph - m);
  if (rect.x + rect.w + gap + pw <= vw - m) return { top, left: rect.x + rect.w + gap };
  if (rect.x - gap - pw >= m) return { top, left: rect.x - gap - pw };
  return { top: vh - ph - m, left: clampX(vw / 2 - pw / 2) }; // narrow screens: bottom sheet
}

/** @param {{open:boolean, onClose:()=>void}} props */
export default function Tour({ open, onClose }) {
  const [i, setI] = useState(0); const [rect, setRect] = useState(null); const [pos, setPos] = useState({ top: 80, left: 12 }); const pop = useRef(null);
  const step = STEPS[i];
  const finish = useCallback(() => { markTourSeen(); setI(0); onClose(); }, [onClose]);
  const measure = useCallback((scroll) => {
    const el = document.querySelector(`[data-tour="${step.id}"]`);
    if (el && scroll) el.scrollIntoView({ block: "center", behavior: "instant" });
    const r = el ? el.getBoundingClientRect() : null;
    const box = r ? { x: r.left - 8, y: r.top - 8, w: r.width + 16, h: r.height + 16 } : null;
    setRect(box);
    const header = document.querySelector(".app-header")?.getBoundingClientRect().bottom || 0;
    const size = { w: Math.min(360, window.innerWidth - 24), h: pop.current?.offsetHeight || 190 };
    setPos(placePop(box, size, { w: window.innerWidth, h: window.innerHeight }, header + 8));
  }, [step.id]);
  useLayoutEffect(() => { if (open) measure(true); }, [open, measure]);
  useEffect(() => {
    if (!open) return undefined;
    const key = e => { if (e.key === "Escape") finish(); else if (e.key === "ArrowRight") setI(x => Math.min(STEPS.length - 1, x + 1)); else if (e.key === "ArrowLeft") setI(x => Math.max(0, x - 1)); };
    const redo = () => measure(false);
    window.addEventListener("keydown", key); window.addEventListener("resize", redo); window.addEventListener("scroll", redo, { passive: true });
    pop.current && pop.current.focus({ preventScroll: true });
    return () => { window.removeEventListener("keydown", key); window.removeEventListener("resize", redo); window.removeEventListener("scroll", redo); };
  }, [open, finish, measure, i]);
  if (!open) return null;
  return createPortal(<div className="tour-layer">
    {rect ? <div className="tour-spot" style={{ left: rect.x, top: rect.y, width: rect.w, height: rect.h }} /> : <div className="tour-dim" />}
    <div ref={pop} className="tour-pop" role="dialog" aria-label="Guided tour" tabIndex={-1} style={{ top: pos.top, left: pos.left }}>
      <div className="tiny muted">Step {i + 1} of {STEPS.length}</div>
      <h3>{step.title}</h3><p className="small">{step.body}</p>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <Button variant="ghost" size="sm" onClick={finish}>Skip tour</Button>
        <span className="row" style={{ gap: 8 }}>
          {i > 0 && <Button variant="secondary" size="sm" onClick={() => setI(i - 1)}>Back</Button>}
          <Button size="sm" onClick={() => (i === STEPS.length - 1 ? finish() : setI(i + 1))}>{i === STEPS.length - 1 ? "Done" : "Next"}</Button>
        </span>
      </div>
    </div></div>, document.body);
}
