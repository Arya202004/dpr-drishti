/**
 * @module   features/review/BulkBar
 * @layer    ui
 * @stability stable
 *
 * "Review in bulk": group the visible observations by severity or category and decide a whole group in
 * one click. Accept / dismiss ask for confirmation first (error prevention) and list exactly what will change,
 * with a warning and a required reason when Critical or Major observations are included; reset needs none.
 * Only undecided observations are touched by accept / dismiss.
 *
 * Props: list (visible findings), onBulk(ids, decision, note) -> Promise<number>.
 */
import { useState } from "react";
import { Button, Callout, Chip, SeverityChip } from "../../app/ui";
import { SEVERITIES } from "./shared";

/** Build the grouped summary rows for the chosen grouping. */
function groupFindings(list, by) {
  const keys = by === "severity" ? SEVERITIES : [...new Set(list.map(f => f.category))];
  return keys.map(k => {
    const items = list.filter(f => (by === "severity" ? f.severity : f.category) === k);
    return { key: k, items, pending: items.filter(f => !f.decision), accepted: items.filter(f => f.decision === "accept").length };
  }).filter(g => g.items.length);
}

/** What exactly will change: counts by severity, the first titles, a warning and (for dismissals) a required reason. */
function ConfirmList({ items, decision, note, setNote }) {
  const heavy = items.filter(f => f.severity === "Critical" || f.severity === "Major");
  const verb = decision === "accept" ? "accepted" : "dismissed";
  return <div className="bulk-confirm" role="group" aria-label="Observations that will change">
    <p className="small"><strong className="tnum">{items.length}</strong> observations will be marked <strong>{verb}</strong> under your name:</p>
    <ul className="small">{items.slice(0, 6).map(f => <li key={f.id} lang="en"><SeverityChip sev={f.severity} /> <span className="tnum">{f.id}</span> {f.title}</li>)}
      {items.length > 6 && <li className="muted">and {items.length - 6} more</li>}</ul>
    {heavy.length > 0 && decision === "dismiss" && <Callout tone="warn" icon="alert"><strong>{heavy.length} Critical or Major observation{heavy.length > 1 ? "s" : ""} included.</strong> They stay visible to the next level as “dismissed - second look”. A reason is required.
      <textarea className="ap-textarea" aria-label="Reason for dismissing Critical or Major observations" value={note} onChange={e => setNote(e.target.value)} style={{ marginTop: 8, minHeight: 64 }} /></Callout>}
  </div>;
}

/** @param {{list: object[], onBulk: (ids:string[], d:string)=>Promise<number>}} props */
export default function BulkBar({ list, onBulk }) {
  const [by, setBy] = useState("severity");
  const [ask, setAsk] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const groups = groupFindings(list, by);
  if (!groups.length) return null;

  const apply = async (group, decision) => {
    const target = decision === "" ? group.items.filter(f => f.decision) : group.pending;
    const heavy = decision === "dismiss" && target.some(f => f.severity === "Critical" || f.severity === "Major");
    if (heavy && note.trim().length < 5) { setMsg("Write a reason (at least 5 characters) before dismissing Critical or Major observations."); return; }
    setBusy(true);
    const n = await onBulk(target.map(f => f.id), decision, heavy ? note.trim() : "");
    setNote("");
    const verb = decision === "accept" ? "accepted" : decision === "dismiss" ? "dismissed" : "reset";
    setMsg(n ? `${n} observations ${verb}` : "");
    setAsk(null); setBusy(false);
  };

  return <section className="bulk card flat" aria-label="Review in bulk">
    <div className="row">
      <button type="button" className="bulk-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        <strong>Review in bulk</strong><span className="small muted"> decide a whole group in one click; every observation can still be reopened</span>
      </button>
      <span className="spacer" />
      {open && <div className="seg" role="group" aria-label="Group by">
        {[["severity", "By severity"], ["category", "By category"]].map(([k, l]) =>
          <button key={k} type="button" aria-pressed={by === k} onClick={() => { setBy(k); setAsk(null); }}>{l}</button>)}
      </div>}
      <Button variant="ghost" size="sm" icon="down" iconOnly label={open ? "Collapse bulk review" : "Expand bulk review"} onClick={() => setOpen(!open)} />
    </div>
    {open && <div className="bulk-rows">
      {groups.map(g => {
        const asking = ask && ask.key === g.key;
        return <div key={g.key} className="bulk-row">
          {by === "severity" ? <SeverityChip sev={g.key} /> : <Chip>{g.key}</Chip>}
          <span className="small bulk-count"><strong className="tnum">{g.items.length}</strong> observations, <strong className="tnum">{g.pending.length}</strong> awaiting decision
            {g.accepted > 0 && <span className="ok-text"> · {g.accepted} accepted</span>}</span>
          {asking
            ? <><span className="small">{ask.decision === "accept" ? "Accept" : "Dismiss"} {g.pending.length} observations?</span>
              <Button size="sm" loading={busy} onClick={() => apply(g, ask.decision)}>Yes, apply</Button>
              <Button size="sm" variant="ghost" onClick={() => { setAsk(null); setMsg(""); }}>Cancel</Button></>
            : <><Button size="sm" icon="check" disabled={!g.pending.length} onClick={() => setAsk({ key: g.key, decision: "accept" })}>Accept all {g.pending.length}</Button>
              <Button size="sm" variant="secondary" disabled={!g.pending.length} onClick={() => setAsk({ key: g.key, decision: "dismiss" })}>Dismiss all</Button>
              <Button size="sm" variant="ghost" disabled={!g.items.some(f => f.decision)} onClick={() => apply(g, "")}>Reset</Button></>}
          {asking && <ConfirmList items={g.pending} decision={ask.decision} note={note} setNote={setNote} />}
        </div>;
      })}
    </div>}
    <div className="sr-only" role="status" aria-live="polite">{msg}</div>
    {msg && <div className="tiny ok-text bulk-msg">{msg}</div>}
  </section>;
}
