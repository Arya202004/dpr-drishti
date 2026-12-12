/**
 * @module   features/review/DecisionBar
 * @layer    ui
 * @stability stable
 *
 * Drawer footer: officer decision buttons (Accept, Dismiss, Reset) with their keyboard shortcuts, the
 * current status and previous / next navigation. Nothing here approves anything; it records the officer's
 * view of one observation.
 *
 * Props: finding, position ("3 of 56"), onDecide(d) (omitted on read-only saved analyses: no decision buttons are
 * shown), onPrev, onNext, canPrev, canNext.
 */
import { Button } from "../../app/ui";

/** Small keyboard-key label. */
const Key = ({ k }) => <kbd className="kbd" aria-hidden="true">{k}</kbd>;

/** @param {{finding:object, position:string, onDecide:Function, onPrev:Function, onNext:Function, canPrev:boolean, canNext:boolean}} props */
export default function DecisionBar({ finding: f, position, onDecide, onPrev, onNext, canPrev, canNext }) {
  return <div className="dbar">
    {onDecide ? <div className="dbar-actions row">
      <Button icon="check" variant={f.decision === "accept" ? "primary" : "secondary"} aria-pressed={f.decision === "accept"} aria-keyshortcuts="a"
        onClick={() => onDecide("accept")}>{f.decision === "accept" ? "Accepted" : "Accept"} <Key k="A" /></Button>
      <Button icon="close" variant={f.decision === "dismiss" ? "primary" : "secondary"} aria-pressed={f.decision === "dismiss"} aria-keyshortcuts="d"
        onClick={() => onDecide("dismiss")}>{f.decision === "dismiss" ? "Dismissed" : "Dismiss"} <Key k="D" /></Button>
      {f.decision && <Button variant="ghost" onClick={() => onDecide("")}>Reset</Button>}
    </div> : <div className="dbar-actions small muted">Saved analysis - read only. Make your copy to accept or dismiss observations.</div>}
    <div className="dbar-nav row">
      <span className="small muted" aria-live="polite">{position}</span>
      <Button variant="ghost" iconOnly icon="back" label="Previous observation (K)" aria-keyshortcuts="k" disabled={!canPrev} onClick={onPrev} />
      <Button variant="ghost" iconOnly icon="next" label="Next observation (J)" aria-keyshortcuts="j" disabled={!canNext} onClick={onNext} />
    </div>
    <div className="tiny muted dbar-hint">Shortcuts: {onDecide && <><Key k="A" /> accept · <Key k="D" /> dismiss · </>}<Key k="J" /> next · <Key k="K" /> previous · <Key k="Esc" /> close. {`Status: ${f.status}`}</div>
  </div>;
}
