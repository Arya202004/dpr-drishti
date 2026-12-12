/**
 * @module   pages/home/Pipeline
 * @layer    ui
 * @stability stable
 *
 * Pipeline progress view: stage stepper with a scan effect, progress meter, live log and queue position.
 * Driven by a /api/jobs/<id> payload: {stage, pct, msg, log[], queue_position?, error?}.
 *
 * Props: job (payload), stages ([[key,label]...], default VERIFY_STAGES).
 */
import { Callout, Card, Icon, Meter } from "../../app/ui";

export const VERIFY_STAGES = [["ingest", "Reading submission (PDF / DOCX / XLSX / PPTX)"], ["structure", "Extracting structure, parameters & citations"],
  ["llm", "AI: grounded reading of edge cases"], ["verify", "Running checks against the IRC / MoRTH baseline"], ["finalise", "Building coverage map"],
  ["sched", "Technical schedules: reading, checking and cross-checking with the DPR"]];

const Scan = () => <div className="scan" aria-hidden="true">{Array.from({ length: 14 }, (_, i) =>
  <i key={i} style={{ left: 8 + (i % 2) * 8 + "%", top: 10 + i * 8 + "px", width: 30 + ((i * 37) % 55) + "%", animationDelay: i * 0.12 + "s" }} />)}<b /></div>;

export default function Pipeline({ job, stages = VERIFY_STAGES }) {
  const cur = Math.max(0, stages.findIndex(s => s[0] === job.stage));
  const log = (job.log || []).slice(-6);
  return <Card className="pipeline" aria-busy={!job.done} role="region" aria-label="Analysis progress">
    <h2 style={{ fontSize: 19 }}><Icon name="cpu" /> Working… <span className="muted small">{job.msg}</span></h2>
    {job.queue_position > 0 && <Callout tone="info">Queued - position {job.queue_position}. Analysis starts automatically.</Callout>}
    <Meter value={job.pct || 0} label="Analysis progress" />
    <div className="grid g2" style={{ marginTop: 16 }}>
      <ol className="steps">{stages.map(([k, l], i) => <li key={k} className={i < cur ? "done" : i === cur && !job.done ? "act" : ""} aria-current={i === cur ? "step" : undefined}>
        <Icon name={i < cur ? "check" : i === cur ? "scan" : "clock"} />{l}</li>)}</ol>
      <div><Scan /><ul className="livelog" aria-live="polite">{log.map((l, i) => <li key={i}>{typeof l === "string" ? l : l.msg || JSON.stringify(l)}</li>)}</ul></div>
    </div>
    {job.error && <Callout tone="error">{job.error}</Callout>}
  </Card>;
}
