/**
 * @module   features/review/FilterBar
 * @layer    ui
 * @stability stable
 *
 * Severity and category filter chips with live counts. Each count reflects the *other* active filter, so
 * the numbers always say how many observations a click would show. Shows the "showing N of M" line and a
 * clear button.
 *
 * Props: findings (the base list), sev, cat, onSev, onCat, shown (visible count).
 */
import { Button } from "../../app/ui";
import { SEVERITIES } from "./shared";

/** A row of toggle chips. */
function ChipRow({ label, options, value, onChange, count }) {
  return <div className="fb-row" role="group" aria-label={label}>
    <span className="fb-label tiny muted">{label}</span>
    <div className="fb-chips">
      {options.map(o => <button key={o} type="button" className={`fchip ${value === o ? "on" : ""}`} aria-pressed={value === o} onClick={() => onChange(o)}>
        {o}<b className="tnum">{count(o)}</b></button>)}
    </div>
  </div>;
}

/** @param {{findings:object[], sev:string, cat:string, onSev:Function, onCat:Function, shown:number}} props */
export default function FilterBar({ findings, sev, cat, onSev, onCat, shown }) {
  const categories = ["All", ...[...new Set(findings.map(f => f.category))].sort()];
  const bySev = o => findings.filter(f => (cat === "All" || f.category === cat) && (o === "All" || f.severity === o)).length;
  const byCat = o => findings.filter(f => (sev === "All" || f.severity === sev) && (o === "All" || f.category === o)).length;
  const active = sev !== "All" || cat !== "All";
  return <div className="fb card flat">
    <ChipRow label="Severity" options={["All", ...SEVERITIES]} value={sev} onChange={onSev} count={bySev} />
    <ChipRow label="Category" options={categories} value={cat} onChange={onCat} count={byCat} />
    <div className="fb-meta row small muted" aria-live="polite">
      <span className="tnum">{`Showing ${shown} of ${findings.length} observations`}</span>
      {active && <Button variant="ghost" size="sm" onClick={() => { onSev("All"); onCat("All"); }}>Clear filters</Button>}
    </div>
  </div>;
}
