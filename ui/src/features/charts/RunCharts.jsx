/**
 * @module   features/charts/RunCharts
 * @layer    ui
 * @stability stable
 *
 * Charts tab of the Review page: severity donut, category bars, chainage strip (observations along the
 * corridor) and approval funnel. Fetches `/api/runs/<id>/timeline` itself; every chart works without it.
 *
 * Props: {run: {id, findings, approval}, onOpenFinding?: (finding) => void}.
 * Side effects: one GET request; injects feature styles.
 */
import { useMemo } from "react";
import { Card } from "../../app/ui";
import { useApi } from "../../app/api";
import { injectStyles } from "./injectStyles";
import { CHART_CSS, CHART_CSS_ID } from "./chartStyles";
import { useVizStyles, VizSkeleton } from "./shared";
import { countBySeverity } from "./severity";
import { runCounts, scopeLabel } from "../review/counts";
import SeverityDonut from "./SeverityDonut";
import CategoryBars from "./CategoryBars";
import ChainageStrip from "./ChainageStrip";
import ApprovalFunnel from "./ApprovalFunnel";

injectStyles(CHART_CSS_ID, CHART_CSS);

export default function RunCharts({ run, onOpenFinding }) {
  useVizStyles();
  const tl = useApi(run?.id ? `/api/runs/${run.id}/timeline` : null);
  const findings = run?.findings || [];
  const counts = useMemo(() => countBySeverity(findings), [findings]);
  const scope = run ? scopeLabel(runCounts(run)) : "";
  if (!run) return <VizSkeleton />;
  if (!findings.length) return <Card><p className="viz-note">No observations yet, so there is nothing to chart.</p></Card>;
  return (
    <div className="chart-grid">
      <Card className="chart-card" aria-labelledby="ch-sev">
        <h3 id="ch-sev">Severity mix</h3>
        <div className="chart-sub">Share by severity, all documents: {scope}</div>
        <SeverityDonut counts={counts} />
      </Card>
      <Card className="chart-card" aria-labelledby="ch-cat">
        <h3 id="ch-cat">Where the issues are</h3>
        <div className="chart-sub">Observations per category, all documents ({findings.length})</div>
        <CategoryBars findings={findings} />
      </Card>
      <Card className="chart-card wide" aria-labelledby="ch-strip">
        <h3 id="ch-strip">Along the corridor</h3>
        <div className="chart-sub">Observations by chainage</div>
        {tl.loading && <VizSkeleton height={120} label="Loading chainage strip" />}
        {tl.error && <p className="viz-note">The chainage strip is unavailable on this server ({String(tl.error).slice(0, 80)}). Other charts are unaffected.</p>}
        {tl.data && !tl.error && <ChainageStrip timeline={tl.data} run={run} onOpenFinding={onOpenFinding} />}
      </Card>
      <Card className="chart-card wide" aria-labelledby="ch-fun">
        <h3 id="ch-fun">Review progress</h3>
        <div className="chart-sub">Approval levels and observation decisions</div>
        <ApprovalFunnel run={run} />
      </Card>
    </div>
  );
}
