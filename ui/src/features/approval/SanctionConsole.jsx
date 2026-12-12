/**
 * @module   features/approval/SanctionConsole
 * @layer    ui
 * @stability beta
 *
 * Level 4 (final authority) view: executive summary only. Verdict, five key figures, machine summary points,
 * risk register (Critical/Major), tamper-evidence status of the hash-chained approval log, the full audit
 * trail, and the sanction actions: approve / approve with conditions / reject with reason, plus return to
 * Level 3. Approve is disabled with a plain reason while a Critical observation is undecided.
 * Props: see pages/Approvals.
 */
import { useState } from "react";
import { Button, Callout, Card, Chip, Icon, SeverityChip } from "../../app/ui";
import { CountUp } from "../../app/motion";
import { t } from "./t";
import { act } from "./api";
import AuditTimeline from "./AuditTimeline";
import ConcludeDialog from "./ConcludeDialog";
import { H, NoteDialog, QueueRail, SecondLook, VerdictChip, ViewError, ViewSkeleton } from "./ui";

function Integrity({ li }) {
  return <div className="ap-tile" role="status"><div className="row" style={{ flexWrap: "nowrap" }}>
    <Icon name={li.ok ? "verified" : "fail"} size={28} style={{ color: li.ok ? "var(--ok)" : "var(--sev-critical)", flex: "none" }} />
    <div><b style={{ fontSize: 16 }}>{li.ok ? t("Tamper-evidence: verified") : t("Tamper-evidence: BROKEN")}</b>
      <div className="small muted">{li.ok ? `${li.entries} ${t("hash-chained log entries re-computed and matched.")}` : `${t("Chain breaks at entry")} ${li.broken_at}. ${t("Do not sanction until the log is investigated.")}`}</div></div></div></div>;
}

/** Level 4 view. */
export default function SanctionConsole({ queue, rid, select, brief, refresh, perm, onDone }) {
  const [mode, setMode] = useState(null), [ret, setRet] = useState(false), [rec, setRec] = useState(false);
  const b = brief.data;
  const conclude = d => async ({ comment, conditions }) => { const r = await act.conclude(rid, d, comment, conditions); if (r.ok) { setMode(null); onDone(r, "closed"); refresh(); } return r; };
  const back = async reason => { const r = await act.back(rid, reason); if (r.ok) { setRet(false); onDone(r, "Returned to"); refresh(); } return r; };
  const recommend = async text => { const r = await act.recommend(rid, 3, text); if (r.ok) refresh(); return r; };
  const openCrit = b ? b.meter.pending.Critical : 0, can = perm.ok && perm.canApprove;
  const gate = (b && b.final_gate) || { blocked: false, reasons: [], needs_rationale: false };
  const noPlain = !can || !!openCrit || gate.blocked;                    // plain Approve
  const why = !perm.ok ? t(perm.why) : !perm.canApprove ? t("Only the Chairman can sanction; as Member you can recommend or return.") : openCrit ? `${openCrit} ${t("Critical observation(s) still need an officer decision, so sanction is disabled.")}` : gate.blocked ? t("Plain approval is not available for this file.") : "";
  return <div className="ap-grid">
    <QueueRail items={queue.items} selected={rid} onSelect={select} />
    <div className="stack" style={{ minWidth: 0, gap: "var(--s-5)" }}>
      {brief.loading && !b && <ViewSkeleton />}
      {brief.error && <ViewError error={brief.error} onRetry={brief.reload} />}
      {b && <>
        <section className="ap-console" aria-labelledby="l4-h">
          <span className="small muted">{t("Sanction console")} · {t(b.stage)}</span>
          <h2 id="l4-h" style={{ margin: "4px 0 var(--s-3)", color: "#fff", overflowWrap: "anywhere" }}>{b.name}</h2>
          <div className="row"><VerdictChip state={b.verdict.state} /><span className="small muted">{b.verdict.reason}</span></div>
          <div className="grid g3" style={{ margin: "var(--s-4) 0" }}>{b.key_figures.map((k, i) => <div className="ap-tile" key={k.label}><span className="small muted">{t(k.label)}</span>
            <b>{typeof k.value === "number" ? <CountUp value={k.value} duration={600 + i * 80} /> : k.value}</b></div>)}</div>
          <ul style={{ margin: 0, paddingLeft: 18 }} className="small">{b.summary.slice(0, 4).map((p, i) => <li key={i}>{p}</li>)}</ul>
        </section>
        {b.state !== "in_progress" && <Callout tone="info" icon="ok"><b>{t(`Workflow ${b.state}.`)}</b>{b.conditions.length > 0 && <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{b.conditions.map((c, i) => <li key={i}>{c}</li>)}</ul>}</Callout>}
        <SecondLook items={b.second_look} />
        <Integrity li={b.log_integrity} />
        <section aria-labelledby="rr-h"><H>Risk register</H>
          {b.risk_register.length === 0 ? <Callout tone="info" icon="ok">{t("No Critical or Major observation.")}</Callout>
            : <div role="table" aria-label={t("Risk register")}><div role="row" className="row tiny muted" style={{ padding: "0 12px" }}><span role="columnheader" style={{ width: 110 }}>{t("Severity")}</span><span role="columnheader" style={{ flex: 1 }}>{t("Observation")}</span><span role="columnheader" style={{ width: 90 }}>{t("Decision")}</span></div>
              {b.risk_register.map(f => <div role="row" className="ap-row" key={f.id} style={{ alignItems: "center" }}>
                <span role="cell" style={{ width: 110 }}><SeverityChip sev={f.severity} /></span><span role="cell" style={{ flex: 1, overflowWrap: "anywhere" }}>{f.title} <span className="tiny muted">{f.id}</span></span>
                <span role="cell" style={{ width: 90 }}>{f.decision ? <Chip tone={f.decision === "accept" ? "ok" : "major"}>{t(f.decision === "accept" ? "accepted" : "dismissed")}</Chip> : <Chip icon="clock">{t("undecided")}</Chip>}</span></div>)}</div>}
        </section>
        <Card><AuditTimeline run={{ id: rid }} events={b.timeline} integrity={b.log_integrity} /></Card>
        <div className="ap-sticky stack" style={{ gap: 8 }} id="l4-why">
          {why && <span className="small" style={{ color: (openCrit || gate.blocked) && perm.ok ? "var(--sev-critical-text)" : "var(--muted)" }}>{why}</span>}
          {can && !openCrit && gate.blocked && <ul className="small" style={{ margin: 0, paddingLeft: 18 }} aria-label={t("Why plain approval is blocked")}>{gate.reasons.map(r => <li key={r}>{r}</li>)}
            <li>{t("You can still approve with conditions (a written rationale is mandatory and is logged), reject, or return the file.")}</li></ul>}
          {rec && <Callout tone="info" icon="ok">{t("Recommendation recorded in the audit trail.")}</Callout>}
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <Button variant="ghost" icon="history" disabled={!perm.ok} onClick={() => setRet(true)}>{t("Return to Level 3")}</Button>
            {perm.ok && !perm.canApprove && <Button icon="verified" onClick={() => setMode("rec")}>{t("Record recommendation")}</Button>}
            <Button variant="danger" icon="fail" disabled={!can} onClick={() => setMode("reject")}>{t("Reject")}</Button>
            <Button variant="secondary" icon="alert" disabled={!can || !!openCrit} onClick={() => setMode("conditions")}>{t("Approve with conditions")}</Button>
            <Button icon="gavel" disabled={noPlain} aria-describedby={noPlain ? "l4-why" : undefined} onClick={() => setMode("approve")}>{t("Approve")}</Button></div></div>
        <ConcludeDialog gate={gate} mode={["approve", "conditions", "reject"].includes(mode) ? mode : null} onClose={() => setMode(null)} onConfirm={conclude(mode === "approve" ? "approve" : mode === "conditions" ? "approve_with_conditions" : "reject")} />
        <NoteDialog open={mode === "rec"} title={t("Record recommendation")} label={t("Recommendation (required)")} confirmLabel={t("Record")} onClose={() => setMode(null)} onConfirm={async x => { const r = await recommend(x); if (r.ok) { setMode(null); setRec(true); } return r; }} />
        <NoteDialog open={ret} variant="danger" title={t("Return to Level 3")} label={t("Reason for returning (required)")} confirmLabel={t("Return")} onClose={() => setRet(false)} onConfirm={back} />
      </>}
    </div>
  </div>;
}
