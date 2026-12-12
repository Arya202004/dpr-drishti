/**
 * @module   features/review/SummaryTab
 * @layer    ui
 * @stability stable
 *
 * "Summary & approval" tab: consolidated summary points across all documents, per-document severity table,
 * the key observations an approver should look at, the approval state, and the read-only audit timeline
 * (lazy feature `approval/AuditTimeline`). Approving itself happens on the Approvals page.
 *
 * Source: GET /api/runs/:id/approval -> {approval, summary:{points,decided,total,documents,top}, stages}.
 * Props: run, onOpenFinding(finding).
 */
import { useApi } from "../../app/api";
import { Button, Callout, Card, Chip, Icon, Meter, SeverityChip, Skeleton } from "../../app/ui";
import { hrefTo } from "../../app/router";
import LazyFeature from "./LazyFeature";
import { runCounts, scopeLabel } from "./counts";

/** Per-document severity counts. */
function ByDocument({ documents }) {
  return <div className="scroll-x" tabIndex={0} role="region" aria-label="Table (scrolls sideways when wide)"><table className="t">
    <thead><tr><th scope="col">Document</th><th scope="col">Type</th>{["Critical", "Major", "Minor", "Advisory"].map(s => <th key={s} scope="col">{s}</th>)}</tr></thead>
    <tbody>{documents.map((d, i) => <tr key={i}>
      <td title={d.doc}>{d.doc.slice(0, 44)}</td><td className="small muted">{d.category}</td>
      {["Critical", "Major", "Minor", "Advisory"].map(s => <td key={s} className="tnum">{d[s] || 0}</td>)}
    </tr>)}</tbody></table></div>;
}

/** @param {{run: object, onOpenFinding: Function}} props */
export default function SummaryTab({ run, onOpenFinding }) {
  const { data, error, loading } = useApi(`/api/runs/${run.id}/approval`);
  if (loading) return <div className="stack"><Skeleton h={120} /><Skeleton h={160} /></div>;
  if (error || !data?.summary) return <Callout tone="error">{error || "Summary unavailable."}</Callout>;
  const { approval, summary: S } = data;
  const closed = approval.state !== "in_progress";
  const stage = data.stages?.[approval.current];
  const cn = runCounts(run);                     // same selector as the hero and tabs, so counts always agree
  const decidedRatio = cn.all.n ? cn.all.decided / cn.all.n : 0;
  return <div className="grid g2 sum-grid">
    <div className="stack">
      <Card>
        <h3><Icon name="sparkles" /> Consolidated summary</h3>
        <ul className="sum-points">{S.points.map((p, i) => <li key={i}>{p}</li>)}</ul>
        <div className="small muted" style={{ marginTop: 12 }}>{`Officer decisions recorded: ${cn.all.decided}/${cn.all.n} (${scopeLabel(cn)})`}</div>
        <Meter value={decidedRatio} label="Officer decisions recorded" />
      </Card>
      <Card><h3>By document</h3><ByDocument documents={S.documents} /></Card>
      <Card>
        <h3>Key observations for the approver</h3>
        {!S.top.length && <p className="muted">None.</p>}
        <ul className="flist">{S.top.map(t => {
          const f = run.findings.find(x => x.id === t.id);
          return <li key={t.id} className="frow-item"><button type="button" className="frow-main" onClick={() => f && onOpenFinding(f)}>
            <SeverityChip sev={t.severity} /><span className="frow-body"><strong className="frow-title">{`${t.id} · ${t.title}`}</strong></span>
            <Chip>{f?.decision === "accept" ? "Accepted" : f?.decision === "dismiss" ? "Dismissed" : "Undecided"}</Chip></button></li>;
        })}</ul>
      </Card>
    </div>
    <div className="stack">
      <Card>
        <h3><Icon name="shield" /> Approval</h3>
        <p>{closed ? <Chip tone={approval.state === "approved" ? "ok" : "critical"}>{`Workflow ${approval.state}`}</Chip>
          : <span>With <strong>{stage?.name}</strong> <span className="muted small">({stage?.office})</span></span>}</p>
        <p className="small muted">Approval stays with the officers of the DPR Cell hierarchy; this tool only assists. Critical observations must be decided before approval.</p>
        <div className="row no-print">
          <Button icon="gavel" href={hrefTo("/approvals")}>Open the approval desk</Button>
          <Button variant="secondary" icon="download" href={`/api/runs/${run.id}/export.summary`}>Approval record (.docx)</Button>
        </div>
      </Card>
      <Card><LazyFeature group="approval" name="AuditTimeline" title="The audit timeline" run={run} /></Card>
    </div>
  </div>;
}
