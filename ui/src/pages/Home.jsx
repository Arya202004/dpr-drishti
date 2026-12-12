/**
 * @module   pages/Home
 * @layer    ui
 * @stability stable
 *
 * Home: hero, storyboard strip, upload flow, pipeline progress and the first-run guided tour.
 * Flows: "Analyse DPR" -> POST /api/verify (multipart: files, schedules) -> poll job -> /review/:runId.
 *        "Try a sample DPR" -> POST /api/demo -> poll job -> /review/:runId.
 * Side effects: stores `activeRun` in localStorage; marks the tour seen when finished/skipped.
 */
import { useEffect, useState } from "react";
import { api, pollJob } from "../app/api";
import { navigate } from "../app/router";
import { Button, Callout } from "../app/ui";
import Tour, { tourSeen } from "../app/Tour";
import Hero from "./home/Hero";
import Storyboard from "./home/Storyboard";
import Upload from "./home/Upload";
import Pipeline from "./home/Pipeline";

export default function Home() {
  const [dpr, setDpr] = useState([]); const [sched, setSched] = useState([]);
  const [job, setJob] = useState(null); const [err, setErr] = useState(""); const [tour, setTour] = useState(false);
  const busy = job && !job.done;
  useEffect(() => { if (!tourSeen()) { const t = setTimeout(() => setTour(true), 900); return () => clearTimeout(t); } return undefined; }, []);

  const run = async start => {
    setErr(""); setJob({ stage: "queued", pct: 0, log: [], done: false });
    try {
      const r = await start(); if (r.error) throw new Error(r.error);
      const j = await pollJob(r.job, setJob); if (j.error) throw new Error(j.error);
      const id = j.result.run_id; try { localStorage.setItem("activeRun", id); } catch { /* ignore */ }
      setDpr([]); setSched([]); navigate(`/review/${id}`);
    } catch (e) { setErr(String(e.message || e)); setJob(null); }
  };
  const analyse = () => run(() => { const f = new FormData(); dpr.forEach(x => f.append("files", x)); sched.forEach(x => f.append("schedules", x)); return api.post("/api/verify", f, true); });
  const sample = () => run(() => api.post("/api/demo", {}));

  return <div className="page home">
    <Hero>
      <Button variant="signal" icon="sparkles" disabled={busy} onClick={sample}>Try a sample DPR</Button>
      <Button variant="secondary" icon="upload" onClick={() => document.getElementById("drop-dpr")?.focus()}>Upload my DPR</Button>
      <Button variant="ghost" icon="play" onClick={() => setTour(true)}>Take the tour</Button>
    </Hero>
    <Storyboard />
    {!busy && <Upload dprFiles={dpr} setDprFiles={setDpr} schedFiles={sched} setSchedFiles={setSched} onAnalyse={analyse} onSample={sample} disabled={busy} />}
    {busy && <Pipeline job={job} />}
    {err && <Callout tone="error">{err}</Callout>}
    <Tour open={tour} onClose={() => setTour(false)} />
  </div>;
}
