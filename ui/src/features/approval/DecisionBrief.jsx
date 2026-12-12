/**
 * @module   features/approval/DecisionBrief
 * @layer    ui
 * @stability beta
 *
 * Level 3 (chief engineer / competent authority) view: an auto-summarised one-page brief. Verdict and reason,
 * key figures stated in the DPR, severity donut and chainage heat-strip, top risks, unresolved Critical/Major
 * items, who decided what, a compliance checklist by verification area, and the machine conclusion. Actions:
 * recommend, return with reason, forward to Level 4. Prints cleanly (rail and action bar hidden). Props: see pages/Approvals.
 */
import { Button, Callout, Icon, SeverityChip } from "../../app/ui";
import { t } from "./t";
import { HeatStrip, SeverityDonut } from "./charts";
import AuditTimeline from "./AuditTimeline";
import HandoffBar from "./handoff";
import { H, QueueRail, Tile, VerdictChip, ViewError, ViewSkeleton , SecondLook } from "./ui";

const fmt = f => `${Number(f.value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}${f.unit ? " " + f.unit : ""}`;

/** Level 3 view. */
export default function DecisionBrief({ queue, rid, select, brief, refresh, perm, onDone }) {
  const b = brief.data;
  return <div className="ap-grid">
    <QueueRail items={queue.items} selected={rid} onSelect={select} />
    <div style={{ minWidth: 0 }}>
      {brief.loading && !b && <ViewSkeleton />}
      {brief.error && <ViewError error={brief.error} onRetry={brief.reload} />}
      {b && <article className="ap-paper" aria-labelledby="l3-h">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <span className="small muted">{t("Decision brief")} · {t(b.stage)}</span>
          <Button size="sm" variant="ghost" icon="print" className="no-print" onClick={() => window.print()}>{t("Print brief")}</Button></div>
        <h2 id="l3-h" style={{ fontFamily: "var(--font-display)", fontSize: 26, margin: "6px 0 var(--s-3)", overflowWrap: "anywhere" }}>{b.name}</h2>
        <Callout tone={b.verdict.state === "valid" ? "info" : b.verdict.state === "revise" ? "warn" : "error"} icon={b.verdict.state === "valid" ? "ok" : "warn"}>
          <div><VerdictChip state={b.verdict.state} /><p style={{ margin: "6px 0 0" }}>{b.verdict.reason}</p>
            <p className="tiny muted" style={{ margin: "4px 0 0" }}>{t("Indicative only - the competent authority decides.")}</p></div></Callout>
        <SecondLook items={b.second_look} />
        <div className="grid g4" style={{ margin: "var(--s-4) 0" }}>
          <Tile label="Critical" value={b.verdict.critical} tone={b.verdict.critical ? "var(--sev-critical-text)" : undefined} /><Tile label="Major" value={b.verdict.major} />
          <Tile label="Observations decided (all documents)" value={`${b.meter.decided}/${b.meter.total}`} /><Tile label="Unresolved Critical/Major" value={b.unresolved.length} /></div>
        {b.facts.length > 0 && <><H>Key figures stated in the DPR</H>
          <dl className="grid g3" style={{ margin: 0 }}>{b.facts.map(f => <div key={f.key} className="ap-tile"><dt className="small muted">{f.label}</dt><dd style={{ margin: 0, fontWeight: 700, fontSize: 20 }} className="tnum">{fmt(f)}<span className="tiny muted" style={{ display: "block", fontWeight: 400, fontSize: 12 }}>p. {f.page}</span></dd></div>)}</dl></>}
        <H>Severity and corridor profile</H>
        <div className="grid g2"><SeverityDonut counts={b.charts.severity} /><div><div className="small muted" style={{ marginBottom: 6 }}>{t("Observations along the chainage")}</div><HeatStrip bins={b.charts.heat_strip} /></div></div>
        <H>Top risks</H>
        {b.top_risks.length === 0 ? <p className="small muted">{t("No Critical or Major observation.")}</p> : <ol style={{ paddingLeft: 20, margin: 0 }}>{b.top_risks.map(f => <li key={f.id} style={{ marginBottom: 8 }}><SeverityChip sev={f.severity} /> <span style={{ overflowWrap: "anywhere" }}>{f.title}</span> <span className="tiny muted">({f.id}{f.decision ? ` · ${t(f.decision === "accept" ? "accepted" : "dismissed")}` : ` · ${t("undecided")}`})</span></li>)}</ol>}
        <H>Unresolved items</H>
        {b.unresolved.length === 0 ? <Callout tone="info" icon="ok">{t("Every Critical and Major observation has an officer decision.")}</Callout>
          : <ul style={{ paddingLeft: 20, margin: 0 }}>{b.unresolved.map(f => <li key={f.id}><SeverityChip sev={f.severity} /> {f.title}</li>)}</ul>}
        <H>Who decided what</H>
        {Object.keys(b.who_decided).length === 0 ? <p className="small muted">{t("No observation decision has been recorded yet.")}</p> : <ul className="row" style={{ listStyle: "none", padding: 0, margin: 0 }}>{Object.entries(b.who_decided).map(([k, n]) => <li key={k} className="chip tnum">{k}: {n}</li>)}</ul>}
        <H>Compliance checklist</H>
        <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>{b.checklist.map(c => <li key={c.area} className="row" style={{ gap: 8, minHeight: 34, flexWrap: "nowrap" }}>
          <Icon name={c.status === "clear" ? "ok" : "warn"} style={{ color: c.status === "clear" ? "var(--ok-text)" : "var(--sev-major-text)", flex: "none" }} />
          <span style={{ flex: 1 }}>{c.area}</span><span className="small muted tnum">{c.status === "clear" ? t("clear") : `${c.critical} C · ${c.major} M`} · {c.total}</span></li>)}</ul>
        {b.conclusion && <><H>Conclusion (machine-generated)</H><p style={{ margin: 0 }}>{b.conclusion}</p></>}
        <div className="no-print" style={{ marginTop: "var(--s-5)" }}><AuditTimeline run={{ id: rid }} events={b.timeline} integrity={b.log_integrity} /></div>
      </article>}
      {b && <div style={{ maxWidth: 920, margin: "var(--s-4) auto 0" }}><HandoffBar level={3} rid={rid} brief={b} perm={perm} refresh={refresh} onDone={onDone} allowRecommend forwardLabel={t("Forward to Level 4 - Sanction")}
        blockedReason={b.meter.pending.Critical ? `${b.meter.pending.Critical} Critical observation(s) still need a decision before forwarding.` : ""} /></div>}
    </div>
  </div>;
}
