/**
 * @module   pages/Review
 * @layer    ui
 * @stability stable
 *
 * Review page, route `/review/:runId/:tab?`. Loads the run, shows the verdict hero, the 5-step flow
 * stepper and the tab bar (tab kept in the URL so links and the back button work), mounts the active tab
 * and the evidence drawer. Officer decisions are optimistic (see useRunData).
 *
 * Props: route = {params:{runId, tab?}}. Feature tabs by other modules are lazy (see features/review/tabs.js).
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../app/api";
import { navigate } from "../app/router";
import { Button, Callout, EmptyState, Icon, Skeleton, Tabs } from "../app/ui";
import EvidenceDrawer from "../features/review/EvidenceDrawer";
import FlowStepper from "../features/review/FlowStepper";
import TabPanels from "../features/review/TabPanels";
import VerdictHero from "../features/review/VerdictHero";
import { dprTitle } from "../features/review/shared";
import { resolveTab, tabsForRun } from "../features/review/tabs";
import useRunData from "../features/review/useRunData";
import "../features/review/review.css";

/** Loading skeleton shaped like the page. */
const ReviewSkeleton = () => <div className="page" aria-busy="true"><Skeleton h={30} w="45%" /><div style={{ height: 16 }} /><Skeleton h={170} /><div style={{ height: 16 }} /><Skeleton h={64} /></div>;

/** @param {{route:{params:{runId:string, tab?:string}}}} props */
export default function ReviewPage({ route }) {
  const { runId } = route.params;
  const tab = resolveTab(route.params.tab);
  const { run, loading, error, decide, bulk, replaceFinding } = useRunData(runId);
  const [selection, setSelection] = useState(null); // {id, ids}

  useEffect(() => {
    try { localStorage.setItem("activeRun", runId); } catch { /* storage blocked */ }
    setSelection(null);
  }, [runId]);
  useEffect(() => { if (run) api.post("/api/visit", { run: runId, tab }).catch(() => {}); }, [run?.id, tab]); // eslint-disable-line react-hooks/exhaustive-deps

  const goTab = useCallback(id => navigate(`/review/${runId}/${id}`), [runId]);
  const goLibrary = useCallback(() => navigate(`/library/${runId}`), [runId]);
  const closeDrawer = useCallback(() => setSelection(null), []);
  const openFinding = useCallback((f, list) => { if (f) setSelection({ id: f.id, ids: (list || []).map(x => x.id) }); }, []);
  const selectFinding = useCallback(f => setSelection(s => ({ id: f.id, ids: s?.ids || [] })), []);

  const tabs = useMemo(() => (run ? tabsForRun(run) : []), [run]);
  const selected = run && selection ? run.findings.find(f => f.id === selection.id) : null;
  const navList = useMemo(() => {
    if (!run || !selection) return [];
    const byId = new Map(run.findings.map(f => [f.id, f]));
    const ordered = selection.ids.map(id => byId.get(id)).filter(Boolean);
    return ordered.length ? ordered : run.findings;
  }, [run, selection]);

  if (loading && !run) return <ReviewSkeleton />;
  if (error || !run) {
    return <div className="page"><EmptyState icon="search" title="This analysis could not be opened" action={<Button href="#/history">Open saved analyses</Button>}>
      {error || "It may have been removed."}</EmptyState></div>;
  }
  const ctx = { openFinding, decide, bulk, selectedId: selected?.id, goLibrary };
  return <div className="page review">
    <header className="rv-head">
      <Button variant="ghost" size="sm" icon="back" href="#/">Upload another DPR</Button>
      <h1 className="rv-title">{dprTitle(run)}</h1>
      <p className="small muted">{`${run.created} · compared with ${run.profile_name}`}
        {run.llm?.used ? <span className="chip accent" style={{ marginLeft: 8 }}><Icon name="sparkles" size={14} /> AI used</span> : <span className="chip" style={{ marginLeft: 8 }}><Icon name="cpu" size={14} /> Rules only</span>}
        {run.showcase && <span className="chip accent" style={{ marginLeft: 8 }}><Icon name="pin" size={14} /> Saved analysis</span>}</p>
    </header>
    <VerdictHero run={run} />
    <FlowStepper run={run} tab={tab} onGoTab={goTab} onGoLibrary={goLibrary} />
    {run.cross_stale && <Callout tone="warn">Documents changed since the last cross-validation run. Re-run it in the Library.</Callout>}
    <Tabs tabs={tabs} value={tab} onChange={goTab} label="Review sections" />
    <div className="rv-panel" role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
      <TabPanels key={tab} tab={tab} run={run} ctx={ctx} />
    </div>
    {selected && <EvidenceDrawer finding={selected} list={navList} runId={run.id} onSelect={selectFinding} onClose={closeDrawer} onDecide={decide} onUpdated={replaceFinding} />}
  </div>;
}
