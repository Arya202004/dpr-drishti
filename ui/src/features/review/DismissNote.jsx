/**
 * @module   features/review/DismissNote
 * @layer    ui
 * @stability stable
 *
 * Dialog asking for the reason when an officer dismisses a Critical or Major observation (the server requires
 * a note of at least 5 characters and flags the dismissal for a second look at the next level). Used for a
 * single observation (drawer, list buttons) and for bulk dismissals that include such observations.
 *
 * Props: open, subject (short text shown above the field), onConfirm(note), onClose.
 */
import { useEffect, useRef, useState } from "react";
import { Button, Callout, Modal } from "../../app/ui";

/** Is a dismissal of this finding one that needs a written reason? */
export const needsNote = f => f.severity === "Critical" || f.severity === "Major";

/** @param {{open:boolean, subject:any, onConfirm:(note:string)=>void, onClose:()=>void}} props */
export default function DismissNote({ open, subject, onConfirm, onClose }) {
  const [note, setNote] = useState(""); const [err, setErr] = useState(""); const ref = useRef(null);
  useEffect(() => { if (open) { setNote(""); setErr(""); setTimeout(() => ref.current && ref.current.focus(), 60); } }, [open]);
  const go = () => { if (note.trim().length < 5) { setErr("Write a short reason (at least 5 characters) so the next level can see why."); ref.current?.focus(); return; } onConfirm(note.trim()); };
  return <Modal open={open} onClose={onClose} title="Dismiss with a reason"
    footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button onClick={go}>Dismiss</Button></>}>
    <div className="stack">
      <Callout tone="warn">{subject} Critical and Major dismissals are flagged “dismissed - second look” for the next approval level.</Callout>
      <label htmlFor="dn-note" style={{ fontWeight: 600 }}>Reason for dismissing (required)</label>
      <textarea id="dn-note" ref={ref} className="ap-textarea" value={note} aria-required="true" aria-invalid={!!err} aria-describedby="dn-help"
        onChange={e => { setNote(e.target.value); setErr(""); }} onKeyDown={e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) go(); }} />
      <span id="dn-help" className="tiny muted">Recorded in the audit trail. Ctrl+Enter to confirm.</span>
      {err && <Callout tone="error">{err}</Callout>}
    </div></Modal>;
}
