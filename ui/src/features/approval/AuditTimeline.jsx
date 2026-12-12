/**
 * @module   features/approval/AuditTimeline
 * @layer    ui
 * @stability beta
 *
 * Read-only, animated vertical audit timeline of a run: analysis, every approval-level action (who, role, when,
 * decision, note, hash) and, collapsed by default, individual observation decisions. Above it a "what changed
 * since you last viewed" diff; the last-viewed time is kept per officer and run in localStorage and advances
 * when the officer presses "Mark as seen" or leaves the run.
 *
 * Props: `run` ({id, approval?, findings?, created?}); optional `events` + `integrity` when the caller already
 * holds the brief payload (otherwise `GET /api/runs/:id/approval/timeline` is fetched; if that fails the events
 * are derived client-side from `run.approval.log` and the findings' `decided_at`).
 * Reduced motion: the CSS animations are disabled and everything renders in its final state.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { useApi, useOfficer } from "../../app/api";
import { Button, Chip, Callout, Icon, Skeleton } from "../../app/ui";
import { t } from "./t";
import { getLastViewed, markViewed } from "./api";

const stamp = s => { const d = new Date(String(s || "").replace(" ", "T")); return isNaN(d) ? 0 : d.getTime() / 1000; };

/** Client-side fallback mirroring the server's timeline from a full run object. */
function derive(run) {
  const ev = [{ ts: stamp(run.created), at: run.created || "", type: "created", actor: "DPR Drishti", role: "", stage: "", action: "analysed", text: `Analysis completed: ${(run.findings || []).length} observations for officer review.`, hash: "" }];
  for (const e of (run.approval && run.approval.log) || [])
    ev.push({ ts: stamp(e.at), at: e.at, type: "approval", actor: e.actor, role: e.role, stage: e.stage, action: e.action, text: `${e.action} at ${e.stage_name}${e.comment ? ": " + e.comment : ""}${e.conditions ? " | Conditions: " + e.conditions.join("; ") : ""}`, hash: e.hash || "" });
  for (const f of run.findings || []) if (f.decided_at)
    ev.push({ ts: f.decided_at, at: new Date(f.decided_at * 1000).toLocaleString(), type: "decision", actor: f.decided_name || "", role: f.decided_by || "", stage: "", action: f.decision || "reopened", text: `${f.id} ${f.decision || "reopened"}: ${f.title}${f.note ? " - " + f.note : ""}`, hash: "" });
  return ev.sort((a, b) => a.ts - b.ts);
}

const LABEL = { approve: "Forwarded / approved", recommend: "Recommended", return: "Returned to previous level", reject: "Rejected", analysed: "Analysed", accept: "Accepted", dismiss: "Dismissed", reopened: "Reopened" };
const body = e => (e.type === "approval" ? e.text.replace(/^[^:|]*?(: | \| |$)/, "").trim() : e.text);

function Item({ e, fresh, i }) {
  const cls = e.type === "approval" ? e.action : e.type === "created" ? "ok" : "";
  const label = e.type === "approval" && e.action === "approve" && e.stage === "apex" ? "Approved" : LABEL[e.action] || e.action;
  return <li className={`${cls} ${fresh ? "fresh" : ""}`} style={{ animationDelay: Math.min(i * 50, 500) + "ms" }}>
    <div className="row" style={{ gap: 8 }}>
      <b>{t(label)}</b>{fresh && <Chip tone="accent">{t("New")}</Chip>}
      <span className="small muted tnum">{e.at}</span></div>
    <div className="small">{e.actor}{e.role && <span className="muted"> · {t(e.role)}</span>}</div>
    {body(e) && <p className="small" style={{ margin: "4px 0 0", overflowWrap: "anywhere" }}>{body(e)}</p>}
    {e.hash && <code className="tiny muted" title={`${t("Hash-chain entry")} ${e.hash}`}>#{e.hash.slice(0, 8)}</code>}
  </li>;
}

/** @param {{run:{id:string}, events?:object[], integrity?:{ok:boolean,entries?:number,broken_at?:number}}} p */
export default function AuditTimeline({ run, events, integrity }) {
  const me = useOfficer(); const oid = me ? me.id : "anon";
  const remote = useApi(events ? null : `/api/runs/${run.id}/approval/timeline`);
  const [seen, setSeen] = useState(() => getLastViewed(oid, run.id));
  const [showDec, setShowDec] = useState(false);
  const list = useMemo(() => events || (remote.data && remote.data.events) || (remote.error && run.findings ? derive(run) : null), [events, remote.data, remote.error, run]);
  const integ = integrity || (remote.data && remote.data.log_integrity);
  const live = useRef(run.id); live.current = run.id;
  useEffect(() => () => markViewed(oid, live.current), [oid, run.id]);
  if (!list) return remote.error ? <Callout tone="error">{remote.error}</Callout> : <div className="stack" aria-busy="true"><Skeleton h={18} w="60%" /><Skeleton h={18} w="80%" /><Skeleton h={18} w="50%" /></div>;
  const fresh = e => seen > 0 && e.ts > seen && e.type !== "created";
  const changes = list.filter(fresh), decs = list.filter(e => e.type === "decision");
  const shown = list.filter(e => showDec || e.type !== "decision");
  const mark = () => { markViewed(oid, run.id); setSeen(Date.now() / 1000); };
  return <section aria-label={t("Audit timeline")}>
    <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
      <h3 style={{ margin: 0 }}>{t("Audit timeline")}</h3>
      {integ && <Chip tone={integ.ok ? "ok" : "critical"} icon={integ.ok ? "verified" : "fail"}>{integ.ok ? `${t("Log verified")} · ${integ.entries ?? 0} ${t("entries")}` : `${t("Log tampered at entry")} ${integ.broken_at}`}</Chip>}</div>
    <div className="callout" role="status" style={{ marginBottom: "var(--s-4)" }}><Icon name="clock" /><div>
      {seen === 0 ? <span>{t("First time you open this run - the full history is shown below.")}</span>
        : changes.length === 0 ? <span>{t("Nothing has changed since you last viewed this run.")} <span className="muted tnum">({new Date(seen * 1000).toLocaleString()})</span></span>
        : <><b>{t("Since you last viewed")}</b> <span className="muted tnum">({new Date(seen * 1000).toLocaleString()})</span>: {changes.filter(c => c.type === "approval").length} {t("level actions")}, {changes.filter(c => c.type === "decision").length} {t("observation decisions")}.
          <ul className="small" style={{ margin: "4px 0 0", paddingLeft: 18 }}>{changes.filter(c => c.type === "approval").map((c, i) => <li key={i}>{c.actor} - {t(LABEL[c.action] || c.action)}{body(c) ? `: ${body(c)}` : ""}</li>)}</ul></>}
      {seen === 0 || changes.length > 0 ? <div style={{ marginTop: 6 }}><Button size="sm" variant="ghost" onClick={mark}>{t("Mark as seen")}</Button></div> : null}
    </div></div>
    <ol className="ap-tl">{shown.map((e, i) => <Item key={i} e={e} fresh={fresh(e)} i={i} />)}</ol>
    {decs.length > 0 && <label className="row small" style={{ gap: 8, minHeight: 44 }}><input type="checkbox" checked={showDec} onChange={e => setShowDec(e.target.checked)} />{t("Show individual observation decisions")} ({decs.length})</label>}
  </section>;
}
