/**
 * @module   pages/Review
 * @layer    ui
 * @stability stable
 *
 * Review page, route `/review/:runId/:tab?`. Loads the run and shows a breadcrumb, the compact verdict hero, a
 * slim flow stepper and a sticky strip (summary bar that appears once the hero scrolls away + the scrollable
 * tab bar), so the tabs sit above the fold at 1280x800. The tab is kept in the URL (links and the back button
 * work). Mounts the active tab and the evidence drawer. Decisions are optimistic (see useRunData); dismissing a
 * Critical or Major observation asks for a reason first. Saved (showcase) analyses are read only: a banner offers
 * "Make my copy" and no decision controls are shown. The document title follows the run and tab.
 *
 * Props: route = {params:{runId, tab?}}. Feature tabs by other modules are lazy (see features/review/tabs.js).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../app/api";
import { navigate } from "../app/router";
import { Button, Callout, EmptyState, Icon, Skeleton, Tabs } from "../app/ui";
import HindiNote from "../app/HindiNote";
import ReadOnlyBanner, { isReadOnly } from "../app/ReadOnlyBanner";
import DismissNote, { needsNote } from "../features/review/DismissNote";
import EvidenceDrawer from "../features/review/EvidenceDrawer";
import FlowStepper from "../features/review/FlowStepper";
import SummaryBar from "../features/review/SummaryBar";
import TabPanels from "../features/review/TabPanels";
import VerdictHero from "../features/review/VerdictHero";
import { dprTitle } from "../features/review/shared";
import { resolveTab, tabsForRun } from "../features/review/tabs";
import useRunData from "../features/review/useRunData";
import "../features/review/review.css";
import "../features/review/review-compact.css";

/** Loading skeleton shaped like the page. */
const ReviewSkeleton = () => <div className="page" aria-busy="true"><Skeleton h={30} w="45%" /><div style={{ height: 16 }} /><Skeleton h={150} /><div style={{ height: 16 }} /><Skeleton h={64} /></div>;

/** True while `ref` is on screen (hero visibility drives the sticky summary bar). */
function useOnScreen(ref, active) {
  const [on, setOn] = useState(true);
  useEffect(() => {
    if (!active || !ref.current || !window.IntersectionObserver) return undefined;
    const io = new IntersectionObserver(([e]) => setOn(e.isIntersecting), { rootMargin: "-70px 0px 0px 0px" });
    io.observe(ref.current); return () => io.disconnect();
  }, [ref, active]);
  return on;
}

/** @param {{route:{params:{runId:string, tab?:string}}}} props */
export default function ReviewPage({ route }) {
  const { runId } = route.params;
  const tab = resolveTab(route.params.tab);
  const { run, loading, error, decide, bulk, replaceFinding } = useRunData(runId);
  const [selection, setSelection] = useState(null); // {id, ids}
  const [noteFor, setNoteFor] = useState(null);     // finding awaiting a dismissal reason
  const heroRef = useRef(null);
  const heroOn = useOnScreen(heroRef, !!run);

  useEffect(() => {
    try { localStorage.setItem("activeRun", runId); } catch { /* storage blocked */ }
    setSelection(null);
  }, [runId]);
  useEffect(() => { if (run) api.post("/api/visit", { run: runId, tab }).catch(() => {}); }, [run?.id, tab]); // eslint-disable-line react-hooks/exhaustive-deps

  const goTab = useCallback(id => navigate(`/review/${runId}/${id}`), [runId]);
  const goLibrary = useCallback(() => navigate(`/library/${runId}`), [runId]);
  const closeDrawer = useCallback(() => setSelection(null), []);
  const goFromDrawer = useCallback(id => { setSelection(null); goTab(id); }, [goTab]);
  const openFinding = useCallback((f, list) => { if (f) setSelection({ id: f.id, ids: (list || []).map(x => x.id) }); }, []);
  const selectFinding = useCallback(f => setSelection(s => ({ id: f.id, ids: s?.ids || [] })), []);
  /** Decide, asking for a written reason first when dismissing a Critical / Major observation. */
  const decideAsk = useCallback((f, d) => (d === "dismiss" && needsNote(f) ? setNoteFor(f) : decide(f, d)), [decide]);

  const tabs = useMemo(() => (run ? tabsForRun(run) : []), [run]);
  const title = run ? dprTitle(run) : "";
  const tabLabel = tabs.find(t => t.id === tab)?.label || "";
  useEffect(() => { if (run) document.title = `${tabLabel} - ${title} - DPR Drishti`; }, [run, tabLabel, title]);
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
  const readOnly = isReadOnly(run);   // saved analyses cannot be decided: no buttons are offered, the banner offers a copy
  const ctx = { openFinding, decide: readOnly ? undefined : decideAsk, bulk: readOnly ? undefined : bulk, selectedId: selected?.id, goLibrary };
  return <div className="page review">
    <header className="rv-head">
      <nav aria-label="Breadcrumb" className="crumbs small"><a href="#/">Home</a><Icon name="right" size={14} /><a href="#/history">Analyses</a><Icon name="right" size={14} /><span aria-current="page">{tabLabel}</span></nav>
      <div className="rv-titlerow">
        <h1 className="rv-title" lang="en">{title}</h1>
        <Button variant="ghost" size="sm" icon="upload" href="#/">Upload another DPR</Button>
      </div>
      <p className="small muted rv-meta">{`${run.created} · compared with ${run.profile_name}`}
        {run.llm?.used ? <span className="chip accent" style={{ marginLeft: 8 }}><Icon name="sparkles" size={14} /> AI used</span> : <span className="chip" style={{ marginLeft: 8 }}><Icon name="cpu" size={14} /> Rules only</span>}
        {run.showcase && <span className="chip accent" style={{ marginLeft: 8 }}><Icon name="pin" size={14} /> Saved analysis</span>}</p>
    </header>
    <ReadOnlyBanner run={run} />
    <HindiNote />
    <div ref={heroRef}><VerdictHero run={run} /></div>
    <FlowStepper run={run} tab={tab} onGoTab={goTab} onGoLibrary={goLibrary} />
    {run.cross_stale && <Callout tone="warn">Documents changed since the last cross-validation run. Re-run it in the Library.</Callout>}
    <div className="rv-sticky">
      <SummaryBar run={run} show={!heroOn} />
      <Tabs tabs={tabs} value={tab} onChange={goTab} label="Review sections" controls />
    </div>
    <div className="rv-panel" role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
      <TabPanels key={tab} tab={tab} run={run} ctx={ctx} />
    </div>
    {selected && <EvidenceDrawer finding={selected} list={navList} runId={run.id} run={run} onSelect={selectFinding} onClose={closeDrawer} onGoTab={goFromDrawer} onDecide={readOnly ? undefined : decideAsk} onUpdated={replaceFinding} />}
    <DismissNote open={!!noteFor} subject={noteFor ? `${noteFor.id} is ${noteFor.severity}.` : ""} onClose={() => setNoteFor(null)}
      onConfirm={note => { const f = noteFor; setNoteFor(null); decide(f, "dismiss", note); }} />
  </div>;
}
