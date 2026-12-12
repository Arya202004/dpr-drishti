/**
 * @module   features/review/SupportingTab
 * @layer    ui
 * @stability stable
 *
 * "Supporting documents & cross-validation" tab: results of comparing every supporting document with the
 * technical schedules (structure counts, parameter matrix) and the list of cross / supporting observations
 * with filter chips and bulk review. Uploading and (re)running cross-validation happens in the Library.
 *
 * Props: run, onOpen, onDecide, onBulk, onGoLibrary.
 */
import { useMemo, useState } from "react";
import { Button, Callout, Card, EmptyState, Icon } from "../../app/ui";
import BulkBar from "./BulkBar";
import FindingList from "./FindingList";
import { ParameterMatrix, ScheduleTable } from "./CrossTables";
import { isCrossScope } from "./shared";

const FILTERS = [
  ["all", "All", () => true],
  ["sched", "Against technical schedules", f => (f.tags || []).includes("schedule-anchor")],
  ["disc", "Between documents", f => f.scope === "cross"],
  ["miss", "Missing values & completeness", f => f.category === "Completeness"],
  ["within", "Inside each document", f => f.scope === "supporting"],
];

/** @param {{run:object, selectedId?:string, onOpen:Function, onDecide:Function, onBulk:Function, onGoLibrary:Function}} props */
export default function SupportingTab({ run, selectedId, onOpen, onDecide, onBulk, onGoLibrary }) {
  const [filter, setFilter] = useState("all");
  const cross = useMemo(() => run.findings.filter(isCrossScope), [run.findings]);
  const shown = useMemo(() => cross.filter(FILTERS.find(f => f[0] === filter)[2]), [cross, filter]);
  const supportDocs = (run.docs || []).filter(d => d.category && d.category !== "dpr");
  const labels = Object.fromEntries((run.cross?.categories || []).map(c => [c.id, c.label]));
  const X = run.cross;

  if (!X) {
    return <EmptyState icon="layers" title="Cross-validation has not been run yet"
      action={<Button icon="library" onClick={onGoLibrary}>Open the Library</Button>}>
      Upload the technical schedules and other documents, then run cross-validation to compare them with the DPR.</EmptyState>;
  }
  return <div className="stack">
    {run.cross_stale && <Callout tone="warn">Documents changed since the last cross-validation run. Re-run it in the Library.</Callout>}
    <Card>
      <h3><Icon name="layers" /> Cross-validation against the technical schedules</h3>
      <p className="small muted">{X.schedule ? `Anchor: ${(X.schedule.anchor || []).join(", ")}. ` : "No technical schedule was supplied: documents were compared with the DPR only. "}
        {`${X.schedule?.docs?.length ?? supportDocs.length} document(s) compared.`}</p>
      <ScheduleTable schedule={X.schedule} />
    </Card>
    {X.matrix?.length > 0 && <Card><h3><Icon name="table" /> Parameter comparison</h3>
      <p className="small muted">DPR value against the same parameter in each supporting document.</p>
      <ParameterMatrix matrix={X.matrix} docs={supportDocs} labels={labels} /></Card>}
    <Card>
      <div className="row"><h3 style={{ margin: 0 }}>Observations from cross-validation</h3><span className="spacer" />
        {["xlsx", "docx"].map(fmt => <Button key={fmt} variant="secondary" size="sm" icon="download" href={`/api/runs/${run.id}/export.${fmt}?scope=cross`}>{fmt.toUpperCase()}</Button>)}</div>
      <div className="fb-chips" style={{ margin: "12px 0" }} role="group" aria-label="Filter cross-validation observations">
        {FILTERS.map(([id, label, fn]) => <button key={id} type="button" className={`fchip ${filter === id ? "on" : ""}`} aria-pressed={filter === id} onClick={() => setFilter(id)}>
          {label}<b className="tnum">{cross.filter(fn).length}</b></button>)}
      </div>
      {onBulk && <BulkBar list={shown} onBulk={onBulk} />}
      <div style={{ height: 12 }} />
      <FindingList findings={shown} selectedId={selectedId} onOpen={onOpen} onDecide={onDecide} />
    </Card>
  </div>;
}
