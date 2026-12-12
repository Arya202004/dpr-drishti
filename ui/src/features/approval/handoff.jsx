/**
 * @module   features/approval/handoff
 * @layer    ui
 * @stability beta
 *
 * Sticky action bar shared by Levels 2 and 3: "Return to Level N-1" (reason required), and either
 * "Forward to Level N+1" (note required; roles allowed to approve the stage) or "Record recommendation"
 * (other roles of the stage, which cannot move the run). Shows the hand-off confirmation on success;
 * the server fires the notifications to the next (or previous) level.
 */
import { useState } from "react";
import { Button, Callout } from "../../app/ui";
import { t } from "./t";
import { act } from "./api";
import { NoteDialog } from "./ui";

/** @param {{level:number, rid:string, brief:object, perm:object, refresh:()=>void, onDone:(result,verb)=>void, blockedReason?:string, forwardLabel?:string}} p */
export default function HandoffBar({ level, rid, brief, perm, refresh, onDone, blockedReason, forwardLabel, allowRecommend }) {
  const [dlg, setDlg] = useState(null), [rec, setRec] = useState(false);
  const run = (fn, verb) => async text => { const r = await fn(text); if (r.ok) { setDlg(null); verb ? onDone(r, verb) : setRec(true); refresh(); } return r; };
  const prev = `Level ${level - 1}`, next = `Level ${level + 1}`;
  const fwdLabel = forwardLabel || `${t("Forward to")} ${next}`;
  return <div className="ap-sticky stack" style={{ gap: 8 }}>
    {rec && <Callout tone="info" icon="ok">{t("Recommendation recorded in the audit trail. The run stays with your level until the authorised officer forwards it.")}</Callout>}
    {!perm.ok && <span className="small muted">{t(perm.why)}</span>}
    {perm.ok && !perm.canApprove && <span className="small muted">{t("Your role can recommend but cannot forward at this stage; the stage's final authority forwards.")}</span>}
    {blockedReason && perm.ok && <span className="small" style={{ color: "var(--sev-critical-text)" }}>{t(blockedReason)}</span>}
    <div className="row" style={{ justifyContent: "flex-end" }}>
      <Button variant="secondary" icon="history" disabled={!perm.ok} onClick={() => setDlg("ret")}>{t("Return to")} {t(prev)}</Button>
      {perm.ok && (allowRecommend || !perm.canApprove) && <Button variant={perm.canApprove ? "secondary" : "primary"} icon="verified" onClick={() => setDlg("rec")}>{t("Record recommendation")}</Button>}
      {!(perm.ok && !perm.canApprove) && <Button icon="route" disabled={!perm.ok || !!blockedReason} onClick={() => setDlg("fwd")}>{fwdLabel}</Button>}
    </div>
    <NoteDialog open={dlg === "ret"} variant="danger" title={`${t("Return to")} ${t(prev)}`} label={t("Reason for returning (required)")} confirmLabel={t("Return")} onClose={() => setDlg(null)}
      onConfirm={run(x => act.back(rid, x), `Returned to`)}>
      <p className="small muted">{t("The previous level is notified with your reason and picks the run up where they left it - nothing they already decided is lost.")}</p></NoteDialog>
    <NoteDialog open={dlg === "fwd"} title={fwdLabel} label={t("Note for the next level (required)")} confirmLabel={t("Forward")} onClose={() => setDlg(null)}
      onConfirm={run(x => act.forward(rid, x), "Forwarded to")}>
      <p className="small muted">{t("State what you verified and what the next level should focus on, so nothing is re-done.")}</p></NoteDialog>
    <NoteDialog open={dlg === "rec"} title={t("Record recommendation")} label={t("Recommendation (required)")} confirmLabel={t("Record")} onClose={() => setDlg(null)}
      onConfirm={run(x => act.recommend(rid, brief.current_level - 1, x), null)} />
  </div>;
}
