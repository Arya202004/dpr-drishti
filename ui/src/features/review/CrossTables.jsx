/**
 * @module   features/review/CrossTables
 * @layer    ui
 * @stability stable
 *
 * Two tables of the cross-validation result: ScheduleTable (structure counts in the technical schedule vs each
 * other document) and ParameterMatrix (DPR value vs the same parameter in each supporting document).
 * Agreement is shown with an icon plus colour, never colour alone.
 */
import { Icon } from "../../app/ui";
import { pageLabel } from "./shared";

/** Structure-count comparison against the technical schedule. @param {{schedule:object}} props */
export function ScheduleTable({ schedule }) {
  if (!schedule?.classes?.length) return <p className="small muted">No chainage-listed structures were recognised in the schedule tables.</p>;
  const docs = [...new Set(schedule.classes.flatMap(c => Object.keys(c.docs)))];
  return <div className="scroll-x" tabIndex={0} role="region" aria-label="Table (scrolls sideways when wide)"><table className="t">
    <thead><tr><th scope="col">Structure type</th><th scope="col">Technical schedule</th>{docs.map(d => <th key={d} scope="col" title={d}>{d.slice(0, 26)}</th>)}</tr></thead>
    <tbody>{schedule.classes.map(c => <tr key={c.cls}>
      <td>{c.cls}</td><td className="tnum"><strong>{c.schedule}</strong></td>
      {docs.map(d => {
        const n = c.docs[d];
        if (n == null) return <td key={d} className="muted">—</td>;
        const same = n === c.schedule;
        return <td key={d} className={`tnum ${same ? "ok-text" : "crit-text"}`}><Icon name={same ? "ok" : "fail"} size={14} /> <strong>{n}</strong></td>;
      })}
    </tr>)}</tbody></table></div>;
}

/** One cell of the parameter matrix. */
function MatrixCell({ cell }) {
  if (!cell) return <td className="muted">—</td>;
  return <td className={cell.match ? "ok-text" : "crit-text"}>
    <Icon name={cell.match ? "ok" : "fail"} size={14} /> <strong className="tnum">{cell.value}</strong> <span className="tiny muted">p.{pageLabel(cell)}</span>
  </td>;
}

/** DPR value vs each supporting document. @param {{matrix:object[], docs:object[], labels:Object<string,string>}} props */
export function ParameterMatrix({ matrix, docs, labels }) {
  if (!matrix.length) return null;
  return <div className="scroll-x" tabIndex={0} role="region" aria-label="Table (scrolls sideways when wide)"><table className="t">
    <thead><tr><th scope="col">Parameter</th><th scope="col">DPR</th>
      {docs.map(d => <th key={d.id} scope="col" title={d.name}>{d.name.slice(0, 22)}<div className="tiny muted">{labels[d.category] || ""}</div></th>)}</tr></thead>
    <tbody>{matrix.map(m => <tr key={m.key}>
      <td>{m.label}</td>
      <td><strong className="tnum">{m.dpr.value}</strong> <span className="tiny muted">p.{pageLabel(m.dpr)}</span></td>
      {docs.map(d => <MatrixCell key={d.id} cell={m.support[d.id]} />)}
    </tr>)}</tbody></table></div>;
}
