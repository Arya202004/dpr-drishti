/**
 * @module   pages/Static
 * @layer    ui
 * @stability stable
 *
 * Standards (B11), Help (B12) and Administration (B13). Foundation versions: Help carries the grade definitions,
 * the source-reference topic, known limits and the evaluator guide; Administration shows system status and the
 * read-only permission table (ADM-06). Standards lists the basis of the checks as far as the server exposes it.
 */
import { useEffect, useState } from "react";
import { api } from "../app/api";
import { Alert, GradeTag, Link, SummaryList, Table } from "../app/components";

function useJson(path) {
  const [d, setD] = useState(null);
  const [e, setE] = useState(null);
  useEffect(() => { api.get(path).then(setD).catch(setE); }, [path]);
  return [d, e];
}

export function Standards() {
  useEffect(() => { document.title = "Standards - DPR Drishti"; }, []);
  return (
    <main id="main" className="container view-enter" tabIndex={-1}>
      <h1>Standards</h1>
      <p className="ink-2">The checks compare values within a document, across documents and against published rules. IRC codes are copyright of the Indian Roads Congress; Drishti stores each rule with its citation, not the full text.</p>
      <Alert kind="info">The NH-753B sample review was prepared as an analyst-verified review; its observations cite their documents and pages directly.</Alert>
    </main>
  );
}

const TOPICS = [
  ["glossary", "Glossary"], ["grades", "Grades"], ["source-reference", "Reading a source reference"], ["shortcuts", "Keyboard shortcuts"],
  ["limits", "Known limits"], ["evaluator-guide", "Evaluator guide"], ["about", "About DPR Drishti"],
];

export function Help({ route }) {
  const [cat] = useJson("/api/v2/roles");
  const topic = route.params.topic || "grades";
  useEffect(() => { document.title = "Help - DPR Drishti"; }, []);
  return (
    <main id="main" className="container view-enter" tabIndex={-1}>
      <h1>Help</h1>
      <div className="row">
        <nav className="col-3" aria-label="Help topics">
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }} className="stack">
            {TOPICS.map(([id, label]) => <li key={id}><Link to={`/help/${id}`} aria-current={id === topic ? "page" : undefined}>{label}</Link></li>)}
          </ul>
        </nav>
        <section className="col-9 section stack">
          {topic === "grades" ? (
            <>
              <h2>Grades</h2>
              <p>Each observation has a grade that says how serious it would be if it is real. Grades are computed by Drishti's draft grading rules. These rules are a proposal; they are not NHAI or MoRTH policy and have not yet been tested with serving officers.</p>
              {cat ? <SummaryList items={cat.grades.map(g => ({ key: g.grade, label: <GradeTag grade={g.grade} />, value: g.definition }))} /> : null}
              <p>For money, "small" and "large" are judged against the materiality level: 1% of the civil construction cost.</p>
            </>
          ) : topic === "source-reference" ? (
            <><h2>Reading a source reference</h2><p>Every value taken from a document shows where it came from: "DPR - page 45". Select it to open the page with the quoted text boxed. The page number is the PDF page; the printed page number is shown on hover when it differs. Spreadsheets show the sheet and cells; presentations show the slide; drawings show the sheet number.</p></>
          ) : topic === "shortcuts" ? (
            <><h2>Keyboard shortcuts</h2><SummaryList items={[["Esc", "Close the source pane"], ["[ and ]", "Previous / next source"], ["Up / Down", "Move the selected row in a table"], ["Enter", "Open the selected row"]].map(([k, v]) => ({ key: k, label: <kbd>{k}</kbd>, value: v }))} /></>
          ) : topic === "limits" ? (
            <><h2>Known limits</h2><ul><li>Sign-in records name and role without a password. It is a demonstration; sign-in through NHAI single sign-on is planned and not yet connected.</li><li>Existing-to-design chainage conversion has a residual error, stated per structure.</li><li>The NHAI 24-point checklist form was not found.</li><li>Role-to-volume assignment in the DPR Cell is Drishti's interpretation.</li><li>Tested on a constructed sample of 23 known defects; this is not a statistical accuracy claim.</li></ul></>
          ) : topic === "evaluator-guide" ? (
            <><h2>Evaluator guide</h2><ol><li>Open an observation and its source page.</li><li>Open the Register and compare minor-bridge counts.</li><li>Accept an observation and see it in History.</li><li>Choose another role in "Act as" and continue the review at that level.</li><li>Use "Reset the sample" to start again.</li></ol></>
          ) : topic === "glossary" ? (
            <><h2>Glossary</h2><SummaryList items={[["Review", "One submission of one stage report as it moves through the review levels."], ["Observation", "A defect or gap in the submission, raised by the checks or by an officer, with a grade, a source and a decision."], ["Remark", "Text an officer adds to one observation. It is part of the review record."], ["Review record", "Every decision, remark, note and movement on a review, in order, with who, when and why. Entries cannot be edited or deleted."], ["Record check", "The automatic check that no entry in the review record has been altered since it was written."]].map(([k, v]) => ({ key: k, label: k, value: v }))} /></>
          ) : (
            <><h2>About DPR Drishti</h2><p>DPR Drishti checks Detailed Project Reports for National Highways against their own figures, across their documents and against published rules, and records each officer's decision. Version 2.0.0.</p></>
          )}
        </section>
      </div>
    </main>
  );
}

export function Admin({ me }) {
  const [status] = useJson("/api/system/status");
  const [cat] = useJson("/api/v2/roles");
  useEffect(() => { document.title = "Administration - DPR Drishti"; }, []);
  if (!me.role.actions.includes("administer")) return <main id="main" className="container"><Alert kind="warning">Administration is for the Administrator.</Alert></main>;
  const roles = cat ? cat.roles.filter(r => r.kind !== "evaluator") : [];
  return (
    <main id="main" className="container view-enter stack" tabIndex={-1}>
      <h1>Administration</h1>
      <section className="section">
        <h2>System status</h2>
        {status ? <SummaryList items={[
          { key: "ai", label: "Language model", value: status.ai && status.ai.enabled ? "On" : "Off" },
          { key: "ds", label: "Source documents folder", value: status.dataset && status.dataset.available ? "Available" : "Not found - set DRISHTI_DATASET_DIR (docs/OPERATIONS.md)" },
          { key: "dsn", label: "Source documents found", value: status.dataset ? `${status.dataset.found} of ${status.dataset.documents}` : "-" },
        ]} /> : null}
      </section>
      <section>
        <h2>Permissions by role</h2>
        {cat ? (
          <Table dense caption={`Permissions by role - ${cat.matrix.length} actions, ${roles.length} roles`} rowKey={r => r.action} rows={cat.matrix}
            columns={[{ id: "action", label: "Action" }, ...roles.map(r => ({ id: r.id, label: r.title, render: row => (row.roles[r.id] ? "Yes" : "-") }))]} />
        ) : null}
      </section>
    </main>
  );
}
