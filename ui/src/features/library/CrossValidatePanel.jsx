/**
 * @module   features/library/CrossValidatePanel
 * @layer    ui
 * @stability stable
 *
 * Step 2 of the Library: explains what cross-validation does, shows whether technical schedules are present,
 * starts / re-runs the job (progress is shown by the page's Pipeline) and, once done, summarises the result
 * with count-up numbers and a link to the full report in the Review page.
 *
 * Props: run, busy, onRun(), onOpenResults().
 */
import { CountUp } from "../../app/motion";
import { Button, Card, Chip, Icon } from "../../app/ui";
import { crossStats } from "../review/shared";

/** @param {{run:object, busy:boolean, onRun:Function, onOpenResults:Function}} props */
export default function CrossValidatePanel({ run, busy, onRun, onOpenResults }) {
  const support = run.support || [];
  const schedules = support.filter(s => s.category === "schedules");
  const X = run.cross;
  const stats = crossStats(run);
  return <Card>
    <p>Every uploaded document, and the DPR itself, is compared with the <strong>technical schedules</strong>: structure counts and chainages, dimensions, quantities and parameters. Missing values, inconsistencies and discrepancies are reported with the page, chapter, table or drawing in both documents.</p>
    <div className="row">
      <Button icon="scan" disabled={busy || !support.length} loading={busy} onClick={onRun}>{X ? "Re-run cross-validation" : "Run cross-validation"}</Button>
      {schedules.length
        ? <span className="small ok-text"><Icon name="check" size={14} /> {`Technical schedules: ${schedules.map(s => s.name).join(", ")}`}</span>
        : <span className="small" style={{ color: "var(--sev-major-text)" }}><Icon name="warn" size={14} /> No technical schedule uploaded: documents will only be compared with the DPR.</span>}
      {run.cross_stale && <Chip tone="major" icon="alert">Documents changed since the last run</Chip>}
    </div>
    {!support.length && <p className="small muted" style={{ marginTop: 12 }}>Add at least one supporting document above to enable cross-validation.</p>}
    {X && !busy && <>
      <div className="grid g4 lib-results">
        <Result n={stats.discrepancies} label="discrepancies between documents" tone="crit" />
        <Result n={stats.completeness} label="missing values / completeness" tone="adv" />
        <Result n={stats.inside} label="anomalies inside documents" tone="maj" />
        <Result n={stats.mismatches} label={`of ${stats.comparisons} parameter comparisons differ`} />
      </div>
      <Button variant="secondary" icon="next" onClick={onOpenResults}>Open the cross-validation results</Button>
    </>}
  </Card>;
}

/** One animated result number. */
function Result({ n, label, tone }) {
  const color = { crit: "var(--sev-critical-text)", maj: "var(--sev-major-text)", adv: "var(--sev-advisory-text)" }[tone] || "var(--text)";
  return <div className="lib-result"><strong style={{ color }}><CountUp value={n || 0} /></strong><span className="small muted">{label}</span></div>;
}
