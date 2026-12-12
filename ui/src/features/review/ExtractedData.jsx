/**
 * @module   features/review/ExtractedData
 * @layer    ui
 * @stability stable
 *
 * "Extracted data" tab: structured values pulled from each document (parameters, tables, structures,
 * BOQ totals, drawing sheets, OCR, code citations, chapters) with page references.
 * Source: GET /api/runs/:id/extraction -> array of per-document objects. XLSX export of all of it.
 *
 * Props: run.
 */
import { useState } from "react";
import { useApi } from "../../app/api";
import { Button, Callout, EmptyState, Icon, Skeleton, Tabs } from "../../app/ui";

const KINDS = [["parameters", "Parameters"], ["tables", "Tables"], ["structures", "Structure register"], ["boq_totals", "BOQ / cost totals"],
  ["drawings", "Drawing sheets"], ["drawing_ocr", "Drawing OCR"], ["codes", "Code citations"], ["outline", "Chapters"]];

/** Table for one kind of extracted rows (columns derived from the first row, capped at 400 rows). */
function RowsTable({ rows }) {
  if (!rows.length) return <p className="muted small">Nothing of this kind was found in this document.</p>;
  const cols = Object.keys(rows[0]).filter(k => k !== "key");
  return <div className="scroll-x reg-wrap" tabIndex={0} role="region" aria-label="Table (scrolls sideways when wide)"><table className="t">
    <thead><tr>{cols.map(c => <th key={c} scope="col">{c.replace(/_/g, " ")}</th>)}</tr></thead>
    <tbody>{rows.slice(0, 400).map((r, i) => <tr key={i}>{cols.map(c => {
      const v = String(r[c] ?? "");
      return <td key={c} className={v.length > 60 ? "small" : "tnum"}>{v}</td>;
    })}</tr>)}</tbody></table></div>;
}

/** @param {{run: object}} props */
export default function ExtractedData({ run }) {
  const { data, error, loading } = useApi(`/api/runs/${run.id}/extraction`);
  const [doc, setDoc] = useState(0);
  const [kind, setKind] = useState("parameters");
  if (loading) return <div className="stack"><Skeleton h={24} w="50%" /><Skeleton h={180} /></div>;
  if (error) return <Callout tone="error">{error}</Callout>;
  if (!Array.isArray(data) || !data.length) return <EmptyState icon="table" title="Nothing extracted yet">No structured data was read from these documents.</EmptyState>;
  const e = data[Math.min(doc, data.length - 1)];
  const docTabs = data.map((d, i) => ({ id: String(i), label: d.doc.slice(0, 28) }));
  const kindTabs = KINDS.map(([id, label]) => ({ id, label, count: (e[id] || []).length }));
  return <div className="card">
    <div className="row"><h3 style={{ margin: 0 }}><Icon name="table" /> Extracted information</h3><span className="spacer" />
      <Button variant="secondary" size="sm" icon="download" href={`/api/runs/${run.id}/extraction.xlsx`}>All extracted data (.xlsx)</Button></div>
    <p className="small muted">Structured data pulled from each document, with page references. For the officer to verify.</p>
    <Tabs tabs={docTabs} value={String(doc)} onChange={id => setDoc(Number(id))} label="Documents" />
    <div style={{ height: 8 }} />
    <Tabs tabs={kindTabs} value={kind} onChange={setKind} label="Kinds of extracted data" />
    <div style={{ marginTop: 16 }}><RowsTable rows={e[kind] || []} /></div>
  </div>;
}
