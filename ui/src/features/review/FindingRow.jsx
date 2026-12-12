/**
 * @module   features/review/FindingRow
 * @layer    ui
 * @stability stable
 *
 * One observation in a list: severity chip (colour + icon + label), title, short description, category,
 * decision state and quick accept / dismiss buttons. The whole row opens the evidence drawer.
 * Rows reveal with a short CSS stagger (`index` sets the delay; disabled under reduced motion).
 *
 * Props: finding, index, selected, onOpen(finding), onDecide(finding, decision).
 */
import { Chip, Icon, SeverityChip } from "../../app/ui";

/** Compact decision status chip. */
export function DecisionChip({ finding }) {
  if (finding.decision === "accept") return <Chip tone="ok" icon="check">Accepted</Chip>;
  if (finding.decision === "dismiss") return <Chip icon="close">Dismissed</Chip>;
  return <Chip icon="clock">For officer review</Chip>;
}

/** @param {{finding:object, index:number, selected?:boolean, onOpen:Function, onDecide?:Function}} props */
export default function FindingRow({ finding: f, index, selected, onOpen, onDecide }) {
  const stop = fn => e => { e.stopPropagation(); fn(); };
  return <li className={`frow-item ${selected ? "sel" : ""} ${f.decision || ""}`} style={{ animationDelay: Math.min(index, 18) * 28 + "ms" }}>
    <button type="button" className="frow-main" onClick={() => onOpen(f)} aria-describedby={`d-${f.id}`}>
      <SeverityChip sev={f.severity} />
      <span className="frow-body">
        <strong className="frow-title" lang="en">{f.id} · {f.title}</strong>
        <span className="frow-desc small muted" id={`d-${f.id}`} lang="en">{(f.description || "").slice(0, 170)}</span>
      </span>
      <span className="frow-meta">
        <Chip>{f.category}</Chip>
        <DecisionChip finding={f} />
      </span>
    </button>
    {onDecide && <span className="frow-actions no-print">
      <button type="button" className="qbtn ok" aria-pressed={f.decision === "accept"} aria-label={`Accept ${f.id}`} title="Accept"
        onClick={stop(() => onDecide(f, f.decision === "accept" ? "" : "accept"))}><Icon name="check" size={16} /></button>
      <button type="button" className="qbtn" aria-pressed={f.decision === "dismiss"} aria-label={`Dismiss ${f.id}`} title="Dismiss"
        onClick={stop(() => onDecide(f, f.decision === "dismiss" ? "" : "dismiss"))}><Icon name="close" size={16} /></button>
    </span>}
  </li>;
}
