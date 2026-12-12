/**
 * @module   pages/Library
 * @layer    ui
 * @stability stable
 *
 * Library page, route `/library/:runId?`. Step 1: upload supporting documents per category (each with its
 * own drop zone and "Recent analyses"); step 2: run cross-validation against the technical schedules with
 * live job progress. Results are read in the Review page (Supporting documents tab).
 *
 * Without a run id the newest / last opened run is used. Props: route.
 */
import { useCallback } from "react";
import { navigate } from "../app/router";
import { Button, Callout, Chip, EmptyState, Icon, Skeleton } from "../app/ui";
import ReadOnlyBanner, { isReadOnly } from "../app/ReadOnlyBanner";
import CategoryCard from "../features/library/CategoryCard";
import CrossValidatePanel from "../features/library/CrossValidatePanel";
import useActiveRunId from "../features/library/useActiveRunId";
import useLibraryJobs, { STAGES } from "../features/library/useLibraryJobs";
import { VERDICT_STYLE, dprTitle } from "../features/review/shared";
import useRunData from "../features/review/useRunData";
import Pipeline from "./home/Pipeline";
import "../features/review/review.css";
import "../features/library/library.css";

/** Fallback categories if an older run has no `cross.categories`. */
const DEFAULT_CATEGORIES = [
  { id: "reports", label: "Supporting reports", hint: "Traffic, pavement, survey, hydrology, geotechnical, environmental reports (PDF/DOCX)" },
  { id: "schedules", label: "Technical schedules", hint: "Widening, structures, junctions, curves, land, utility, tree schedules (XLSX/PDF)" },
  { id: "drawings", label: "Drawings & GADs", hint: "Plan & profile, typical cross-sections, road furniture, structure drawings, GADs (PDF / DXF)" },
  { id: "boq", label: "BOQ & cost estimates", hint: "Bill of quantities, rate analysis, cost estimate (XLSX/PDF)" },
  { id: "alignment", label: "Alignment & curve data", hint: "Alignment KML/KMZ, curve reports, coordinates (KML/KMZ/XLSX/CSV/PDF)" },
  { id: "other", label: "Other / presentations", hint: "Presentations, minutes, correspondence (PPTX/PDF/DOCX)" },
];

/** Section heading with a numbered badge. */
const Step = ({ n, children, hint }) => <h2 className="lib-sec"><span className="lib-n" aria-hidden="true">{n}</span>{children}{hint && <span className="small muted"> {hint}</span>}</h2>;

/** @param {{route:{params:{runId?:string}}}} props */
export default function LibraryPage({ route }) {
  const { runId, resolving, empty } = useActiveRunId(route.params.runId, "/library");
  const { run, loading, error, reload } = useRunData(runId);
  const jobs = useLibraryJobs(runId, useCallback(() => reload(), [reload]));

  if (empty) {
    return <div className="page"><EmptyState icon="library" title="No DPR has been analysed yet" action={<Button href="#/">Go to Home</Button>}>
      Analyse a DPR first; its supporting documents are added here.</EmptyState></div>;
  }
  if (resolving || (loading && !run)) return <div className="page"><Skeleton h={30} w="40%" /><div style={{ height: 16 }} /><Skeleton h={260} /></div>;
  if (error || !run) {
    return <div className="page"><EmptyState icon="search" title="This analysis could not be opened" action={<Button href="#/history">Open saved analyses</Button>}>{error}</EmptyState></div>;
  }
  const categories = run.cross?.categories?.length ? run.cross.categories : DEFAULT_CATEGORIES;
  const verdict = run.verdict && VERDICT_STYLE[run.verdict.state];
  const readOnly = isReadOnly(run);
  return <div className="page lib">
    <header>
      <h1 style={{ fontSize: "clamp(22px,3.4vw,30px)" }}><Icon name="library" /> Review Library</h1>
      <div className="lib-head small">
        <span className="muted">{`Supporting documents for ${dprTitle(run)}`}</span>
        {verdict && <Chip tone={verdict.tone} icon={verdict.icon}>{`DPR: ${run.verdict.label}`}</Chip>}
        <Button size="sm" variant="secondary" icon="eye" onClick={() => navigate(`/review/${run.id}`)}>View DPR result</Button>
      </div>
    </header>

    <ReadOnlyBanner run={run} />
    <section aria-labelledby="lib-step1">
      <Step n="1" hint="each type has its own section; values are extracted from every file"><span id="lib-step1">Upload supporting documents</span></Step>
      <div className="grid lib-grid">
        {categories.map(c => <CategoryCard key={c.id} category={c} run={run} busy={jobs.busy} readOnly={readOnly} files={(run.support || []).filter(s => s.category === c.id)}
          onUpload={fs => jobs.upload(c.id, fs)} onDelete={jobs.remove} />)}
      </div>
      {jobs.error && <div style={{ marginTop: 12 }}><Callout tone="error">{jobs.error}</Callout></div>}
      {jobs.busy && jobs.kind === "ingest" && <div style={{ marginTop: 16 }}><Pipeline job={jobs.job} stages={STAGES.ingest} /></div>}
    </section>

    <section aria-labelledby="lib-step2">
      <Step n="2"><span id="lib-step2">Cross-validate against the technical schedules</span></Step>
      <CrossValidatePanel run={run} busy={jobs.busy || readOnly} onRun={jobs.runCross} onOpenResults={() => navigate(`/review/${run.id}/supporting`)} />
      {jobs.busy && jobs.kind === "cross" && <div style={{ marginTop: 16 }}><Pipeline job={jobs.job} stages={STAGES.cross} /></div>}
    </section>
  </div>;
}
