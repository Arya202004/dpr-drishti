/**
 * @module   features/review/EvidenceRegister
 * @layer    ui
 * @stability stable
 *
 * "Evidence register" tab: every observation traced to document, chapter, page, table / drawing,
 * extracted value, the value it was compared with, the requirement relied upon and the suggested action.
 * Filterable by free text; exports the visible rows as CSV.
 *
 * Props: findings (all findings), onOpen(finding).
 */
import { useMemo, useState } from "react";
import { Button, Chip, EmptyState, Icon, SeverityChip } from "../../app/ui";
import { ROLE_LABEL, comparedEvidence, pageLabel, primaryEvidence } from "./shared";

const HEAD = ["ID", "Severity", "Observation", "Document", "Chapter / section", "Page", "Table / drawing", "Value", "Compared with", "Requirement relied upon", "Suggested action"];

/** Flatten one finding into the register's display cells. */
function toRow(f) {
  const p = primaryEvidence(f);
  const o = comparedEvidence(f, p);
  return {
    f, p,
    chapter: [p.chapter, p.section].filter(Boolean).join(" › "),
    ref: [p.table, p.drawing_ref].filter(Boolean).join(" · "),
    compared: o ? `${o.doc} p.${pageLabel(o)}${o.value != null ? " = " + o.value : ""}` : "",
    requirement: f.requirement?.text || "",
  };
}

/** Download the rows as a UTF-8 CSV (Excel-friendly BOM). */
function downloadCsv(rows, runId) {
  const q = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = [HEAD.map(q).join(",")].concat(rows.map(r => [r.f.id, r.f.severity, r.f.title, r.p.doc, r.chapter, pageLabel(r.p), r.ref, r.p.value, r.compared, r.requirement, r.f.action].map(q).join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + lines.join("\n")], { type: "text/csv" }));
  a.download = `evidence_register_${runId}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/** @param {{findings:object[], runId:string, onOpen:Function}} props */
export default function EvidenceRegister({ findings, runId, onOpen }) {
  const [q, setQ] = useState("");
  const [cap, setCap] = useState(200);
  const rows = useMemo(() => {
    const all = findings.map(toRow);
    const needle = q.trim().toLowerCase();
    return needle ? all.filter(r => `${r.f.title} ${r.f.id} ${r.p.doc} ${r.chapter}`.toLowerCase().includes(needle)) : all;
  }, [findings, q]);
  return <div className="card">
    <h3><Icon name="report" /> Evidence register</h3>
    <p className="small muted">Every observation traced to its document, chapter, page, table or drawing, extracted value and the clause relied upon. Select an ID to open the page.</p>
    <div className="row" style={{ marginBottom: 12 }}>
      <input className="input" style={{ maxWidth: 380 }} type="search" placeholder="Filter by text, document or chapter…" aria-label="Filter the evidence register" value={q} onChange={e => setQ(e.target.value)} />
      <span className="small muted tnum">{rows.length} rows</span><span className="spacer" />
      <Button variant="secondary" size="sm" icon="download" onClick={() => downloadCsv(rows, runId)}>Download CSV</Button>
    </div>
    {!rows.length ? <EmptyState icon="search" title="No rows match">Try a shorter search.</EmptyState> :
      <div className="scroll-x reg-wrap" tabIndex={0} role="region" aria-label="Table (scrolls sideways when wide)"><table className="t reg">
        <thead><tr>{HEAD.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>{rows.slice(0, cap).map(({ f, p, chapter, ref, compared, requirement }) => <tr key={f.id}>
          <td><button type="button" className="linklike" onClick={() => onOpen(f)}>{f.id}</button></td>
          <td><SeverityChip sev={f.severity} /></td>
          <td>{f.title}</td>
          <td>{p.doc}<div className="tiny muted">{ROLE_LABEL[p.role] || ""}{p.doc_category && p.doc_category !== "dpr" ? " · " + p.doc_category : ""}</div></td>
          <td className="small">{chapter || "—"}</td>
          <td className="tnum">{pageLabel(p) ?? "—"}</td>
          <td className="small">{ref || "—"}</td>
          <td className="tnum">{p.value ?? "—"}</td>
          <td className="small">{compared || "—"}</td>
          <td className="small">{requirement}{f.requirement?.status && <div><Chip tone="accent">{f.requirement.status}</Chip></div>}</td>
          <td className="small">{f.action}</td>
        </tr>)}</tbody></table></div>}
    {rows.length > cap && <div className="row" style={{ justifyContent: "center", marginTop: 12 }}><Button variant="secondary" onClick={() => setCap(cap + 200)}>Show more rows</Button></div>}
  </div>;
}
