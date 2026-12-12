/**
 * @module   features/review/FindingList
 * @layer    ui
 * @stability stable
 *
 * Renders a list of FindingRow with a render cap (the first `limit` rows) and a "show more" button, which
 * keeps very large reviews responsive.
 *
 * `onOpen(finding, list)` also receives the displayed list so the drawer's J/K keys follow what the officer sees.
 *
 * Props: findings, selectedId, onOpen, onDecide, limit (default 150).
 */
import { useEffect, useState } from "react";
import { Button, EmptyState } from "../../app/ui";
import FindingRow from "./FindingRow";

/** @param {{findings:object[], selectedId?:string, onOpen:Function, onDecide?:Function, limit?:number}} props */
export default function FindingList({ findings, selectedId, onOpen, onDecide, limit = 150 }) {
  const [cap, setCap] = useState(limit);
  useEffect(() => setCap(limit), [findings.length, limit]);
  if (!findings.length) return <EmptyState icon="search" title="No observations match these filters">Clear a filter to see more.</EmptyState>;
  return <>
    <ul className="flist" aria-label="Observations">
      {findings.slice(0, cap).map((f, i) => <FindingRow key={f.id} finding={f} index={i} selected={f.id === selectedId} onOpen={f => onOpen(f, findings)} onDecide={onDecide} />)}
    </ul>
    {findings.length > cap && <div className="row" style={{ justifyContent: "center" }}>
      <Button variant="secondary" onClick={() => setCap(cap + limit)}>{`Show ${Math.min(limit, findings.length - cap)} more`}</Button></div>}
  </>;
}
