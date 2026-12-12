/**
 * @module   features/drawings/DrawingMeta
 * @layer    ui
 * @stability stable
 *
 * Side panel of the drawing viewer: title-block metadata for the current sheet (number, revision, scale, date,
 * chainage range, from `/api/runs/<id>/extraction`) and the list of observations pinned to the page.
 * Honest when nothing is detected: the page may simply not be a drawing sheet.
 * Props: {doc, page, sheet, loading, pins, hot, onHot, onOpen}.
 */
import { Skeleton } from "../../app/ui";
import { SevGlyph } from "../charts/shared";

const ROWS = [["drawing_no", "Drawing no."], ["revision", "Revision"], ["scale", "Scale"], ["date", "Date"], ["chainage_range", "Chainage range"]];

export default function DrawingMeta({ doc, page, sheet, loading, pins, hot, onHot, onOpen }) {
  return (
    <aside className="dv-panel" aria-label="Sheet details">
      <section>
        <h4 style={{ margin: "0 0 8px" }}>Sheet {page}{sheet?.title ? `: ${sheet.title}` : ""}</h4>
        {loading && <Skeleton h={80} />}
        {!loading && sheet && (
          <dl className="dv-meta">
            {ROWS.map(([k, label]) => <div key={k} style={{ display: "contents" }}><dt>{label}</dt><dd>{sheet[k] || "not stated"}</dd></div>)}
          </dl>
        )}
        {!loading && !sheet && (
          <p className="viz-note" style={{ marginTop: 0 }}>No drawing title block was detected on this page, so number, revision and scale are not available. It may be a text or table page.
            {doc ? ` Document: ${doc.name}, ${doc.npages} pages.` : ""}</p>
        )}
      </section>
      <section>
        <h4 style={{ margin: "0 0 8px" }}>Observations on this page ({pins.length})</h4>
        {!pins.length && <p className="viz-note" style={{ marginTop: 0 }}>None of the review observations cite this page.</p>}
        <ul className="dv-pinlist">
          {pins.map((p, i) => (
            <li key={`${p.finding_id}-${i}`}>
              <button type="button" className={hot === p.finding_id ? "hot" : ""} onClick={() => onOpen(p)}
                onMouseEnter={() => onHot(p.finding_id)} onMouseLeave={() => onHot(null)}>
                <span style={{ display: "flex", gap: 6, alignItems: "center" }}><SevGlyph sev={p.severity} label /> <b className="tnum">{p.finding_id}</b></span>
                <span>{p.title}</span>
                <small>{p.bbox ? "Located on the page" : "Page-level evidence"}{p.value != null && p.value !== "" ? ` · value ${p.value}` : ""}</small>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </aside>
  );
}
