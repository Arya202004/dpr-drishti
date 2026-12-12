/**
 * @module   features/approval/ScrutinyDesk
 * @layer    ui
 * @stability beta
 *
 * Level 1 (PIU / section officer) view. A work queue of runs awaiting first scrutiny with completion meters,
 * a returned-by-higher-level banner, quick accept / dismiss / escalate triage on the most severe undecided
 * observations, bulk actions behind a confirmation, and "Forward to Level 2" gated on a required scrutiny note.
 * Props: see pages/Approvals ({me, level, queue, rid, select, brief, since, refresh, perm}).
 */
import { useEffect, useState } from "react";
import { Button, Callout, Card, Chip, Meter, SeverityChip } from "../../app/ui";
import { api } from "../../app/api";
import DismissNote, { needsNote } from "../review/DismissNote";
import { Reveal } from "../../app/motion";
import { t } from "./t";
import { useToast } from "../../app/ui";
import { act } from "./api";
import AuditTimeline from "./AuditTimeline";
import { H, NoteDialog, SeverityList, Tile, VerdictChip, ViewSkeleton, ViewError, critLine } from "./ui";

function QueueCards({ items, rid, select }) {
  return <div className="grid g3" role="list" aria-label={t("My queue")}>
    {items.map((it, i) => <Reveal key={it.run_id} delay={i * 50} role="listitem">
      <Card interactive style={{ borderColor: it.run_id === rid ? "var(--primary)" : undefined, height: "100%" }}>
        <div className="stack" style={{ gap: 8 }}>
          <b style={{ overflowWrap: "anywhere" }}>{it.title || it.run_id}</b>
          <div className="row"><VerdictChip state={it.verdict} />{it.pinned && <Chip icon="pin">{t("Pinned")}</Chip>}</div>
          <Meter value={it.pct / 100} label={t("Observations decided")} />
          <div className="small muted tnum">{it.decided}/{it.total} {t("decided")} ({it.pct}%) · {t(critLine(it))}{it.major_open > 0 && <> · {it.major_open} {t("Major awaiting decision")}</>}</div>
          {it.returned && <Callout tone="warn"><b>{t("Returned by")} {it.returned.by}:</b> {it.returned.reason}</Callout>}
          <Button size="sm" variant={it.run_id === rid ? "secondary" : "primary"} onClick={() => select(it.run_id)} aria-pressed={it.run_id === rid}>{it.run_id === rid ? t("Open below") : t("Start scrutiny")}</Button>
        </div></Card></Reveal>)}
  </div>;
}

function TriageRow({ f, rid, busy, onAct }) {
  return <div className="ap-row" role="group" aria-label={`${f.id} ${f.title}`}>
    <div style={{ flex: 1, minWidth: 0 }}>
      <div className="row" style={{ gap: 8 }}><SeverityChip sev={f.severity} /><span className="tiny muted tnum">{f.id}</span><span className="tiny muted">{f.category}</span>{f.escalated && <Chip tone="accent" icon="alert">{t("Flagged for Level 2")}</Chip>}</div>
      <div style={{ marginTop: 4, overflowWrap: "anywhere" }}>{f.title}</div>
      <a className="small" href={`#/review/${rid}`}>{t("Open evidence")}</a></div>
    <div className="row" style={{ gap: 6 }}>
      <Button size="sm" variant="secondary" icon="ok" disabled={busy} onClick={() => onAct(f, "accept")}>{t("Accept")}</Button>
      <Button size="sm" variant="ghost" icon="close" disabled={busy} onClick={() => onAct(f, "dismiss")}>{t("Dismiss")}</Button>
      <Button size="sm" variant="ghost" icon="alert" disabled={busy} aria-pressed={f.escalated} onClick={() => onAct(f, f.escalated ? "unflag" : "flag")}>{f.escalated ? t("Unflag") : t("Flag for L2")}</Button></div>
  </div>;
}

/** Level 1 view. */
export default function ScrutinyDesk({ queue, rid, select, brief, refresh, perm, onDone }) {
  const toast = useToast();
  const [busy, setBusy] = useState(null), [dlg, setDlg] = useState(null), [err, setErr] = useState("");
  const b = brief.data;
  const [noteFor, setNoteFor] = useState(null), [titles, setTitles] = useState({});
  useEffect(() => {                       // titles of the observations a bulk dialog will list (the brief only carries ids)
    if (!dlg || dlg.k === "fwd") return;
    api.get(`/api/runs/${rid}`).then(r => r && r.findings && setTitles(Object.fromEntries(r.findings.map(f => [f.id, f])))).catch(() => {});
  }, [dlg, rid]);
  const decide = async (f, what, note = "") => {
    if (what === "dismiss" && needsNote(f) && !note) { setNoteFor(f); return; }   // Critical / Major need a written reason
    setBusy(f.id); setErr("");
    const r = what === "flag" || what === "unflag" ? await act.escalate(rid, f.id, what === "flag", "Flagged for technical review") : await act.decide(rid, f.id, what, note);
    setBusy(null); r.ok ? refresh() : setErr(r.error);
  };
  const bulk = async (ids, decision, note) => { const r = await act.bulk(rid, ids, decision, note); if (r.ok) { setDlg(null); toast(`${r.data.updated} ${t("observations updated")}`); refresh(); } return r; };
  const forward = async note => { const r = await act.forward(rid, note); if (r.ok) { setDlg(null); onDone(r, "Forwarded to"); refresh(); } return r; };
  const crit = b && b.bulk.pending_critical, mn = b && b.bulk.pending_minor_advisory;
  return <div className="stack" style={{ gap: "var(--s-5)" }}>
    <QueueCards items={queue.items} rid={rid} select={select} />
    {brief.loading && !b && <ViewSkeleton />}
    {brief.error && <ViewError error={brief.error} onRetry={brief.reload} />}
    {b && <section aria-labelledby="l1-h">
      <h2 id="l1-h" style={{ overflowWrap: "anywhere" }}>{b.name}</h2>
      {!perm.ok && <Callout tone="info">{t(perm.why)}</Callout>}
      <div className="grid g4" style={{ margin: "var(--s-3) 0" }}>
        <Tile label="Decided" value={`${b.meter.decided}/${b.meter.total}`} /><Tile label="Critical awaiting decision" value={b.meter.pending.Critical} tone={b.meter.pending.Critical ? "var(--sev-critical-text)" : undefined} />
        <Tile label="Major awaiting decision" value={b.meter.pending.Major} /><Tile label="Minor / Advisory awaiting decision" value={b.meter.pending.Minor + b.meter.pending.Advisory} /></div>
      <Meter value={b.meter.pct / 100} label={t("Completion")} />
      <H right={perm.ok && <div className="row">
        {crit.length > 0 && <Button size="sm" variant="secondary" onClick={() => setDlg({ k: "crit" })}>{t("Accept all pending Critical")} ({crit.length})</Button>}
        {mn.length > 0 && <Button size="sm" variant="ghost" onClick={() => setDlg({ k: "minor" })}>{t("Dismiss all pending Minor/Advisory")} ({mn.length})</Button>}</div>}>Triage - most severe undecided first</H>
      {err && <Callout tone="error">{err}</Callout>}
      {b.triage.length === 0 ? <Callout tone="info" icon="ok">{t("Every observation has a decision. You can forward this run.")}</Callout>
        : b.triage.map(f => perm.ok ? <TriageRow key={f.id} f={f} rid={rid} busy={busy === f.id} onAct={decide} />
          : <div className="ap-row" key={f.id}><SeverityChip sev={f.severity} /><span>{f.title}</span></div>)}
      {b.meter.pending.Critical + b.meter.pending.Major + b.meter.pending.Minor + b.meter.pending.Advisory > b.triage.length && <p className="small muted">{t("Showing the 25 most severe; decide these to reveal the rest.")}</p>}
      <div className="ap-sticky row" style={{ justifyContent: "space-between", marginTop: "var(--s-4)" }}>
        <span className="small muted">{b.forward.ready ? t("Ready: no Critical observation is undecided.") : `${b.forward.blocked_by} ${t("Critical observation(s) still need a decision before forwarding.")}`}</span>
        <Button icon="route" disabled={!perm.ok || !b.forward.ready} onClick={() => setDlg({ k: "fwd" })} title={!perm.ok ? t(perm.why) : undefined}>{t("Forward to Level 2")}</Button></div>
      <details style={{ marginTop: "var(--s-5)" }}><summary style={{ cursor: "pointer", minHeight: 44, display: "flex", alignItems: "center" }}>{t("Audit timeline")}</summary>
        <AuditTimeline run={{ id: rid }} events={b.timeline} integrity={b.log_integrity} /></details>
    </section>}
    <NoteDialog open={dlg && dlg.k === "fwd"} title={t("Forward to Level 2 - Technical review")} label={t("Scrutiny note for Level 2")} confirmLabel={t("Forward")} onClose={() => setDlg(null)} onConfirm={forward}>
      <p className="small muted">{t("Level 2 reads this note first and will not repeat your triage. Summarise what you checked and what needs a technical eye.")}</p></NoteDialog>
    <NoteDialog open={dlg && dlg.k === "minor"} required={false} title={t("Dismiss all pending Minor and Advisory?")} label={t("Note (optional)")} confirmLabel={t("Dismiss all")} onClose={() => setDlg(null)} onConfirm={n => bulk(mn, "dismiss", n || "Bulk dismissed at scrutiny")}>
      <Callout tone="warn">{mn && mn.length} {t("observations will be marked dismissed under your name. You can reopen any of them later.")}</Callout>
      <SeverityList ids={mn || []} byId={titles} /></NoteDialog>
    <NoteDialog open={dlg && dlg.k === "crit"} required={false} title={t("Accept all pending Critical?")} label={t("Note (optional)")} confirmLabel={t("Accept all")} onClose={() => setDlg(null)} onConfirm={n => bulk(crit, "accept", n || "Bulk accepted at scrutiny")}>
      <Callout tone="warn">{crit && crit.length} {t("Critical observations will be marked accepted under your name.")}</Callout><SeverityList ids={crit || []} byId={titles} /></NoteDialog>
    <DismissNote open={!!noteFor} subject={noteFor ? `${noteFor.id} is ${noteFor.severity}.` : ""} onClose={() => setNoteFor(null)} onConfirm={n => { const f = noteFor; setNoteFor(null); decide(f, "dismiss", n); }} />
  </div>;
}
