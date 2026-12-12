/**
 * @module   features/approval/ui
 * @layer    ui
 * @stability beta
 *
 * Shared building blocks of the four approval views: scoped styles, verdict chip, stat tile, queue rail,
 * required-note dialog, hand-off confirmation and the permission helper `canAct`.
 */
import { useEffect, useRef, useState } from "react";
import { Button, Callout, Chip, EmptyState, Meter, Modal, SeverityChip, Skeleton } from "../../app/ui";
import { t } from "./t";
import { Reveal } from "../../app/motion";

const CSS = `
.ap-grid{display:grid;gap:var(--s-4);grid-template-columns:minmax(240px,300px) minmax(0,1fr);align-items:start}
@media(max-width:900px){.ap-grid{grid-template-columns:1fr}}
.ap-rail{display:flex;flex-direction:column;gap:var(--s-2);position:sticky;top:calc(var(--header-h) + 12px);max-height:calc(100vh - var(--header-h) - 28px);overflow:auto}
@media(max-width:900px){.ap-rail{position:static;max-height:none}}
.ap-run{display:block;width:100%;text-align:left;background:var(--surface);border:1px solid var(--border);border-radius:var(--r-md);padding:var(--s-3);cursor:pointer;color:var(--text);min-height:44px;transition:border-color var(--d-fast),box-shadow var(--d-fast)}
.ap-run:hover{border-color:var(--border-strong)}.ap-run[aria-current=true]{border-color:var(--primary);box-shadow:inset 3px 0 0 var(--primary)}
.ap-tile{background:var(--surface-2);border-radius:var(--r-md);padding:var(--s-3) var(--s-4)}
.ap-tile b{display:block;font-size:26px;line-height:1.1;font-variant-numeric:tabular-nums}
.ap-cell{animation:ap-pop var(--d-slow) var(--ease) both}.ap-arc{animation:ap-fade var(--d-slow) var(--ease) both}
@keyframes ap-pop{from{opacity:0;transform:scaleY(.4)}to{opacity:1;transform:none}}@keyframes ap-fade{from{opacity:0}to{opacity:1}}
.ap-tl{list-style:none;margin:0;padding:0 0 0 22px;position:relative}
.ap-tl:before{content:"";position:absolute;left:7px;top:6px;bottom:6px;width:2px;background:var(--border);transform-origin:top;animation:ap-draw var(--d-slow) var(--ease) both}
.ap-tl li{position:relative;padding:0 0 var(--s-4) var(--s-3);animation:ap-rise var(--d-slow) var(--ease) both}
.ap-tl li:before{content:"";position:absolute;left:-21px;top:5px;width:12px;height:12px;border-radius:50%;background:var(--surface);border:3px solid var(--border-strong)}
.ap-tl li.approve:before,.ap-tl li.ok:before{border-color:var(--ok)}.ap-tl li.return:before{border-color:var(--sev-major)}.ap-tl li.reject:before{border-color:var(--sev-critical)}
.ap-tl li.fresh:before{background:var(--signal)}
@keyframes ap-draw{from{transform:scaleY(0)}to{transform:none}}@keyframes ap-rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.ap-row{display:flex;gap:var(--s-3);align-items:flex-start;padding:var(--s-3);border:1px solid var(--border);border-radius:var(--r-md);background:var(--surface)}
.ap-row+.ap-row{margin-top:var(--s-2)}
.ap-row a,.ap-open{display:inline-flex;align-items:center;min-height:24px;padding:2px 0}
.ap-paper{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);box-shadow:var(--sh-2);padding:var(--s-6);max-width:920px;margin:0 auto}
.ap-console{background:var(--ink);color:#fff;border-radius:var(--r-lg);padding:var(--s-5)}.ap-console .muted{color:#B4C0DC}
.ap-console .ap-tile{background:rgba(255,255,255,.08)}.ap-console .ap-tile b{color:#fff}
.ap-sw select{min-height:36px;border:1px solid var(--border-strong);border-radius:var(--r-md);background:var(--surface);color:var(--text);padding:0 8px}
.ap-textarea{width:100%;min-height:96px;padding:var(--s-3);border:1px solid var(--border-strong);border-radius:var(--r-md);background:var(--surface);color:var(--text);font:inherit;resize:vertical}
.ap-sticky{position:sticky;bottom:0;z-index:5;background:var(--surface);border-top:1px solid var(--border);padding:var(--s-3) var(--s-4);box-shadow:0 -6px 16px rgba(11,27,58,.06);border-radius:var(--r-md)}
@media(prefers-reduced-motion:reduce){.ap-cell,.ap-arc,.ap-tl:before,.ap-tl li{animation:none!important}}
@media print{.ap-rail,.ap-sticky,.ap-sw{display:none}.ap-paper{box-shadow:none;border:0}}
`;
/** Injects the scoped stylesheet once per mount of any approval view. */
export const ApStyles = () => <style>{CSS}</style>;

const VERDICT = { not_valid: ["critical", "fail", "Not valid as submitted"], revise: ["major", "warn", "Valid with revisions required"], valid: ["ok", "ok", "Valid"] };
/** Verdict chip from `approval.verdict(run).state`. */
export function VerdictChip({ state }) { const [tone, icon, label] = VERDICT[state] || ["", "info", state || "-"]; return <Chip tone={tone} icon={icon}>{t(label)}</Chip>; }

/** Big number tile. */
export const Tile = ({ label, value, tone }) => <div className="ap-tile"><span className="small muted">{t(label)}</span><b style={tone ? { color: tone } : undefined}>{value}</b></div>;

/** Section heading inside a view. */
export const H = ({ children, right }) => <div className="row" style={{ justifyContent: "space-between", margin: "var(--s-5) 0 var(--s-3)" }}><h3 style={{ margin: 0 }}>{t(children)}</h3>{right}</div>;

/** Loading skeleton for a view workspace. */
export const ViewSkeleton = () => <div className="stack" aria-busy="true" aria-label={t("Loading")}><Skeleton h={30} w="45%" /><Skeleton h={120} /><Skeleton h={220} /></div>;

/** Error state with retry. */
export const ViewError = ({ error, onRetry }) => <EmptyState icon="warn" title={t("Could not load this view")} action={<Button variant="secondary" icon="history" onClick={onRetry}>{t("Retry")}</Button>}>{error}</EmptyState>;

/**
 * One consistent sentence about Critical observations of a queue item, so the count never reads "0 Critical open"
 * beside a "Not valid" verdict: undecided Criticals are counted, otherwise it says they were decided.
 * @param {{critical_open:number, verdict:string}} it
 */
export const critLine = it => (it.critical_open > 0 ? `${it.critical_open} Critical awaiting decision`
  : it.verdict === "not_valid" ? "Critical items decided; verdict still stands" : "No Critical awaiting decision");

/**
 * Observations an officer dismissed at Critical / Major, surfaced for the next level (server `second_look` list).
 * @param {{items?:{id:string,severity:string,title:string,note?:string,decided_name?:string}[]}} p
 */
export function SecondLook({ items }) {
  if (!items || !items.length) return null;
  return <Callout tone="warn" icon="alert"><div className="stack" style={{ gap: 4 }}>
    <b>{t("Dismissed - second look")} ({items.length})</b>
    {items.slice(0, 6).map(f => <div key={f.id} className="small" lang="en"><SeverityChip sev={f.severity} /> <span className="tnum">{f.id}</span> {f.title}{f.note && <span className="muted"> - “{f.note}”{f.decided_name ? `, ${f.decided_name}` : ""}</span>}</div>)}
    {items.length > 6 && <span className="small muted">+ {items.length - 6} {t("more")}</span>}</div></Callout>;
}

/**
 * What a bulk action will touch: severity tally, a warning when Critical / Major are included, and the first titles.
 * @param {{ids:string[], byId:Object<string,{id:string,severity:string,title:string}>}} p `byId` is filled lazily from the run.
 */
export function SeverityList({ ids, byId }) {
  const items = ids.map(id => byId[id]).filter(Boolean);
  const heavy = items.filter(f => f.severity === "Critical" || f.severity === "Major").length;
  if (!items.length) return null;
  return <div className="stack" style={{ gap: 6 }}>
    {heavy > 0 && <Callout tone="error" icon="alert"><b>{heavy} {t("Critical or Major observation(s) are in this list.")}</b> {t("Check them before confirming.")}</Callout>}
    <ul className="small" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>{items.slice(0, 8).map(f => <li key={f.id} lang="en"><SeverityChip sev={f.severity} /> <span className="tnum">{f.id}</span> {f.title}</li>)}
      {items.length > 8 && <li className="muted">+ {items.length - 8} {t("more")}</li>}</ul></div>;
}

/**
 * Left rail listing the runs waiting at a level.
 * @param {{items:object[], selected:string|null, onSelect:(id:string)=>void}} p
 */
export function QueueRail({ items, selected, onSelect }) {
  return <nav className="ap-rail" aria-label={t("Runs waiting at this level")}>
    {items.map((it, i) => <Reveal key={it.run_id} delay={i * 40}>
      <button className="ap-run" aria-current={it.run_id === selected} onClick={() => onSelect(it.run_id)}>
        <div className="small" style={{ fontWeight: 600, overflowWrap: "anywhere" }}>{it.title || it.run_id}</div>
        <div className="row tiny muted" style={{ gap: 8, margin: "4px 0" }}><VerdictChip state={it.verdict} />{it.returned && <Chip tone="major" icon="alert">{t("Returned")}</Chip>}</div>
        <Meter value={it.pct / 100} label={`${it.pct}% decided`} />
        <div className="tiny muted tnum" style={{ marginTop: 4 }}>{it.decided}/{it.total} {t("decided")} · {t(critLine(it))}</div>
        {it.second_look > 0 && <div className="tiny" style={{ marginTop: 4 }}><Chip tone="major" icon="alert">{it.second_look} {t("dismissed - second look")}</Chip></div>}
      </button></Reveal>)}
  </nav>;
}

/**
 * Can the signed-in officer act on this run from this view? Viewing as another level never grants rights.
 * @returns {{ok:boolean, why:string, canApprove:boolean}}
 */
export function canAct(me, brief, viewLevel) {
  if (!me || !brief) return { ok: false, why: "Sign in as an officer to act.", canApprove: false };
  if (brief.readonly) return { ok: false, why: "This is a saved analysis (read only). Make my copy to decide, forward or approve.", canApprove: false };
  if (brief.state !== "in_progress") return { ok: false, why: "This workflow is already closed.", canApprove: false };
  if (me.level !== viewLevel) return { ok: false, why: `You are signed in at Level ${me.level}; this is a read-only preview of the Level ${viewLevel} view.`, canApprove: false };
  if (brief.current_level !== viewLevel) return { ok: false, why: brief.current_level > viewLevel ? "This run has moved on to a later level." : "This run has not reached your level yet.", canApprove: false };
  return { ok: true, why: "", canApprove: viewLevel === 1 || me.isFinal };
}

/**
 * Modal asking for a (required) note before an irreversible hand-off. `onConfirm(text)` resolves to `{ok,error}`.
 */
export function NoteDialog({ open, title, label, hint, confirmLabel, variant = "primary", required = true, onConfirm, onClose, children }) {
  const [text, setText] = useState(""), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const ref = useRef(null);
  useEffect(() => { if (open) { setText(""); setErr(""); setTimeout(() => ref.current && ref.current.focus(), 60); } }, [open]);
  const go = async () => {
    if (required && !text.trim()) { setErr(t("A note is required.")); ref.current && ref.current.focus(); return; }
    setBusy(true); const r = await onConfirm(text.trim()); setBusy(false);
    if (!r.ok) setErr(r.error);
  };
  return <Modal open={open} onClose={onClose} title={title}
    footer={<><Button variant="ghost" onClick={onClose}>{t("Cancel")}</Button><Button variant={variant} loading={busy} onClick={go}>{confirmLabel}</Button></>}>
    <div className="stack">{children}
      <label htmlFor="ap-note" style={{ fontWeight: 600 }}>{label}{required && <span aria-hidden="true"> *</span>}</label>
      <textarea id="ap-note" ref={ref} className="ap-textarea" value={text} aria-required={required} aria-invalid={!!err} aria-describedby="ap-note-h"
        onChange={e => { setText(e.target.value); setErr(""); }} onKeyDown={e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) go(); }} />
      <span id="ap-note-h" className="tiny muted">{hint || t("Recorded in the tamper-evident audit trail. Ctrl+Enter to confirm.")}</span>
      {err && <Callout tone="error">{err}</Callout>}
    </div></Modal>;
}

/**
 * Confirmation shown after a hand-off: who is next and that notifications went out.
 * @param {{result:{data:{approval:object,stages:object[]}}, verb:string, onNext:()=>void}} p
 */
export function HandoffDone({ result, verb, onNext }) {
  const a = result.data.approval, st = result.data.stages;
  const closed = a.state !== "in_progress", nxt = st[a.current];
  return <Callout tone="info" icon="ok"><div className="stack" style={{ gap: 6 }}>
    <b>{result.data.message || (closed ? t(`Workflow ${a.state}. All officers have been notified.`) : `${t(verb)} ${t("Level")} ${a.current + 1} - ${t(nxt.name)}`)}</b>
    {!closed && <span className="small">{t(nxt.office)} · {t("Notified")}: {nxt.roles.map(t).join(", ")}</span>}
    <div className="row"><Button size="sm" variant="secondary" onClick={onNext}>{t("Back to my queue")}</Button></div></div></Callout>;
}
