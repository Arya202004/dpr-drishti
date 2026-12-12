/**
 * @module   features/review/FindingGroups
 * @layer    ui
 * @stability stable
 *
 * The observation list, grouped so a long review is readable: first "Needs attention" (every Critical and Major
 * observation, flat, most serious first), then the remaining Minor / Advisory observations in collapsible groups
 * by category with counts. "Completeness" groups start collapsed (they are the long tail of missing-section
 * notes). Collapsed groups render no rows, and each open group renders 40 rows at a time ("Show more"), so a
 * 500-observation review stays light on phones. Active filters open every group they leave.
 *
 * Props: findings (already filtered), selectedId, onOpen(finding, list), onDecide(finding, d), filtered (bool).
 */
import { useMemo, useState } from "react";
import { Chip, Icon } from "../../app/ui";
import FindingList from "./FindingList";
import { SEVERITIES } from "./shared";

const RANK = Object.fromEntries(SEVERITIES.map((s, i) => [s, i]));
const ATTENTION = "__attention";

/** Split findings into the attention group plus category groups (Completeness last). */
export function groupFindings(findings) {
  const sorted = [...findings].sort((a, b) => (RANK[a.severity] ?? 9) - (RANK[b.severity] ?? 9));
  const attention = sorted.filter(f => f.severity === "Critical" || f.severity === "Major");
  const byCat = new Map();
  sorted.filter(f => !attention.includes(f)).forEach(f => byCat.set(f.category, [...(byCat.get(f.category) || []), f]));
  const cats = [...byCat.entries()].sort((a, b) => (a[0] === "Completeness") - (b[0] === "Completeness") || b[1].length - a[1].length);
  return [
    ...(attention.length ? [{ key: ATTENTION, title: "Needs attention", sub: "Critical and Major observations, most serious first", items: attention }] : []),
    ...cats.map(([k, items]) => ({ key: k, title: k, sub: "Minor and Advisory", items })),
  ];
}

/** Group header button with severity mix. */
function GroupHead({ g, open, onToggle, pid }) {
  const mix = SEVERITIES.map(s => [s, g.items.filter(f => f.severity === s).length]).filter(x => x[1]);
  const pending = g.items.filter(f => !f.decision).length;
  return <h3 className="fg-head"><button type="button" aria-expanded={open} aria-controls={pid} onClick={onToggle}>
    <Icon name={open ? "down" : "right"} size={18} />
    <span className="fg-title">{g.title}</span><Chip className="tnum">{g.items.length}</Chip>
    <span className="fg-mix">{mix.map(([s, n]) => <Chip key={s} tone={s.toLowerCase()} className="tnum">{n} {s}</Chip>)}</span>
    <span className="tiny muted fg-pending tnum">{pending ? `${pending} awaiting decision` : "all decided"}</span>
  </button></h3>;
}

/** @param {{findings:object[], selectedId?:string, onOpen:Function, onDecide:Function, filtered?:boolean}} props */
export default function FindingGroups({ findings, selectedId, onOpen, onDecide, filtered }) {
  const groups = useMemo(() => groupFindings(findings), [findings]);
  const [state, setState] = useState({});
  const isOpen = g => filtered || (state[g.key] ?? g.key !== "Completeness");
  return <div className="fgroups">
    {groups.map(g => { const open = isOpen(g); const pid = "fg-" + g.key.replace(/\W+/g, "-"); return <section key={g.key} className={`fgroup ${g.key === ATTENTION ? "attention" : ""}`}>
      <GroupHead g={g} open={open} pid={pid} onToggle={() => setState(s => ({ ...s, [g.key]: !open }))} />
      {open && <div id={pid}>
        {g.key === ATTENTION && <p className="tiny muted fg-sub">{g.sub}</p>}
        <FindingList findings={g.items} selectedId={selectedId} onOpen={(f) => onOpen(f, findings)} onDecide={onDecide} limit={40} label={g.title} />
      </div>}
    </section>; })}
  </div>;
}
