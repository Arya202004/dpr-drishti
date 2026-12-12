/**
 * @module   features/approval/api
 * @layer    ui
 * @stability beta
 *
 * Data hooks and actions for the four approval views. Wraps the per-level endpoints:
 *   GET  /api/approval/queue?level=N            runs waiting at level N
 *   GET  /api/runs/:id/approval/brief?level=N   purpose-built payload (timeline, meter, level sections)
 *   POST /api/runs/:id/approval/forward|return  hand-offs (note / reason required)
 *   POST /api/runs/:id/approval/conclude        final decision (level 4)
 *   POST /api/runs/:id/approval                 legacy: recommend / approve / reject
 *   PATCH/POST /api/runs/:id/findings[/bulk]    observation triage
 * Hand-offs return the approval payload `{approval, summary, stages}`; the server fires notifications.
 */
import { useMemo } from "react";
import { api, useApi } from "../../app/api";

const KEY = "drishti.approval.seen";
/** Epoch seconds the officer last viewed `runId` (0 = never). Stored per officer in localStorage. */
export function getLastViewed(officerId, runId) {
  try { return Number(JSON.parse(localStorage.getItem(KEY) || "{}")[`${officerId}:${runId}`]) || 0; } catch { return 0; }
}
/** Record "now" as the last-viewed time of a run for this officer. */
export function markViewed(officerId, runId) {
  try {
    const m = JSON.parse(localStorage.getItem(KEY) || "{}"); m[`${officerId}:${runId}`] = Date.now() / 1000;
    localStorage.setItem(KEY, JSON.stringify(m));
  } catch { /* storage blocked: diff simply shows everything */ }
}

/** Queue of runs at `level`. @returns {{data,error,loading,reload}} data = {level,title,items[]} */
export const useQueue = level => useApi(`/api/approval/queue?level=${level}`);

/**
 * Brief of run `rid` for `level`. `since` (epoch seconds) is frozen at mount so the "what changed" diff stays
 * stable while the officer reads; the view then calls `markViewed` on leave.
 */
export function useBrief(rid, level, officerId) {
  const since = useMemo(() => getLastViewed(officerId, rid), [rid, officerId]);
  const r = useApi(rid ? `/api/runs/${rid}/approval/brief?level=${level}&since=${since}` : null);
  return { ...r, since };
}

/** Run `fn` and normalise to `{ok, data, error}`; network failures become errors, never throw. */
async function safe(fn) {
  try { const d = await fn(); return d && d.error ? { ok: false, error: d.error, data: d } : { ok: true, data: d }; }
  catch (e) { return { ok: false, error: "Could not reach the server. Check your connection and retry." }; }
}

export const act = {
  /** Forward to the next level (note required). */
  forward: (rid, note) => safe(() => api.post(`/api/runs/${rid}/approval/forward`, { note })),
  /** Return to the previous level (reason required). */
  back: (rid, reason) => safe(() => api.post(`/api/runs/${rid}/approval/return`, { reason })),
  /** Record a recommendation without moving the run (roles that cannot approve their stage). */
  recommend: (rid, stage, comment) => safe(() => api.post(`/api/runs/${rid}/approval`, { stage, action: "recommend", comment })),
  /** Final decision: decision = approve | approve_with_conditions | reject. */
  conclude: (rid, decision, comment, conditions) => safe(() => api.post(`/api/runs/${rid}/approval/conclude`, { decision, comment, conditions })),
  /** Accept / dismiss / reopen ("") one observation, optionally with a note. */
  decide: (rid, fid, decision, note = "") => safe(() => api.patch(`/api/runs/${rid}/findings/${fid}`, { decision, note })),
  /** Flag an observation for the next level without deciding it. */
  escalate: (rid, fid, on, note = "") => safe(() => api.patch(`/api/runs/${rid}/findings/${fid}`, { escalate: on, note })),
  /** Decide many observations at once. */
  bulk: (rid, ids, decision, note) => safe(() => api.post(`/api/runs/${rid}/findings/bulk`, { ids, decision, note })),
};

/** Who is responsible at `stageIdx` (from the stage list returned by hand-offs). */
export const stageInfo = (stages, idx) => (stages && stages[idx]) || null;
