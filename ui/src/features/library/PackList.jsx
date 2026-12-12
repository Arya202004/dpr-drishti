/**
 * @module   features/library/PackList
 * @layer    ui
 * @stability stable
 *
 * List of IRC / MoRTH requirement packs: enable / disable switch, rule count, expandable rules table with a
 * per-rule enforce switch (auto-extracted PDF rules stay off until an officer approves them) and delete.
 *
 * Props: packs (GET /api/library), onPatch(id, body), onDelete(id).
 */
import { useState } from "react";
import { Button, Chip, EmptyState, SeverityChip } from "../../app/ui";

/** Accessible on/off switch. */
export function Switch({ on, onChange, label }) {
  return <span className="switch-wrap"><button type="button" role="switch" aria-checked={on} aria-label={label} className="switch" onClick={() => onChange(!on)} /></span>;
}

/** Rules of one pack. */
function RulesTable({ pack, onPatch }) {
  return <div className="pack-rules scroll-x" tabIndex={0} role="region" aria-label="Table (scrolls sideways when wide)"><table className="t">
    <thead><tr><th scope="col">ID</th><th scope="col">Code · clause</th><th scope="col">Check</th><th scope="col">Severity</th><th scope="col">Enforce</th></tr></thead>
    <tbody>{pack.rules.map(r => <tr key={r.id}>
      <td className="tnum">{r.id}</td>
      <td>{`${r.code}${r.edition ? ":" + r.edition : ""} · ${r.clause}`}<div className="tiny muted">{(r.text || "").slice(0, 150)}</div></td>
      <td className="tnum">{r.key ? `${r.key} ${r.op} ${r.value} ${r.unit}` : <span className="muted">text only</span>}</td>
      <td><SeverityChip sev={r.severity} /></td>
      <td>{r.key ? <Switch on={r.status === "approved"} label={`Enforce rule ${r.id}`}
        onChange={on => onPatch(pack.id, { rules: { [r.id]: on ? "approved" : "disabled" } })} /> : "—"}</td>
    </tr>)}</tbody></table></div>;
}

/** @param {{packs:object[], onPatch:Function, onDelete:Function}} props */
export default function PackList({ packs, onPatch, onDelete }) {
  const [open, setOpen] = useState(null);
  if (!packs.length) {
    return <EmptyState icon="book" title="No packs yet">The built-in public-mirror IRC edition catalogue is always used. Upload a filled template to add your own requirements.</EmptyState>;
  }
  return <div>{packs.map(p => <div key={p.id} className="pack">
    <div className="pack-row">
      <Switch on={p.enabled} label={`${p.enabled ? "Disable" : "Enable"} pack ${p.name}`} onChange={on => onPatch(p.id, { enabled: on })} />
      <strong>{p.name}</strong>
      <Chip tone="accent">{p.kind === "template" ? "template" : "auto-extracted"}</Chip>
      <span className="small muted">{`${p.rules.length} rules · ${p.codes.length} codes · ${p.created}`}</span><span className="spacer" />
      <Button variant="ghost" size="sm" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>{open === p.id ? "Hide" : "Rules"}</Button>
      <Button variant="ghost" size="sm" iconOnly icon="close" label={`Delete pack ${p.name}`} onClick={() => onDelete(p.id)} />
    </div>
    {open === p.id && <RulesTable pack={p} onPatch={onPatch} />}
  </div>)}</div>;
}
