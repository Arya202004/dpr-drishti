/**
 * @module   features/report/CrossSection
 * @layer    ui
 * @stability stable
 *
 * Sections 3 and 4 of the report: cross-validation against the technical schedules (with a prompt to run it
 * when it has not been) and the final severity classes with the officer-decision statement.
 *
 * Props: report, runId, onOpenLibrary().
 */
import { CountUp } from "../../app/motion";
import { Button, Callout, Icon } from "../../app/ui";
import { SEV_TEXT } from "../review/shared";
import { ObsLine, SectionHead } from "./ReportParts";

/** One big number with a caption. */
const Figure = ({ n, label, color }) => <div className="rp-fig"><strong style={{ color }}><CountUp value={n || 0} /></strong><span className="small muted">{label}</span></div>;

/** Section 3. @param {{report:object, onOpenLibrary:Function}} props */
export function CrossSection({ report, onOpenLibrary }) {
  const X = report.cross;
  return <section className="rp-sec">
    <SectionHead n="3" title="Cross-validation against the technical schedules" />
    <div className="card">
      {!X.done ? <Callout tone="warn">Cross-validation has not been run yet. <Button size="sm" className="no-print" onClick={onOpenLibrary}>Open the Library</Button></Callout> : <>
        {X.stale && <Callout tone="warn">Documents changed since the last cross-validation run; re-run it in the Library.</Callout>}
        <p>{X.has_schedule ? <>Anchor: <strong>{X.anchor.join(", ")}</strong>. </> : <strong>No technical schedule was supplied: documents were compared with the DPR only. </strong>}{`${X.documents_compared} document(s) compared.`}</p>
        <div className="grid g4">
          <Figure n={X.discrepancies} label="discrepancies between documents" color="var(--sev-critical-text)" />
          <Figure n={X.completeness_observations} label="missing values / completeness" color="var(--sev-advisory-text)" />
          <Figure n={X.inside_documents} label="anomalies inside documents" color="var(--sev-major-text)" />
          <Figure n={X.parameter_mismatches} label={`of ${X.parameter_comparisons} parameter comparisons differ`} />
        </div>
        {X.classes.length > 0 && <div className="scroll-x" tabIndex={0} role="region" aria-label="Structure counts by type (scrolls sideways when wide)" style={{ marginTop: 16 }}><table className="t">
          <thead><tr><th scope="col">Structure type</th><th scope="col">Technical schedule</th><th scope="col">Other documents</th></tr></thead>
          <tbody>{X.classes.map(c => <tr key={c.cls}><td>{c.cls}</td><td className="tnum"><strong>{c.schedule}</strong></td>
            <td>{Object.keys(c.docs).length === 0 ? <span className="muted">—</span> : Object.entries(c.docs).map(([k, n]) =>
              <span key={k} className={`rp-docnum ${n === c.schedule ? "ok-text" : "crit-text"}`}><Icon name={n === c.schedule ? "ok" : "fail"} size={14} /> {`${k.slice(0, 22)}: ${n}`}</span>)}</td></tr>)}</tbody></table></div>}
        <div style={{ marginTop: 12 }}>{X.top.map(x => <ObsLine key={x.id} item={x} max={120} />)}</div>
        <div className="no-print" style={{ marginTop: 12 }}><Button variant="secondary" size="sm" onClick={onOpenLibrary}>Open the Library</Button></div></>}
    </div>
  </section>;
}

/** Section 4. @param {{report:object, runId:string}} props */
export function ClassesSection({ report }) {
  const { final } = report;
  const workflow = final.workflow === "in_progress" ? `in progress at ${final.stage}` : final.workflow;
  return <section className="rp-sec">
    <SectionHead n="4" title="Final severity classes" sub="by the level of inconsistency" />
    <div className="card scroll-x" tabIndex={0} role="region" aria-label="Cross-document observations (scrolls sideways when wide)"><table className="t">
      <thead><tr><th scope="col">Class</th><th scope="col">Meaning</th><th scope="col">Total</th>{report.scopes.map(k => <th key={k} scope="col">{k}</th>)}</tr></thead>
      <tbody>{report.classes.map(c => <tr key={c.severity}>
        <td><strong style={{ color: SEV_TEXT[c.severity] }}>{c.severity}</strong></td><td className="small">{c.definition}</td>
        <td className="tnum"><strong style={{ fontSize: 18, color: SEV_TEXT[c.severity] }}>{c.total}</strong></td>
        {report.scopes.map(k => <td key={k} className="tnum">{c[k]}</td>)}</tr>)}</tbody></table>
      <Callout tone="info" icon="shield"><span><strong>{`${final.total} observations in total.`}</strong> {final.conclusion}{" "}
        {`Officer decisions recorded on ${final.decided}; ${final.undecided_critical_major} Critical/Major still undecided. Approval workflow: ${workflow}.`}</span></Callout>
    </div>
  </section>;
}
