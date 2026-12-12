/**
 * @module   features/review/VerificationTab
 * @layer    ui
 * @stability stable
 *
 * "Verification" tab: the DPR's own observations with severity / category filters (live counts), a bulk
 * review bar and the grouped observation list (Needs attention first, collapsible categories). Also explains how severities are assigned.
 *
 * Props: findings (DPR-scope findings), selectedId, onOpen(finding), onDecide(finding, d), onBulk(ids, d).
 */
import { useMemo, useState } from "react";
import { EmptyState } from "../../app/ui";
import BulkBar from "./BulkBar";
import FilterBar from "./FilterBar";
import FindingGroups from "./FindingGroups";

const SEVERITY_HELP = [
  ["Critical", "affects approval: figures or facts that change the sanctioned basis."],
  ["Major", "material deviation to resolve before acceptance."],
  ["Minor", "completeness or hygiene points for the next revision."],
  ["Advisory", "for awareness; context-dependent or not officially verifiable."],
];

/** @param {{findings:object[], selectedId?:string, onOpen:Function, onDecide:Function, onBulk:Function}} props */
export default function VerificationTab({ findings, selectedId, onOpen, onDecide, onBulk }) {
  const [sev, setSev] = useState("All");
  const [cat, setCat] = useState("All");
  const shown = useMemo(
    () => findings.filter(f => (sev === "All" || f.severity === sev) && (cat === "All" || f.category === cat)),
    [findings, sev, cat],
  );
  if (!findings.length) {
    return <EmptyState icon="ok" title="No observations on the DPR itself">Nothing in the submitted report was flagged. Add supporting documents in the Library to cross-check it.</EmptyState>;
  }
  return <div className="stack">
    <FilterBar findings={findings} sev={sev} cat={cat} onSev={setSev} onCat={setCat} shown={shown.length} />
    <details className="sev-help small muted">
      <summary>How severities are assigned</summary>
      <ul>{SEVERITY_HELP.map(([k, t]) => <li key={k}><strong>{k}</strong> {t}</li>)}</ul>
    </details>
    {onBulk && <BulkBar list={shown} onBulk={onBulk} />}
    {shown.length ? <FindingGroups findings={shown} selectedId={selectedId} onOpen={onOpen} onDecide={onDecide} filtered={sev !== "All" || cat !== "All"} />
      : <EmptyState icon="search" title="No observations match these filters">Clear a filter to see more.</EmptyState>}
  </div>;
}
