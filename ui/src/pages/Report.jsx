/**
 * @module   pages/Report
 * @layer    ui
 * @stability stable
 *
 * Report page, route `/report/:runId?`. A printable, sectioned review report: verdict, optional AI summary,
 * IRC / MoRTH verification, analysis by document type, cross-validation, final severity classes, honest
 * limitations and the disclaimer. Buttons: print / save as PDF, .docx report, .xlsx observations, approval
 * record .docx. A print stylesheet removes the app chrome.
 *
 * Source: GET /api/runs/:id/report. Props: route.
 */
import { useEffect } from "react";
import { api, useApi } from "../app/api";
import { navigate } from "../app/router";
import { Button, Callout, Card, EmptyState, Icon, Skeleton } from "../app/ui";
import HindiNote from "../app/HindiNote";
import ReadOnlyBanner from "../app/ReadOnlyBanner";
import useActiveRunId from "../features/library/useActiveRunId";
import { CrossSection, ClassesSection } from "../features/report/CrossSection";
import { TypesSection, VerificationSection } from "../features/report/ReportSections";
import { VERDICT_STYLE } from "../features/review/shared";
import "../features/review/review.css";
import "../features/report/report.css";

/** Verdict card (screen and print). */
function VerdictCard({ report }) {
  const v = report.verdict;
  const style = VERDICT_STYLE[v.state] || VERDICT_STYLE.revise;
  const pkg = v.package && (VERDICT_STYLE[v.package.state] || VERDICT_STYLE.revise);
  return <Card className="rp-verdict" style={{ "--c": style.color }}>
    <div className="tiny muted">Overall result of the IRC / MoRTH verification</div>
    <h2 style={{ color: style.text }}><Icon name={style.icon} /> {v.label}</h2>
    <p>{v.reason}</p>
    {pkg && <p><strong style={{ color: pkg.text }}>{`${v.package.label}.`}</strong> <span className="small">{v.package.reason}</span></p>}
  </Card>;
}

/** @param {{route:{params:{runId?:string}}}} props */
export default function ReportPage({ route }) {
  const { runId, resolving, empty } = useActiveRunId(route.params.runId, "/report");
  const { data: report, error, loading } = useApi(runId ? `/api/runs/${runId}/report` : null);
  useEffect(() => { if (runId) api.post("/api/visit", { run: runId, tab: "approval" }).catch(() => {}); }, [runId]);

  if (empty) return <div className="page"><EmptyState icon="report" title="No DPR has been analysed yet" action={<Button href="#/">Go to Home</Button>} /></div>;
  if (resolving || loading) return <div className="page" aria-busy="true"><Skeleton h={32} w="35%" /><div style={{ height: 16 }} /><Skeleton h={150} /><div style={{ height: 16 }} /><Skeleton h={260} /></div>;
  if (error || !report) return <div className="page"><EmptyState icon="search" title="The report could not be built" action={<Button href="#/history">Open saved analyses</Button>}>{error}</EmptyState></div>;

  const openLibrary = () => navigate(`/library/${runId}`);
  const integrity = report.log_integrity;
  return <div className="page report">
    <ReadOnlyBanner run={{ id: runId, showcase: report.readonly }} />
    <HindiNote />
    <div className="print-only"><strong>DPR Drishti</strong> · Review report</div>
    <header>
      <div className="rp-bar">
        <h1 style={{ fontSize: "clamp(22px,3.4vw,30px)", margin: 0 }}><Icon name="report" /> Review Report</h1><span className="spacer" />
        <div className="row no-print">
          <Button variant="secondary" size="sm" icon="print" onClick={() => window.print()}>Print / save as PDF</Button>
          <Button variant="secondary" size="sm" icon="download" href={`/api/runs/${runId}/export.report`}>Report (.docx)</Button>
          <Button variant="secondary" size="sm" icon="download" href={`/api/runs/${runId}/export.xlsx`}>All observations (.xlsx)</Button>
          <Button variant="secondary" size="sm" icon="download" href={`/api/runs/${runId}/export.summary`}>Approval record (.docx)</Button>
          <Button size="sm" icon="eye" onClick={() => navigate(`/review/${runId}`)}>Go to the review</Button>
        </div>
      </div>
      <p className="small muted">{`${report.title} · generated ${report.created} · verified against ${report.verified_against}`}</p>
    </header>

    <VerdictCard report={report} />
    {report.ai_summary && <Card className="rp-ai"><div className="tiny muted"><Icon name="sparkles" size={14} /> Summary drafted by an AI language model from the figures in this report and checked so that it uses no number that is not in them.</div>
      <p style={{ marginTop: 6 }}>{report.ai_summary}</p></Card>}

    <VerificationSection report={report} />
    <TypesSection report={report} />
    <CrossSection report={report} onOpenLibrary={openLibrary} />
    <ClassesSection report={report} />

    {report.limitations?.length > 0 && <section className="rp-sec"><Card>
      <h2 className="h-card"><Icon name="info" /> Limits of this review</h2>
      <ul className="rp-limits small">{report.limitations.map(l => <li key={l.title}><strong>{l.title}.</strong> {l.text}</li>)}</ul></Card></section>}
    {integrity && <Callout tone={integrity.ok ? "info" : "error"} icon={integrity.ok ? "verified" : "warn"}>
      {integrity.ok ? `Activity log verified: ${integrity.entries} hash-chained entries.` : `Activity log integrity check failed at entry ${integrity.broken_at ?? "?"}.`}</Callout>}
    <p className="tiny muted">{report.disclaimer}</p>
  </div>;
}
