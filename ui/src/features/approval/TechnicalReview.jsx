/**
 * @module   features/approval/TechnicalReview
 * @layer    ui
 * @stability beta
 *
 * Level 2 (Regional / technical) view. Shows only what needs a second look: observations Level 1 escalated, every
 * Critical / Major, and Criticals Level 1 dismissed. Presents Level 1's hand-off note, a decisions diff
 * (accepted / dismissed / pending) with the L1 decision and note on each item, cross-document anomalies and
 * structure mismatches, and a return-with-reason / forward action bar. Props: see pages/Approvals.
 */
import { useState } from "react";
import { Button, Callout, Chip, SeverityChip, Tabs, TabPanel } from "../../app/ui";
import { t } from "./t";
import { act } from "./api";
import { StackBar } from "./charts";
import AuditTimeline from "./AuditTimeline";
import HandoffBar from "./handoff";
import { H, QueueRail, SecondLook, Tile, VerdictChip, ViewError, ViewSkeleton } from "./ui";

const L1Decision = ({ f }) => <span className="small">{f.decision === "accept" ? <Chip tone="ok" icon="ok">{t("L1 accepted")}</Chip> : f.decision === "dismiss" ? <Chip tone="major" icon="close">{t("L1 dismissed")}</Chip> : <Chip icon="clock">{t("L1 undecided")}</Chip>}{f.decided_name && <span className="muted"> {f.decided_name}</span>}</span>;

function Item({ f, rid, can, onAct, busy }) {
  const flip = f.decision === "dismiss" ? "accept" : f.decision === "accept" ? "dismiss" : null;
  return <div className="ap-row" style={f.decision === "dismiss" && f.severity === "Critical" ? { borderColor: "var(--sev-critical)" } : undefined}>
    <div style={{ flex: 1, minWidth: 0 }}>
      <div className="row" style={{ gap: 8 }}><SeverityChip sev={f.severity} /><span className="tiny muted tnum">{f.id}</span>{f.why.map(w => <Chip key={w} tone={/dismissed/.test(w) ? "critical" : /escalated/.test(w) ? "accent" : ""}>{t(w)}</Chip>)}</div>
      <div style={{ margin: "4px 0", overflowWrap: "anywhere" }}>{f.title}</div>
      <div className="row"><L1Decision f={f} /></div>
      {(f.note || f.escalation_note) && <blockquote className="small" style={{ margin: "6px 0 0", paddingLeft: 10, borderLeft: "3px solid var(--border-strong)" }}>{f.escalation_note || f.note}</blockquote>}
      <a className="small" href={`#/review/${rid}`}>{t("Open evidence")}</a></div>
    {can && <div className="row" style={{ gap: 6 }}>
      {f.decision ? <>
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => onAct(f, f.decision)}>{t("Uphold")}</Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAct(f, flip)}>{flip === "accept" ? t("Overturn: accept") : t("Overturn: dismiss")}</Button></>
        : <><Button size="sm" variant="secondary" disabled={busy} onClick={() => onAct(f, "accept")}>{t("Accept")}</Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAct(f, "dismiss")}>{t("Dismiss")}</Button></>}
    </div>}
  </div>;
}

/** Level 2 view. */
export default function TechnicalReview({ queue, rid, select, brief, refresh, perm, onDone }) {
  const [tab, setTab] = useState("items"), [busy, setBusy] = useState(null), [err, setErr] = useState("");
  const b = brief.data;
  const decide = async (f, d) => { setBusy(f.id); setErr(""); const r = await act.decide(rid, f.id, d, `L2 ${d === f.decision ? "upheld" : "overturned"}: ${f.decision || "decided"}`); setBusy(null); r.ok ? refresh() : setErr(r.error); };
  const last = b && b.l1_notes[b.l1_notes.length - 1];
  const ret = b && b.handoff && b.handoff.action === "return" && b.handoff.stage !== "piu" ? b.handoff : null;
  return <div className="ap-grid">
    <QueueRail items={queue.items} selected={rid} onSelect={select} />
    <section aria-labelledby="l2-h" className="stack" style={{ minWidth: 0 }}>
      {brief.loading && !b && <ViewSkeleton />}
      {brief.error && <ViewError error={brief.error} onRetry={brief.reload} />}
      {b && <>
        <div><h2 id="l2-h" style={{ margin: 0, overflowWrap: "anywhere" }}>{b.name}</h2><div className="row" style={{ marginTop: 6 }}><VerdictChip state={b.verdict.state} /><span className="small muted">{t(b.stage)}</span></div></div>
        <SecondLook items={b.second_look} />
        {ret && <Callout tone="warn"><b>{t("Returned to you by")} {ret.actor}:</b> {ret.comment}</Callout>}
        {last ? <Callout tone="info" icon="file"><div><b>{t("Level 1 hand-off")} - {last.actor}</b> <span className="muted tnum">{last.at}</span><br />{last.comment || <i>{t("No note")}</i>}</div></Callout> : <Callout tone="warn">{t("No Level 1 note is on file for this run.")}</Callout>}
        <H>Decisions diff - what Level 1 did</H>
        <div className="grid g2"><div className="stack"><StackBar label={t("Level 1 decisions")} parts={[{ label: "Accepted", value: b.l1_decisions.accepted, tone: "var(--ok)" }, { label: "Dismissed", value: b.l1_decisions.dismissed, tone: "var(--sev-major)" }, { label: "Undecided", value: b.l1_decisions.pending, tone: "var(--border-strong)" }]} /></div>
          <div className="grid g2"><Tile label="Items for you" value={b.review_items.length} /><Tile label="Dismissed Critical" value={b.l1_decisions.dismissed_critical.length} tone={b.l1_decisions.dismissed_critical.length ? "var(--sev-critical-text)" : undefined} /></div></div>
        <Tabs label={t("Technical review sections")} value={tab} onChange={setTab} tabs={[{ id: "items", label: t("Items for review"), count: b.review_items.length }, { id: "cross", label: t("Cross-document"), count: b.cross_anomalies.length }, { id: "struct", label: t("Structures"), count: b.structure_mismatches.length }, { id: "trail", label: t("Audit trail") }]} />
        {err && <Callout tone="error">{err}</Callout>}
        <TabPanel id="items" value={tab}>{b.review_items.length === 0 ? <Callout tone="info" icon="ok">{t("Nothing was escalated and there are no Critical or Major observations.")}</Callout>
          : b.review_items.map(f => <Item key={f.id} f={f} rid={rid} can={perm.ok} busy={busy === f.id} onAct={decide} />)}</TabPanel>
        <TabPanel id="cross" value={tab}>{b.cross_anomalies.length === 0 ? <Callout tone="info" icon="ok">{t("No cross-document anomalies.")}</Callout>
          : b.cross_anomalies.map(f => <div className="ap-row" key={f.id}><SeverityChip sev={f.severity} /><div style={{ overflowWrap: "anywhere" }}>{f.title}<div className="tiny muted">{f.id} · {f.category}</div></div></div>)}</TabPanel>
        <TabPanel id="struct" value={tab}>
          {b.structures && <p className="small muted tnum">{b.structures.consistent} {t("consistent")} · {b.structures.differs} {t("differ")} · {b.structures.partial} {t("partial")} ({t("of")} {b.structures.total})</p>}
          {b.structure_mismatches.length === 0 ? <Callout tone="info" icon="ok">{t("No structure mismatches between the schedule and the DPR.")}</Callout>
            : b.structure_mismatches.map((s, i) => <div className="ap-row" key={i}><Chip tone="major" icon="warn">{t(s.status)}</Chip><div><b className="tnum">{s.chainage}</b> {s.type}<div className="small muted">{s.note}</div></div></div>)}</TabPanel>
        <TabPanel id="trail" value={tab}><AuditTimeline run={{ id: rid }} events={b.timeline} integrity={b.log_integrity} /></TabPanel>
        <HandoffBar level={2} rid={rid} brief={b} perm={perm} refresh={refresh} onDone={onDone} blockedReason={b.meter.pending.Critical ? `${b.meter.pending.Critical} Critical observation(s) still need a decision before forwarding.` : ""} />
      </>}
    </section>
  </div>;
}
