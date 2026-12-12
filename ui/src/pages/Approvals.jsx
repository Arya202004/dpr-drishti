/**
 * @module   pages/Approvals
 * @layer    ui
 * @stability beta
 *
 * Route `#/approvals`. Role-based approval dashboards: one purpose-built view per approval level, chosen by the
 * signed-in officer's level (`useOfficer().level`): 1 Scrutiny desk, 2 Technical review, 3 Decision brief,
 * 4 Sanction console (features/approval/*, lazy-loaded). This container owns the queue, the selected run, the
 * per-level brief and the hand-off confirmation, and offers a discreet "View as level" switcher for evaluators
 * that changes only what is shown - actions still follow the signed-in officer's real level and role.
 * Saved sample analyses in a queue are read only (banner with "Make my copy"; "Load the sample into my queue" makes a
 * seeded copy through the same mechanism). Props: `{route}` (optional `route.params.runId` preselects a run).
 */
import { Suspense, lazy, useEffect, useState } from "react";
import { api, useOfficer } from "../app/api";
import { Button, Callout, EmptyState, Skeleton, useToast } from "../app/ui";
import HindiNote from "../app/HindiNote";
import ReadOnlyBanner from "../app/ReadOnlyBanner";
import { t } from "../features/approval/t";
import { useBrief, useQueue } from "../features/approval/api";
import { ApStyles, HandoffDone, ViewError, ViewSkeleton, canAct } from "../features/approval/ui";

const VIEWS = {
  1: lazy(() => import("../features/approval/ScrutinyDesk")), 2: lazy(() => import("../features/approval/TechnicalReview")),
  3: lazy(() => import("../features/approval/DecisionBrief")), 4: lazy(() => import("../features/approval/SanctionConsole")),
};
const TITLE = { 1: "Scrutiny desk", 2: "Technical review", 3: "Decision brief", 4: "Sanction console" };
const LEAD = {
  1: "Triage observations, then forward the run with a scrutiny note.", 2: "Only what Level 1 escalated or flagged Critical / Major reaches you.",
  3: "A one-page brief to recommend, return or forward.", 4: "Executive summary, risk register and tamper-evidence before you sanction.",
};
const EMPTY = {
  1: "No run is waiting for first scrutiny. Analyse a DPR from Home and it appears here.", 2: "Nothing has been forwarded to Technical review yet. Runs appear when Level 1 forwards them.",
  3: "No run is waiting for a decision brief. Runs appear when Level 2 forwards them.", 4: "No run is waiting for sanction. Runs appear when Level 3 forwards them.",
};
const KEY = "drishti.approval.viewLevel";
const WHY_EMPTY = "Runs reach a desk only when the level before forwards them, so a fresh visitor sees an empty queue. Load the sample to get a ready-made file waiting at your level and try the whole hand-off.";

export default function ApprovalsPage({ route }) {
  const me = useOfficer(); const toast = useToast(); const [seeding, setSeeding] = useState(false);
  const [view, setView] = useState(() => { try { return Number(localStorage.getItem(KEY)) || 0; } catch { return 0; } });
  const [sel, setSel] = useState(route.params.runId || null), [done, setDone] = useState(null);
  const level = view || (me ? me.level : 1);
  const queue = useQueue(level);
  const items = (queue.data && queue.data.items) || [];
  const rid = items.some(i => i.run_id === sel) ? sel : items.length ? items[0].run_id : null;
  const raw = useBrief(rid, level, me ? me.id : "anon");
  // useApi keeps the previous payload while refetching: never hand a view another level's / run's brief
  const fresh = raw.data && raw.data.level === level && raw.data.run_id === rid;
  const brief = { ...raw, data: fresh ? raw.data : null, loading: raw.loading || (!!raw.data && !fresh) };
  useEffect(() => { try { view ? localStorage.setItem(KEY, String(view)) : localStorage.removeItem(KEY); } catch { /* ignore */ } setDone(null); }, [view]);
  if (!me) return null;
  const refresh = () => { queue.reload(); brief.reload(); };
  const loadSample = async () => {
    setSeeding(true);
    const r = await api.post("/api/approval/seed-sample", {}).catch(() => ({ error: "Could not reach the server. Please try again." }));
    setSeeding(false);
    if (r.error) { toast(r.error, { tone: "error" }); return; }
    toast(r.message || "The sample is now in your queue.", { tone: "ok" });
    if (r.run_id) setSel(r.run_id);
    queue.reload();
  };
  const finished = (r, verb) => { setDone({ r, verb }); if (r.data && r.data.message) toast(r.data.message, { tone: "ok" }); };
  const View = VIEWS[level];
  const perm = canAct(me, brief.data, level);
  const preview = level !== me.level;
  return <div className="page">
    <ApStyles />
    <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start", marginBottom: "var(--s-4)" }}>
      <div><span className="small muted">{t("Level")} {level} · {t(me.stage_name)}</span><h1 style={{ margin: "2px 0" }}>{t(TITLE[level])}</h1><p className="muted" style={{ margin: 0 }}>{t(LEAD[level])}</p></div>
      <div className="ap-sw row small" style={{ gap: 6 }}><label htmlFor="ap-view" className="muted">{t("View as level")}</label>
        <select id="ap-view" value={view} onChange={e => setView(Number(e.target.value))}><option value={0}>{t("My level")} ({me.level})</option>{[1, 2, 3, 4].map(n => <option key={n} value={n}>{n} - {t(TITLE[n])}</option>)}</select></div>
    </div>
    {preview && <Callout tone="info" className="ap-sw">{t("Preview: you are viewing the Level")} {level} {t("screen. This changes the layout only; actions still follow your own level and role.")} <Button size="sm" variant="ghost" onClick={() => setView(0)}>{t("Back to my level")}</Button></Callout>}
    <HindiNote />
    {items.some(i => i.run_id === rid && (i.showcase || i.pinned)) && <ReadOnlyBanner run={{ id: rid, showcase: true }} />}
    {done && <div style={{ margin: "var(--s-3) 0" }}><HandoffDone result={done.r} verb={done.verb} onNext={() => setDone(null)} /></div>}
    <div style={{ marginTop: "var(--s-4)" }}>
      {queue.loading && !queue.data && <ViewSkeleton />}
      {queue.error && <ViewError error={queue.error} onRetry={queue.reload} />}
      {queue.data && !queue.error && items.length === 0 && <EmptyState icon="inbox" title={t("Your queue is clear")} action={<div className="row" style={{ justifyContent: "center" }}>
        {!preview && <Button icon="sparkles" loading={seeding} onClick={loadSample}>{t("Load the sample into my queue")}</Button>}
        {level === 1 ? <Button variant="secondary" href="#/">{t("Analyse a DPR")}</Button> : <Button variant="secondary" href="#/history">{t("See recent analyses")}</Button>}</div>}>
        <span style={{ display: "block" }}>{t(EMPTY[level])}</span><span className="small" style={{ display: "block", marginTop: 8 }}>{t(WHY_EMPTY)}</span></EmptyState>}
      {items.length > 0 && <Suspense fallback={<ViewSkeleton />}>
        <View key={level} queue={{ items }} rid={rid} select={setSel} brief={brief} refresh={refresh} perm={perm} onDone={finished} />
      </Suspense>}
    </div>
  </div>;
}
