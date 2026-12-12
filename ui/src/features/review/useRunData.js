/**
 * @module   features/review/useRunData
 * @layer    ui
 * @stability stable
 *
 * Loads one run (GET /api/runs/:id) and exposes optimistic officer-decision helpers. Decisions are applied
 * locally first and rolled back with a toast if the server refuses, so the list never feels laggy.
 *
 * Returns `{run, loading, error, reload, decide(finding, decision), bulk(ids, decision), replaceFinding(f)}`.
 */
import { useCallback, useEffect, useState } from "react";
import { api } from "../../app/api";
import { useToast } from "../../app/ui";
import { withDecision } from "./shared";

/** @param {string|null} runId @returns {object} see module header. */
export default function useRunData(runId) {
  const [state, setState] = useState({ run: null, loading: true, error: null });
  const toast = useToast();

  const load = useCallback(() => {
    if (!runId) { setState({ run: null, loading: false, error: null }); return () => {}; }
    let live = true;
    api.get("/api/runs/" + runId)
      .then(d => live && setState({ run: d && !d.error ? d : null, loading: false, error: d?.error || null }))
      .catch(e => live && setState({ run: null, loading: false, error: String(e.message || e) }));
    return () => { live = false; };
  }, [runId]);

  useEffect(() => { setState(s => ({ ...s, loading: true })); return load(); }, [load]);

  const mapFindings = useCallback(fn => setState(s => (s.run ? { ...s, run: { ...s.run, findings: s.run.findings.map(fn) } } : s)), []);

  /** Record one decision ("accept" | "dismiss" | "" to reset). Resolves true on success. */
  const decide = useCallback(async (finding, decision) => {
    const before = finding.decision || "";
    mapFindings(f => (f.id === finding.id ? withDecision(f, decision) : f));
    const res = await api.patch(`/api/runs/${runId}/findings/${finding.id}`, { decision }).catch(e => ({ error: String(e.message || e) }));
    if (res?.error) {
      mapFindings(f => (f.id === finding.id ? withDecision(f, before) : f));
      toast("Could not save the decision: " + res.error, { tone: "error" });
      return false;
    }
    return true;
  }, [runId, mapFindings, toast]);

  /** Apply one decision to many observations in one request. Resolves the number changed. */
  const bulk = useCallback(async (ids, decision) => {
    const set = new Set(ids);
    const res = await api.post(`/api/runs/${runId}/findings/bulk`, { ids, decision }).catch(e => ({ error: String(e.message || e) }));
    if (res?.error) { toast("Bulk update failed: " + res.error, { tone: "error" }); return 0; }
    mapFindings(f => (set.has(f.id) ? withDecision(f, decision) : f));
    return ids.length;
  }, [runId, mapFindings, toast]);

  /** Swap in an updated finding (e.g. after "Explain with AI"). */
  const replaceFinding = useCallback(nf => mapFindings(f => (f.id === nf.id ? { ...f, ...nf } : f)), [mapFindings]);

  return { ...state, reload: load, decide, bulk, replaceFinding };
}
