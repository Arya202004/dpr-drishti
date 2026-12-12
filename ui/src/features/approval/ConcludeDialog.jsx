/**
 * @module   features/approval/ConcludeDialog
 * @layer    ui
 * @stability beta
 *
 * Final-authority dialog for Level 4: approve, approve with conditions (one condition per line, at least one) or
 * reject (reason required). Resolves through `onConfirm({comment, conditions})` -> `{ok, error}`.
 */
import { useEffect, useRef, useState } from "react";
import { Button, Callout, Modal } from "../../app/ui";
import { t } from "./t";

const MODES = {
  approve: { title: "Approve", confirm: "Approve", variant: "primary", note: "Optional note", need: false },
  conditions: { title: "Approve with conditions", confirm: "Approve with conditions", variant: "primary", note: "Optional note", need: false },
  reject: { title: "Reject", confirm: "Reject", variant: "danger", note: "Reason for rejection (required)", need: true },
};

/** @param {{mode:"approve"|"conditions"|"reject"|null, onClose:()=>void, onConfirm:(v:{comment:string,conditions:string[]})=>Promise<{ok:boolean,error?:string}>}} p */
export default function ConcludeDialog({ mode, onClose, onConfirm }) {
  const [note, setNote] = useState(""), [conds, setConds] = useState(""), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const first = useRef(null); const m = MODES[mode] || MODES.approve;
  useEffect(() => { if (mode) { setNote(""); setConds(""); setErr(""); setTimeout(() => first.current && first.current.focus(), 60); } }, [mode]);
  const go = async () => {
    const conditions = conds.split("\n").map(x => x.trim()).filter(Boolean);
    if (m.need && !note.trim()) return setErr(t("A reason is required to reject."));
    if (mode === "conditions" && !conditions.length) return setErr(t("List at least one condition."));
    setBusy(true); const r = await onConfirm({ comment: note.trim(), conditions: mode === "conditions" ? conditions : [] }); setBusy(false);
    if (!r.ok) setErr(r.error);
  };
  return <Modal open={!!mode} onClose={onClose} title={t(m.title)} footer={<><Button variant="ghost" onClick={onClose}>{t("Cancel")}</Button><Button variant={m.variant} loading={busy} onClick={go}>{t(m.confirm)}</Button></>}>
    <div className="stack">
      <Callout tone="warn">{t("This closes the workflow for every level. It is recorded in the hash-chained audit trail and cannot be undone.")}</Callout>
      {mode === "conditions" && <><label htmlFor="ap-cond" style={{ fontWeight: 600 }}>{t("Conditions (one per line) *")}</label>
        <textarea id="ap-cond" ref={first} className="ap-textarea" value={conds} onChange={e => { setConds(e.target.value); setErr(""); }} aria-required="true" /></>}
      <label htmlFor="ap-cnote" style={{ fontWeight: 600 }}>{t(m.note)}</label>
      <textarea id="ap-cnote" ref={mode === "conditions" ? undefined : first} className="ap-textarea" value={note} aria-required={m.need} onChange={e => { setNote(e.target.value); setErr(""); }} />
      {err && <Callout tone="error">{err}</Callout>}
    </div></Modal>;
}
