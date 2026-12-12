/**
 * @module   pages/About
 * @layer    ui
 * @stability stable
 *
 * Route `#/about/:section?` - About & trust. A short README summary, how a review works, Ethics & limits,
 * the privacy statement (what is sent to the language model, read live from /api/system/status), the sample
 * benchmark with its honest caveat (read live from the Review-quality payload of a saved sample run), API docs
 * and the product version. Footer links deep-link to a section, which is scrolled into view.
 * Props: `{route}` (`route.params.section` = overview | how | ethics | privacy | benchmark | api).
 */
import { useBenchmark } from "../app/useBenchmark";
import { useEffect } from "react";
import { useApi } from "../app/api";
import { Callout, Card, Icon } from "../app/ui";
import { VERSION } from "../app/version";
import "./about.css";

const HOW = [
  ["Upload", "A DPR with its technical schedules (drawings, BOQ and an alignment KMZ can follow in the Library)."],
  ["Understand", "Pages, tables, parameters and structure registers are read; every value keeps its page and quote."],
  ["Verify", "Rules compare the DPR with IRC / MoRTH baselines, check arithmetic and chainages, and cross-check documents."],
  ["Decide", "The officer accepts or dismisses each observation from the evidence drawer. Nothing is decided automatically."],
  ["Approve", "Four levels hand the file on with notes. Every action is written to a tamper-evident log."],
];
const LIMITS = [
  "The tool never approves anything. Observations are advisory and every one waits for an officer decision.",
  "Every claim cites its evidence (document, page, table, value, clause). 'Insufficient evidence' is a legitimate outcome and is shown as such.",
  "Confidence is the tool's own estimate, not a calibrated probability. Treat low-confidence items as prompts to check the source.",
  "The IRC / MoRTH baseline comes from one public reference document and an edition catalogue; it is not an official clause library.",
  "Drawing geometry is not interpreted: drawings are used for sheet metadata, chainage ranges and the places where evidence sits.",
  "The 3D corridor uses flat terrain with an exaggerated road width; it is orientation help, not a survey.",
  "Sign-in is a demonstration (role and name). Production use needs NHAI single sign-on.",
  "Your analyses are private to you. The saved sample analyses are read only for everyone; use 'Make my copy' to decide, forward or approve on a sample.",
  "Observation wording, quotes and AI explanations are in English; the Hindi interface translates the screen labels only.",
];
const API = [
  ["GET", "/api/health", "Liveness and whether AI is configured"], ["GET", "/api/system/status", "AI quota, queue, store and privacy facts"],
  ["POST", "/api/verify", "Upload a DPR (multipart) and start an analysis job"], ["GET", "/api/jobs/<id>", "Job progress and result"],
  ["GET", "/api/runs/<id>", "Full run: findings, evidence, verdict"], ["PATCH", "/api/runs/<id>/findings/<fid>", "Accept or dismiss an observation"],
  ["GET", "/api/runs/<id>/approval/brief?level=N", "Per-level approval brief"], ["GET", "/api/history", "Saved analyses"],
  ["GET", "/api/runs/<id>/export.csv", "Observations as CSV (also .xlsx, .docx, .kmz)"],
  ["POST", "/api/runs/<id>/clone", "Make your own editable copy of a saved (read-only) analysis"],
];

/** A titled anchor section. */
const Section = ({ id, title, icon, children }) => <Card as="section" className="about-sec" id={"about-" + id} aria-labelledby={"h-" + id}>
  <h2 id={"h-" + id}><Icon name={icon} /> {title}</h2>{children}</Card>;

/** Live benchmark of the saved sample run, with its caveat and the known misses. */
function Benchmark() {
  const { B } = useBenchmark();
  const total = B?.extended_total ?? B?.total, found = B?.extended_found ?? B?.found;
  return <>
    {B ? <>
      <p className="about-fig"><strong className="tnum">{found} of {total}</strong> planted defects in the bundled sample bundle are found by the review ({B.found} of {B.total} in the original core set).</p>
      {B.known_misses?.length > 0 && <><p className="small">Known misses, kept in the list on purpose:</p><ul className="small">{B.known_misses.map(m => <li key={m}>{m}</li>)}</ul></>}
    </> : <p className="muted small">The planted-defect score appears here when a saved sample analysis is available.</p>}
    <Callout tone="warn" icon="alert">This is a self-made sample: the defects were planted by the same team that wrote the checks, so the result is a regression guard and a demonstration, <strong>not a statistical claim</strong> about accuracy on real DPRs. False alarms are counted on clean copies in the repository's benchmark document (docs/BENCHMARK.md) and are reported there as they are.</Callout>
  </>;
}

/** Privacy statement fed by /api/system/status.privacy. */
function Privacy() {
  const { data } = useApi("/api/system/status");
  const sent = data?.privacy?.sent_to_gemini, not = data?.privacy?.not_sent;
  const images = data?.privacy?.send_images ?? data?.ai?.send_images;
  const aiOn = data?.ai ? data.ai.enabled !== false : null;
  return <>
    <p>Your uploaded files stay on this server. The language model (Google Gemini) is <strong>optional</strong>: when it is not configured, paused, or your daily allowance is used, nothing from your documents is sent anywhere and every check still runs.{aiOn != null && <> On this server AI is currently <strong>{aiOn ? "on" : "off"}</strong>.</>}</p>
    <h3>When AI is on, only these text excerpts are sent</h3>
    <ul>{(sent || ["Extracted text of up to four pages at a time, for pages the rule reader cannot interpret", "An observation's title, description and up to three quoted evidence lines, to draft plain-language wording", "The figures of a review, to draft the optional summary"]).map(s => <li key={s}>{s}</li>)}</ul>
    <h3>Never sent</h3>
    <ul>{(not || ["Uploaded files themselves", "Names or roles of officers"]).map(s => <li key={s}>{s}</li>)}</ul>
    <p><strong>Page images</strong> (drawings, scanned pages) are sent only if the operator sets <code>AI_SEND_IMAGES=1</code>. Default: off. On this server it is currently <strong>{images ? "ON" : "OFF"}</strong>.</p>
    <p className="small muted">Every AI-written sentence is discarded unless each number in it appears in the cited evidence, and identical requests are cached so they are not sent twice. Each visitor has a daily AI allowance so that everyone gets a turn; saved analyses never call the model.</p>
  </>;
}

export default function About({ route }) {
  const sec = route.params.section;
  useEffect(() => { if (sec) document.getElementById("about-" + sec)?.scrollIntoView({ behavior: "auto", block: "start" }); else window.scrollTo(0, 0); }, [sec]);
  return <div className="page about">
    <h1>About DPR Drishti</h1>
    <p className="lead">Evidence-linked review of Detailed Project Reports for highway projects. <em>Drishti</em> means vision. The officer decides.</p>
    <div className="stack">
      <Section id="overview" title="What it is" icon="eye">
        <p>DPR Drishti reads a Detailed Project Report together with its technical schedules, drawings, BOQ and alignment file and gives the reviewing engineer a ranked list of observations: deviations from IRC / MoRTH requirements, arithmetic and chainage errors, and inconsistencies between documents. Every observation points to the document, page, table, value and clause it rests on. It is AI-assisted: rules do the checking, and an optional language model drafts plain-language explanations. Accepting, dismissing and approving remain human decisions, recorded in a tamper-evident log. English and Hindi.</p>
        <ol className="about-how">{HOW.map(([h, t]) => <li key={h}><strong>{h}</strong> {t}</li>)}</ol>
      </Section>
      <Section id="ethics" title="Ethics and limits" icon="shield"><ul>{LIMITS.map(l => <li key={l}>{l}</li>)}</ul></Section>
      <Section id="privacy" title="Privacy: what is sent to the AI model" icon="lock"><Privacy /></Section>
      <Section id="benchmark" title="Benchmark, with its caveat" icon="verified"><Benchmark /></Section>
      <Section id="api" title="API documentation" icon="file">
        <p>The interface is a plain JSON API. The full reference is <code>docs/API.md</code> in the repository; the main routes are:</p>
        <div className="scroll-x" tabIndex={0} role="region" aria-label="API routes"><table className="t"><thead><tr><th scope="col">Method</th><th scope="col">Route</th><th scope="col">Purpose</th></tr></thead>
          <tbody>{API.map(([m, r, p]) => <tr key={r}><td><code>{m}</code></td><td><code>{r}</code></td><td>{p}</td></tr>)}</tbody></table></div>
        <p className="small">Live: <a href="/api/health">/api/health</a> · <a href="/api/system/status">/api/system/status</a>. Changes (POST, PATCH, DELETE) need the bearer token issued at sign-in.</p>
      </Section>
      <p className="small muted">Version {VERSION}</p>
    </div>
  </div>;
}
