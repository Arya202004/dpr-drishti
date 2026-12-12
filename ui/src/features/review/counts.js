/**
 * @module   features/review/counts
 * @layer    ui
 * @stability stable
 *
 * The single source of truth for observation counts. Hero, tab badges, charts, summary and approval captions
 * all derive their numbers from `runCounts(run)`, so "54" and "56" can never disagree: every figure is either
 * the DPR scope, the cross-document scope or the total, and `scopeLabel` spells the scope out.
 * Pure functions, no React.
 */
import { SEVERITIES, isCrossScope, scopeOf } from "./shared";

/** Count a list of findings: total, per severity, decided and awaiting. */
function tally(list) {
  const bySev = Object.fromEntries(SEVERITIES.map(s => [s, 0]));
  list.forEach(f => { if (f.severity in bySev) bySev[f.severity] += 1; });
  const decided = list.filter(f => f.decision).length;
  return { n: list.length, bySev, decided, pending: list.length - decided };
}

/**
 * @param {object} run Run payload.
 * @returns {{dpr:ReturnType<typeof tally>, cross:ReturnType<typeof tally>, all:ReturnType<typeof tally>}}
 */
export function runCounts(run) {
  const f = run?.findings || [];
  return { dpr: tally(f.filter(x => scopeOf(x) === "dpr")), cross: tally(f.filter(isCrossScope)), all: tally(f) };
}

/** Scope caption, e.g. "54 DPR + 2 cross-document = 56 observations" (or just "54 DPR observations"). */
export const scopeLabel = c => (c.cross.n ? `${c.dpr.n} DPR + ${c.cross.n} cross-document = ${c.all.n} observations` : `${c.dpr.n} DPR observations`);
