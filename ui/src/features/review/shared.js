/**
 * @module   features/review/shared
 * @layer    ui
 * @stability stable
 *
 * Constants and pure helpers shared by the Review page modules: severity order, verdict presentation,
 * evidence role labels, the decision -> status mapping and the 5-step flow computation.
 * No React and no network access, so everything here is unit-testable.
 */

/** Severity levels, most serious first. */
export const SEVERITIES = ["Critical", "Major", "Minor", "Advisory"];

/** CSS variable names for each severity (fill / text-safe). */
export const SEV_FILL = {
  Critical: "var(--sev-critical)", Major: "var(--sev-major)", Minor: "var(--sev-minor)", Advisory: "var(--sev-advisory)",
};
export const SEV_TEXT = {
  Critical: "var(--sev-critical-text)", Major: "var(--sev-major-text)", Minor: "var(--sev-minor-text)", Advisory: "var(--sev-advisory-text)",
};

/** How each verdict state is presented: icon, chip tone and the CSS variable of its accent colour. */
export const VERDICT_STYLE = {
  not_valid: { icon: "fail", tone: "critical", color: "var(--sev-critical)", text: "var(--sev-critical-text)" },
  revise: { icon: "alert", tone: "major", color: "var(--sev-major)", text: "var(--sev-major-text)" },
  valid: { icon: "ok", tone: "ok", color: "var(--ok)", text: "var(--ok-text)" },
};

/** Human label for the role an evidence item plays in an observation. */
export const ROLE_LABEL = {
  dpr: "DPR", target: "Submission", support: "Supporting document", reference: "IRC/MoRTH baseline", other: "Calculation",
};

/** Status text the server stores for each decision (mirrors server DECISION_STATUS). */
export const DECISION_STATUS = { accept: "Accepted by officer", dismiss: "Dismissed by officer", "": "For officer review" };

/** @returns {string} the scope of a finding: "dpr", "cross" or "supporting". */
export const scopeOf = f => f.scope || "dpr";

/** @returns {boolean} true for findings produced by cross-validation or supporting-document checks. */
export const isCrossScope = f => scopeOf(f) === "cross" || scopeOf(f) === "supporting";

/** Return a copy of `f` with decision `d` applied locally (the server applies the same mapping). */
export const withDecision = (f, d) => ({ ...f, decision: d, status: DECISION_STATUS[d] ?? f.status });

/** Count findings per severity. @returns {Object<string,number>} */
export function countBySeverity(findings) {
  const out = { Critical: 0, Major: 0, Minor: 0, Advisory: 0 };
  findings.forEach(f => { if (f.severity in out) out[f.severity] += 1; });
  return out;
}

/** The evidence item shown first for a finding (the submission itself when there is one). */
export const primaryEvidence = f => (f.evidence || []).find(e => e.role === "target" || e.role === "dpr") || (f.evidence || [])[0] || {};

/** The supporting / reference evidence an observation compares against, if any. */
export const comparedEvidence = (f, primary) => (f.evidence || []).find(e => e !== primary && (e.role === "support" || e.role === "reference"));

/** Page label of an evidence item: printed label when the document has one, else the physical page. */
export const pageLabel = e => e.plabel || e.page;

/** Does the run carry an alignment KML/KMZ (enables the Map and 3D tabs)? */
export const hasAlignmentFile = run => (run.docs || []).some(d => /\.(kml|kmz)$/i.test(d.name || "")) ||
  (run.support || []).some(s => s.category === "alignment" && /\.(kml|kmz)$/i.test(s.name || ""));

/** Does the run carry drawing documents (enables the Drawings tab)? */
export const hasDrawings = run => (run.docs || []).some(d => d.category === "drawings") || (run.support || []).some(s => s.category === "drawings");

/**
 * Headline numbers of a finished cross-validation, derived from the run (the report endpoint computes the same).
 * @returns {{discrepancies:number, completeness:number, inside:number, comparisons:number, mismatches:number}}
 */
export function crossStats(run) {
  const cross = (run.findings || []).filter(isCrossScope);
  const matrix = run.cross?.matrix || [];
  const mismatched = m => Object.values(m.support || {}).some(c => c && !c.match);
  return {
    discrepancies: cross.filter(f => scopeOf(f) === "cross" && f.category !== "Completeness").length,
    completeness: cross.filter(f => f.category === "Completeness").length,
    inside: cross.filter(f => scopeOf(f) === "supporting" && f.category !== "Completeness").length,
    comparisons: matrix.length,
    mismatches: matrix.filter(mismatched).length,
  };
}

/** Names of the DPR documents of a run, joined for a title. */
export const dprTitle = run => (run.docs || []).filter(d => (d.category || "dpr") === "dpr").map(d => d.name).join(", ") || run.id;

/**
 * Compute the 5-step review flow and its completion state.
 *
 * Step 1 is done only when every DPR observation has an officer decision; step 3 only when schedules
 * exist, cross-validation has run and every cross/supporting observation is decided.
 *
 * @param {object} run Run payload from GET /api/runs/:id.
 * @param {string} tab Active review tab id.
 * @returns {{id:string, label:string, state:"done"|"todo"|"active"|"bad", sub:string, target:"verification"|"library"|"supporting"|"summary"}[]}
 */
export function computeFlow(run, tab) {
  const support = run.support || [];
  const hasSchedule = support.some(s => s.category === "schedules");
  const approval = run.approval;
  const approvalState = approval ? approval.state : "in_progress";
  const pending = scopes => (run.findings || []).filter(f => scopes.includes(scopeOf(f)) && !f.decision).length;
  const pDpr = pending(["dpr"]);
  const pCross = pending(["cross", "supporting"]);
  const crossDone = hasSchedule && !!run.cross && pCross === 0;
  const crossSub = !hasSchedule ? "Needs schedules" : !run.cross ? "Pending" : pCross === 0 ? "Completed" : `${pCross} awaiting officer decision`;
  const approvalSub = approvalState === "in_progress" ? `Stage ${(approval?.current || 0) + 1} of 4` : approvalState;
  return [
    { id: "verify", label: "IRC / MoRTH verification", state: pDpr === 0 ? "done" : "todo", sub: pDpr === 0 ? "Completed" : `${pDpr} awaiting officer decision`, target: "verification" },
    { id: "docs", label: "Supporting documents", state: support.length ? "done" : "todo", sub: support.length ? `${support.length} uploaded` : "Upload in the Library", target: "library" },
    { id: "cross", label: "Cross-check with technical schedules", state: crossDone ? "done" : "todo", sub: crossSub, target: hasSchedule && run.cross ? "supporting" : "library" },
    { id: "summary", label: "Final summarised review", state: tab === "summary" ? "active" : "todo", sub: "Summary & severity", target: "summary" },
    { id: "approval", label: "Approval", state: approvalState === "approved" ? "done" : approvalState === "rejected" ? "bad" : "todo", sub: approvalSub, target: "summary" },
  ];
}
