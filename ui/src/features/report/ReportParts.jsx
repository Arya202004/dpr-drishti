/**
 * @module   features/report/ReportParts
 * @layer    ui
 * @stability stable
 *
 * Small building blocks of the printable report: numbered section heading, severity count row and a single
 * observation line (severity chip + id + shortened title).
 */
import { Chip, SeverityChip } from "../../app/ui";
import { SEVERITIES } from "../review/shared";

/** Numbered section heading. @param {{n:string, title:string, sub?:string}} props */
export function SectionHead({ n, title, sub }) {
  return <h2 className="rp-head"><span className="rp-n" aria-hidden="true">{n}</span>{title}{sub && <span className="small muted rp-sub"> {sub}</span>}</h2>;
}

/** Severity counts as chips. `hideZero` drops empty severities. @param {{counts:object, hideZero?:boolean}} props */
export function SevCounts({ counts, hideZero }) {
  const present = SEVERITIES.filter(k => !hideZero || counts?.[k]);
  if (!present.length) return <span className="small muted">No observations</span>;
  return <span className="rp-counts">{present.map(k => <span key={k} style={{ opacity: counts?.[k] ? 1 : 0.45 }}><SeverityChip sev={k} count={counts?.[k] || 0} /></span>)}</span>;
}

/** One listed observation. @param {{item:{id:string,severity:string,title:string}, max?:number}} props */
export function ObsLine({ item, max = 90 }) {
  return <div className="rp-obs small"><SeverityChip sev={item.severity} /><span className="tnum muted">{item.id}</span><span>{item.title.slice(0, max)}</span>
    {item.decision && <Chip tone={item.decision === "accept" ? "ok" : ""}>{item.decision === "accept" ? "Accepted" : "Dismissed"}</Chip>}</div>;
}
