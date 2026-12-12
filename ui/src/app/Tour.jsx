/**
 * @module   app/Tour
 * @layer    ui
 * @stability stable
 *
 * First-run guided tour: a spotlight overlay stepping through Upload, Sample, Review, Evidence, Approval.
 * Targets are elements carrying `data-tour="<id>"` (rendered by pages/Home). Skippable (button, Esc),
 * remembered in localStorage `tour_done`, keyboard operable (arrows / Enter), and reduced-motion safe
 * (no movement transitions when the user prefers reduced motion; handled in home.css).
 *
 * Exports: default <Tour open onClose/>, tourSeen(), markTourSeen().
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "./ui";

export const STEPS = [
  { id: "upload", title: "1 · Upload", body: "Drop the DPR and its technical schedules here. Files stay on the server; nothing is shared." },
  { id: "sample", title: "2 · Or try the sample", body: "No documents handy? One click runs a built-in sample DPR with planted defects so you can see the whole flow." },
  { id: "review", title: "3 · Review", body: "Each observation is graded Critical, Major, Minor or Advisory with a confidence level. “Insufficient evidence” is a valid outcome." },
  { id: "evidence", title: "4 · Evidence", body: "Every claim opens the exact page, table, value and clause it came from. You decide: accept or dismiss." },
  { id: "approval", title: "5 · Approval", body: "A four-level workflow with a tamper-evident activity log. The tool assists - it never approves." },
];
export const tourSeen = () => { try { return localStorage.getItem("tour_done") === "1"; } catch { return true; } };
export const markTourSeen = () => { try { localStorage.setItem("tour_done", "1"); } catch { /* ignore */ } };

/** @param {{open:boolean, onClose:()=>void}} props */
export default function Tour({ open, onClose }) {
  const [i, setI] = useState(0); const [rect, setRect] = useState(null); const pop = useRef(null);
  const step = STEPS[i];
  const finish = useCallback(() => { markTourSeen(); setI(0); onClose(); }, [onClose]);
  const place = useCallback(() => {
    const el = document.querySelector(`[data-tour="${step.id}"]`);
    if (!el) { setRect(null); return; }
    const r = el.getBoundingClientRect(); setRect({ x: r.left - 8, y: r.top - 8, w: r.width + 16, h: r.height + 16 });
  }, [step.id]);
  const measure = useCallback(() => {
    document.querySelector(`[data-tour="${step.id}"]`)?.scrollIntoView({ block: "center", behavior: "instant" });
    place();
  }, [step.id, place]);
  useLayoutEffect(() => { if (open) measure(); }, [open, measure]);
  useEffect(() => {
    if (!open) return undefined;
    const key = e => { if (e.key === "Escape") finish(); else if (e.key === "ArrowRight") setI(x => Math.min(STEPS.length - 1, x + 1)); else if (e.key === "ArrowLeft") setI(x => Math.max(0, x - 1)); };
    window.addEventListener("keydown", key); window.addEventListener("resize", measure); window.addEventListener("scroll", place, { passive: true });
    pop.current && pop.current.focus();
    return () => { window.removeEventListener("keydown", key); window.removeEventListener("resize", measure); window.removeEventListener("scroll", place); };
  }, [open, finish, measure, place, i]);
  if (!open) return null;
  const vw = window.innerWidth, vh = window.innerHeight;
  const top = rect ? (rect.y + rect.h + 190 < vh ? rect.y + rect.h + 12 : Math.max(12, rect.y - 190)) : vh / 2 - 90;
  const left = rect ? Math.min(Math.max(12, rect.x), Math.max(12, vw - 372)) : Math.max(12, vw / 2 - 180);
  return createPortal(<div className="tour-layer">
    {rect ? <div className="tour-spot" style={{ left: rect.x, top: rect.y, width: rect.w, height: rect.h }} /> : <div className="tour-dim" />}
    <div ref={pop} className="tour-pop" role="dialog" aria-modal="true" aria-label="Guided tour" tabIndex={-1} style={{ top, left }}>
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
