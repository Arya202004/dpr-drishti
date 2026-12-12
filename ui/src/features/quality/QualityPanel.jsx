/**
 * @module   features/quality/QualityPanel
 * @layer    ui
 * @stability stable
 *
 * Review-quality panel: how well-founded the observations are. Evidence rate, confidence mix, officer decisions
 * and officer-confirmed precision (each with its denominator), and the scored sample benchmark when the run is
 * the bundled sample DPR. Wording is deliberately modest: the benchmark is a small self-made check, not a
 * statistical accuracy claim, and misses are shown.
 *
 * Props: {run: {id, findings}}. Side effects: GET /api/runs/<id>/quality (refetched when decisions change).
 */
import { Card, Icon } from "../../app/ui";
import { useApi } from "../../app/api";
import { VizError, VizSkeleton, useVizStyles } from "../charts/shared";
import { injectStyles } from "../charts/injectStyles";
import { StackBar } from "./StackBar";

injectStyles("viz-quality", `
.q-grid { display: grid; gap: var(--s-4); grid-template-columns: repeat(2, minmax(0, 1fr)); margin-top: var(--s-3); }
@media (max-width: 760px) { .q-grid { grid-template-columns: minmax(0, 1fr); } }
.q-box { border: 1px solid var(--border); border-radius: var(--r-md); padding: var(--s-3) var(--s-4); background: var(--surface-2); }
.q-box h4 { margin: 0 0 var(--s-2); font-size: 14px; }
.q-bench { margin-top: var(--s-5); }
.q-bench li { display: flex; gap: var(--s-3); align-items: flex-start; padding: var(--s-2) 0; border-top: 1px solid var(--border); font-size: 13px; }
.q-bench ul { list-style: none; margin: var(--s-2) 0 0; padding: 0; }
.q-bench .ok { color: var(--ok-text); } .q-bench .miss { color: var(--sev-critical-text); }
.q-bench li > svg { flex: none; margin-top: 2px; }
.q-by { color: var(--muted); font-size: 12px; }
`);

export default function QualityPanel({ run }) {
  useVizStyles();
  const sig = (run?.findings || []).map(f => f.decision || "-").join("").length + ":" + (run?.findings || []).filter(f => f.decision).length;
  const { data: Q, error, loading } = useApi(run?.id ? `/api/runs/${run.id}/quality?v=${sig}` : null);
  if (loading && !Q) return <Card><VizSkeleton height={220} label="Loading review quality" /></Card>;
  if (error) return <VizError>Review quality could not be loaded ({String(error).slice(0, 100)}).</VizError>;
  const { decisions: d, confidence: c, benchmark: B } = Q;
  const decided = d.accept + d.dismiss;
  return (
    <Card>
      <div className="viz-head"><h3><Icon name="verified" /> Review quality</h3><span className="viz-sub">how well-founded these observations are</span></div>
      <div className="viz-stats">
        <div className="viz-stat"><b>{Q.total}</b><span>Observations</span></div>
        <div className="viz-stat"><b style={{ color: "var(--ok-text)" }}>{Q.evidence_rate}%</b><span>Linked to evidence</span><small>{Q.with_evidence} of {Q.total}</small></div>
        <div className="viz-stat"><b>{decided}</b><span>Decided by officer</span><small>of {Q.total}</small></div>
        <div className="viz-stat"><b>{Q.officer_precision == null ? "n/a" : `${Q.officer_precision}%`}</b><span>Accepted as valid</span><small>{decided ? `${d.accept} of ${decided} decided` : "no decisions yet"}</small></div>
      </div>
      <div className="q-grid">
        <div className="q-box">
          <h4>Confidence mix</h4>
          <StackBar total={Q.total} label="Confidence of observations" parts={[["High", c.high, "--ok"], ["Medium", c.medium, "--sev-major"], ["Low", c.low, "--sev-critical"]]} />
          <p className="viz-note">High is 75% or more, medium 50 to 74%, low under 50%. Confidence is the tool's own estimate and is shown so the officer can weigh each observation.</p>
        </div>
        <div className="q-box">
          <h4>Officer decisions</h4>
          <StackBar total={Q.total} label="Officer decisions" parts={[["Accepted", d.accept, "--ok"], ["Dismissed", d.dismiss, "--muted"], ["Awaiting", d.pending, "--sev-advisory"]]} />
          <p className="viz-note">Only the officer decides. "Accepted as valid" counts decided observations, not all observations.</p>
        </div>
      </div>
      {B ? (
        <section className="q-bench" aria-labelledby="q-bench-h">
          <h4 id="q-bench-h" style={{ margin: 0 }}>Sample benchmark: {B.extended_found ?? B.found} of {B.extended_total ?? B.total} planted defects found</h4>
          <p className="viz-note" style={{ marginTop: 4 }}>The bundled sample documents contain {B.extended_total ?? B.total} deliberate inconsistencies ({B.found} of {B.total} in the original core set; {B.severity_ok ?? 0} caught at the severity a careful reviewer would give). It is a small, self-made check and <b>not a statistical claim</b> about accuracy on real DPRs. Known misses are kept in the list and shown as misses.</p>
          <ul>
            {B.rows.map((r, i) => (
              <li key={r.id || i}>
                <Icon name={r.found ? "ok" : "fail"} className={r.found ? "ok" : "miss"} label={r.found ? "Found" : "Missed"} />
                <span style={{ flex: 1 }}>{r.id ? r.id + " - " : ""}{r.defect}
                  <div className="q-by">{r.found ? `Found by: ${r.by || "Structures register"}${r.severity ? ` (${r.severity}${r.severity_ok ? "" : `, expected ${r.expected_severity}`})` : ""}` : r.known_miss ? "Known miss: not detected" : "Not detected"}</div></span>
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <p className="viz-note">Accuracy on an uploaded DPR cannot be scored without a known answer key. Open the sample DPR from Home to see a scored benchmark on a document with known defects.</p>
      )}
    </Card>
  );
}
