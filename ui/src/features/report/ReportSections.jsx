/**
 * @module   features/report/ReportSections
 * @layer    ui
 * @stability stable
 *
 * Sections 1 and 2 of the report: the IRC / MoRTH verification by area, and the analysis summary by
 * document type (what was extracted and found in each uploaded document).
 *
 * Props: report (GET /api/runs/:id/report payload).
 */
import { SectionHead, ObsLine, SevCounts } from "./ReportParts";

/** Section 1: verification areas. @param {{report:object}} props */
export function VerificationSection({ report }) {
  return <section className="rp-sec">
    <SectionHead n="1" title="IRC / MoRTH verification" sub="the uploaded DPR against the built-in standards baseline and any rule-template packs" />
    <div className="card scroll-x" tabIndex={0} role="region" aria-label="Observation table (scrolls sideways when wide)"><table className="t">
      <thead><tr><th scope="col">Verification area</th><th scope="col">Observations</th><th scope="col">Total</th></tr></thead>
      <tbody>{report.verification.areas.map(a => <tr key={a.area}>
        <td><strong>{a.area}</strong><div className="tiny muted">{a.hint}</div>{a.top.map(x => <ObsLine key={x.id} item={x} />)}</td>
        <td><SevCounts counts={a.counts} /></td><td className="tnum"><strong>{a.total}</strong></td></tr>)}</tbody></table></div>
  </section>;
}

/** One uploaded document inside a type card. */
function DocumentBlock({ d, isDpr }) {
  const extracted = d.parameters != null ? ` · ${d.tables ?? 0} tables · ${d.parameters} parameters · ${d.structures ?? 0} structure rows` : "";
  return <div className="rp-doc">
    <strong title={d.name}>{d.name.slice(0, 60)}</strong>
    <div className="tiny muted">{`${d.pages} pages${extracted}`}</div>
    <div style={{ margin: "6px 0" }}><SevCounts counts={d.counts} hideZero /></div>
    {d.top.map(x => <ObsLine key={x.id} item={x} max={80} />)}
    {d.elsewhere > 0 && <div className="tiny muted">{isDpr ? "Observations on the DPR are listed in section 1." : `${d.elsewhere} more listed in section 1 / 3 above.`}</div>}
  </div>;
}

/** Section 2: one card per document type. @param {{report:object}} props */
export function TypesSection({ report }) {
  return <section className="rp-sec">
    <SectionHead n="2" title="Analysis summary by document type" sub="what was extracted and found in each uploaded document" />
    <div className="grid g2">{report.types.map(t => <div className="card" key={t.key}>
      <h2 className="h-card">{t.label}{!t.supplied && <span className="chip" style={{ marginLeft: 8 }}>not supplied</span>}</h2>
      {!t.supplied
        ? <span className="muted small">{t.key === "dpr" ? "" : "Upload it in the Library to include it in the cross-validation."}</span>
        : t.documents.map(d => <DocumentBlock key={d.name} d={d} isDpr={t.key === "dpr"} />)}
    </div>)}</div>
  </section>;
}
