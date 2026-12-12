/**
 * @module   features/review/EvidenceDetails
 * @layer    ui
 * @stability stable
 *
 * Left column of the evidence drawer: description, optional AI review, the evidence list (selectable),
 * the requirement relied upon, why this severity, confidence meter and the suggested action.
 * "Insufficient evidence" is stated plainly when quotes could not be matched or no evidence is attached.
 *
 * Props: finding, evidenceIndex, onSelectEvidence(i), aiSlot (node for the Explain button).
 */
import { Callout, Chip, Icon, Meter } from "../../app/ui";
import { ROLE_LABEL, pageLabel } from "./shared";

/** Is the evidence behind this observation too thin to rely on? */
export function isInsufficient(f) {
  const ev = f.evidence || [];
  if (!ev.length) return true;
  if (/insufficient/i.test(f.requirement?.status || "")) return true;
  const checked = ev.filter(e => e.verified === true || e.verified === false);
  return f.grounded === false || (checked.length > 0 && checked.every(e => e.verified === false));
}

/** Confidence band label. */
const band = c => (c >= 0.8 ? "High" : c >= 0.55 ? "Medium" : "Low");

/** One selectable evidence item. */
function EvidenceItem({ e, on, onSelect }) {
  const where = [e.chapter, e.section].filter(Boolean).join(" › ");
  return <li><button type="button" className={`ev ${e.role} ${on ? "on" : ""}`} aria-pressed={on} onClick={onSelect}>
    <span className="ev-head"><strong>{ROLE_LABEL[e.role] || "Evidence"}</strong><span className="muted"> · {e.doc} · p.{pageLabel(e)}{e.table ? " · " + e.table : ""}</span></span>
    {(where || e.drawing_ref) && <span className="tiny muted ev-where">{where}{e.drawing_ref ? " · " + e.drawing_ref : ""}</span>}
    {e.quote && <q className="ev-quote">{e.quote.slice(0, 220)}</q>}
    {e.verified === true && <Chip tone="ok" icon="check">Quote found on cited page</Chip>}
    {e.verified === false && <Chip tone="major" icon="warn">Quote not matched: verify manually</Chip>}
  </button></li>;
}

/** @param {{finding:object, evidenceIndex:number, onSelectEvidence:(i:number)=>void, aiSlot?:any}} props */
export default function EvidenceDetails({ finding: f, evidenceIndex, onSelectEvidence, aiSlot }) {
  const rq = f.requirement || {};
  const conf = Math.round((f.confidence ?? 0) * 100);
  return <div className="ed stack">
    <p className="ed-desc">{f.description}</p>
    {isInsufficient(f) && <Callout tone="warn" icon="alert"><strong>Insufficient evidence.</strong> The quoted text could not be matched to the cited page, or no evidence is attached. Treat this as a prompt to check the source, not as a finding.</Callout>}
    {f.ai_observation && <div className="ed-ai card flat"><h4><Icon name="sparkles" /> AI review <Chip tone="accent">grounded in evidence</Chip></h4>
      <p>{f.ai_observation}</p>{f.ai_action && <p><strong>Suggested action:</strong> {f.ai_action}</p>}
      <p className="tiny muted">Drafted by an AI language model from the evidence shown; the officer decides.</p></div>}
    {aiSlot}
    <section aria-label="Evidence"><h4>Evidence</h4>
      {(f.evidence || []).length ? <ul className="ev-list">{f.evidence.map((e, i) => <EvidenceItem key={i} e={e} on={i === evidenceIndex} onSelect={() => onSelectEvidence(i)} />)}</ul>
        : <p className="muted small">No evidence items are attached to this observation.</p>}
    </section>
    {rq.text && <section aria-label="Requirement"><h4>Basis relied on</h4>
      <p className="small">{rq.text}</p><div className="row">{rq.status && <Chip tone="accent">{rq.status}</Chip>}{rq.source && <span className="tiny muted">{rq.source}</span>}</div>
      {rq.clause_note && <p className="small muted">{rq.clause_note}</p>}</section>}
    {f.severity_reason && <p className="small"><strong>{`Why ${f.severity}:`}</strong> {f.severity_reason}</p>}
    <section aria-label="Confidence"><h4>Confidence</h4>
      <div className="row small"><strong className="tnum">{conf}%</strong><span className="muted">{band(f.confidence ?? 0)} · check {f.check} · {f.grounded === true ? "all evidence verified in source" : f.grounded === false ? "some evidence unverified" : "derived by calculation"}</span></div>
      <Meter value={f.confidence ?? 0} label={`Confidence ${conf} percent`} /></section>
    <section aria-label="Suggested action"><h4>Suggested compliance action</h4><p>{f.action}</p></section>
  </div>;
}
