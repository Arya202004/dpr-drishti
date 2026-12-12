/**
 * @module   features/library/useLibraryJobs
 * @layer    ui
 * @stability stable
 *
 * Actions of the Library page with their job state: upload supporting documents (POST /api/runs/:id/support),
 * run cross-validation (POST /api/runs/:id/cross-validate), delete a document (DELETE .../support/:docid).
 * Background jobs are polled until done; the run is reloaded afterwards. Uploading drawings also starts the
 * optional drawing OCR, as the original flow did.
 *
 * Returns `{job, kind, busy, error, upload(category, files), runCross(), remove(docId), clearError()}`.
 */
import { useCallback, useState } from "react";
import { api, pollJob } from "../../app/api";

/** Stage lists understood by pages/home/Pipeline for each job kind. */
export const STAGES = {
  ingest: [["ingest", "Reading documents"], ["extract", "Extracting values, tables and drawing details"]],
  cross: [["ingest", "Loading the DPR and supporting documents"], ["cross", "Comparing every document with the technical schedules"],
    ["supporting", "Checking each document for anomalies"], ["finalise", "Linking evidence"]],
};

/** @param {string} runId @param {()=>void} reload Called after each change. */
export default function useLibraryJobs(runId, reload) {
  const [job, setJob] = useState(null);
  const [kind, setKind] = useState("ingest");
  const [error, setError] = useState("");

  /** Start a job-returning request and follow it to the end. */
  const follow = useCallback(async (k, start) => {
    setError(""); setKind(k);
    setJob({ stage: "queued", pct: 0, log: [], done: false });
    try {
      const r = await start();
      if (r.error) throw new Error(r.error);
      const j = await pollJob(r.job, setJob);
      if (j.error) throw new Error(j.error);
      return true;
    } catch (e) { setError(String(e.message || e)); return false; }
    finally { setJob(null); reload(); }
  }, [reload]);

  const upload = useCallback(async (category, files) => {
    if (!files.length) return;
    const form = new FormData();
    form.append("category", category);
    files.forEach(f => form.append("files", f));
    const ok = await follow("ingest", () => api.post(`/api/runs/${runId}/support`, form, true));
    if (ok && category === "drawings") api.post(`/api/runs/${runId}/drawing-ocr`, {}).catch(() => {});
  }, [follow, runId]);

  const runCross = useCallback(() => follow("cross", () => api.post(`/api/runs/${runId}/cross-validate`)), [follow, runId]);

  const remove = useCallback(async docId => {
    const r = await api.del(`/api/runs/${runId}/support/${docId}`);
    if (r.error) setError(r.error);
    reload();
  }, [runId, reload]);

  return { job, kind, busy: !!job, error, upload, runCross, remove, clearError: () => setError("") };
}
