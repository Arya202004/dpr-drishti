/**
 * @module   features/structures/StructuresRegister
 * @layer    ui
 * @stability stable
 *
 * Cross-document structures register ordered by chainage (bridges, culverts, ...). Each structure is compared
 * across the documents that mention it and gets a status chip (icon + colour + words): Consistent, Chainage
 * differs, or Not in all documents. Filters by status and type, text search, sortable columns, CSV download.
 *
 * Props: {run: {id}}. Side effects: GET /api/runs/<id>/structures; CSV download builds a Blob in the browser.
 */
import { useMemo, useState } from "react";
import { Button, Card, Chip, Icon } from "../../app/ui";
import { useApi } from "../../app/api";
import { VizError, VizSkeleton, downloadCsv, useVizStyles } from "../charts/shared";
import { injectStyles } from "../charts/injectStyles";

injectStyles("viz-structures", `
.st-table td.ch { font-weight: 700; white-space: nowrap; font-variant-numeric: tabular-nums; }
.st-table td.ty { text-transform: capitalize; }
.st-table th button { background: none; border: 0; font: inherit; color: inherit; cursor: pointer; font-weight: 700; display: inline-flex; gap: 4px; align-items: center; min-height: 28px; }
.st-src div { white-space: nowrap; }
.st-search { min-height: 40px; padding: 0 var(--s-3); border: 1px solid var(--border-strong); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; min-width: 200px; }
`);

const STATUS = {
  "Consistent": { tone: "ok", icon: "ok" },
  "Chainage differs": { tone: "critical", icon: "fail" },
  "Not in all documents": { tone: "major", icon: "warn" },
};

export default function StructuresRegister({ run }) {
  useVizStyles();
  const { data: D, error, loading } = useApi(run?.id ? `/api/runs/${run.id}/structures` : null);
  const [status, setStatus] = useState("All");
  const [type, setType] = useState("All");
  const [text, setText] = useState("");
  const [sort, setSort] = useState({ key: "ch_m", dir: 1 });

  const rows = useMemo(() => {
    const t = text.trim().toLowerCase();
    const list = (D?.structures || []).filter(s => (status === "All" || s.status === status) && (type === "All" || s.type === type)
      && (!t || `${s.chainage} ${s.type} ${s.note} ${s.sources.map(x => x.doc).join(" ")}`.toLowerCase().includes(t)));
    return list.sort((a, b) => (a[sort.key] > b[sort.key] ? 1 : a[sort.key] < b[sort.key] ? -1 : 0) * sort.dir);
  }, [D, status, type, text, sort]);

  if (loading) return <Card><VizSkeleton height={260} label="Building the structures register" /></Card>;
  if (error) return <VizError>The structures register could not be built ({String(error).slice(0, 100)}).</VizError>;
  if (!D.structures.length) {
    return <Card><div className="empty"><Icon name="library" size={36} className="empty-icon" /><h3>No structures found</h3>
      <p>No structure with a chainage was found in the uploaded documents. Add the structures schedule under Supporting documents to populate this register.</p></div></Card>;
  }
  const S = D.summary;
  const nDocs = D.documents.length;
  const csv = () => downloadCsv(`structures_register_${run.id}.csv`, [
    ["Chainage", "Type", "Status", "Note", "Sources"],
    ...D.structures.map(s => [s.chainage, s.type, s.status, s.note, s.sources.map(x => `${x.doc} p.${x.page} @ ${x.chainage}`).join("; ")]),
  ]);
  const sortBy = key => setSort(s => ({ key, dir: s.key === key ? -s.dir : 1 }));
  const arrow = key => (sort.key === key ? (sort.dir > 0 ? " ▲" : " ▼") : "");
  const th = (key, label) => <th scope="col" aria-sort={sort.key === key ? (sort.dir > 0 ? "ascending" : "descending") : "none"}><button type="button" onClick={() => sortBy(key)}>{label}{arrow(key)}</button></th>;

  return (
    <Card>
      <div className="viz-head">
        <h3><Icon name="library" /> Structures register</h3>
        <span className="viz-sub">by chainage &middot; compared across {nDocs} document{nDocs === 1 ? "" : "s"}</span>
        <span className="spacer" />
        <Button variant="secondary" size="sm" icon="download" onClick={csv}>Download CSV</Button>
      </div>
      <div className="viz-stats">
        <div className="viz-stat"><b>{S.total}</b><span>Structures</span></div>
        <div className="viz-stat"><b style={{ color: "var(--ok-text)" }}>{S.consistent}</b><span>Consistent</span><small>of {S.total}</small></div>
        <div className="viz-stat"><b style={{ color: "var(--sev-critical-text)" }}>{S.differs}</b><span>Chainage differs</span><small>of {S.total}</small></div>
        <div className="viz-stat"><b style={{ color: "var(--sev-major-text)" }}>{S.partial}</b><span>Not in all documents</span><small>of {S.total}</small></div>
      </div>
      <div className="viz-filters" role="group" aria-label="Filter by status">
        <span className="viz-label">Status</span>
        {["All", ...Object.keys(STATUS)].map(k => <button key={k} type="button" className="viz-chip" aria-pressed={status === k} onClick={() => setStatus(k)}>{k}</button>)}
      </div>
      <div className="viz-filters" role="group" aria-label="Filter by type">
        <span className="viz-label">Type</span>
        {["All", ...Object.keys(D.by_type)].map(k => <button key={k} type="button" className="viz-chip" aria-pressed={type === k} onClick={() => setType(k)}>{k}{k !== "All" && <b>{D.by_type[k]}</b>}</button>)}
        <label className="sr-only" htmlFor="st-search">Search structures</label>
        <input id="st-search" className="st-search" type="search" placeholder="Search chainage or document" value={text} onChange={e => setText(e.target.value)} />
      </div>
      <p className="viz-note" role="status" style={{ marginTop: 0, marginBottom: 8 }}>Showing {rows.length} of {S.total} structures.</p>
      <div className="viz-table-wrap" tabIndex={0} role="region" aria-label="Structures table (scrolls sideways when wide)">
        <table className="viz-table st-table">
          <caption className="sr-only">Structures by chainage with cross-document status</caption>
          <thead><tr>{th("ch_m", "Chainage")}{th("type", "Type")}{th("status", "Status")}<th scope="col">Where it appears</th></tr></thead>
          <tbody>
            {rows.map((s, i) => (
              <tr key={`${s.type}-${s.ch_m}-${i}`}>
                <td className="ch">{s.chainage}</td>
                <td className="ty">{s.type}</td>
                <td><Chip tone={STATUS[s.status]?.tone} icon={STATUS[s.status]?.icon}>{s.status}</Chip>{s.note && <div className="viz-note" style={{ marginTop: 4 }}>{s.note}</div>}</td>
                <td className="st-src viz-note" style={{ marginTop: 0 }}>{s.sources.map((x, j) => <div key={j}>{x.doc} &middot; p.{x.page} &middot; {x.chainage}</div>)}</td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={4} className="viz-note">No structures match these filters.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="viz-note">Structures are read from tables that carry a chainage. Entries of the same type within 250 m in different documents are treated as one structure. This is an aid for the officer to verify, not a finding in itself.</p>
    </Card>
  );
}
