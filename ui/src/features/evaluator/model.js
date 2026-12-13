/**
 * @module   features/evaluator/model
 * @layer    ui
 * @stability stable
 *
 * Pure logic of evaluator mode (R-EVAL; unit-tested in ui/tests/evaluator_model.test.mjs): the stepper of the review
 * chain, the role a step switches to, and the guided route "Follow this DPR through all four levels" - its steps come
 * from GET /api/v2/evaluator/route, its position is kept by the browser, and it never blocks (it can be switched off
 * at any step).
 *
 *   stepperItems(flow, viewLevel)             levels of the chain with where the file is and what is being viewed
 *   levelName(label)                          "Level 2 - RO vetting" -> "RO vetting" (the stepper shows the number as its marker)
 *   roleForLevel(roles, level)                the role a level step switches to
 *   stepTarget(step, sampleId)                {role, path} a guided step opens
 *   readGuide(raw) / writeGuide(guide)        {on, i} kept in localStorage as JSON text
 *   moveGuide(guide, delta, total)            previous / next, clamped to 1..total
 *   startGuide(route)                         guide state when the route is switched on
 */

/**
 * The chain drawn by the stepper. `flow` comes from the desk payload (`desk.evaluator.flow`).
 * @param {{level: number, label: string, state: ("done"|"current"|"next")}[]} flow
 * @param {(number|null)} viewLevel level of the role being viewed
 * @returns {{level: number, label: string, state: string, viewing: boolean}[]}
 */
export const stepperItems = (flow, viewLevel) => (flow || []).map(f => ({ ...f, viewing: f.level === viewLevel }));

/** A level label without its "Level n - " prefix. */
export const levelName = label => String(label || "").replace(/^Level \d+ - /, "");

/**
 * The role a level step switches to: the first working role of that level in the catalogue.
 * @param {{id: string, level: (number|null), kind: string}[]} roles catalogue roles
 * @param {number} level
 * @returns {(string|null)} role id
 */
export function roleForLevel(roles, level) {
  const r = (roles || []).find(x => x.level === level && ["officer", "external"].includes(x.kind));
  return r ? r.id : null;
}

/**
 * Where a guided step opens: the role to act as and the path to show (the file at "desk", a review tab, or the decision page).
 * @param {{role_id: string, screen: string, tab?: string}} step a step of the route payload
 * @param {string} sampleId the evaluator's own sample review
 * @returns {{role: string, path: string}}
 */
export function stepTarget(step, sampleId) {
  const path = step.screen === "desk" ? "/reviews" : step.screen === "decision" ? `/reviews/${sampleId}/decision` : `/reviews/${sampleId}/${step.tab || "overview"}`;
  return { role: step.role_id, path };
}

/** localStorage key of the guided route state. */
export const GUIDE_KEY = "drishti.guide";

/** Parse the stored guide state; anything unreadable is "off at step 1". */
export function readGuide(raw) {
  try {
    const g = JSON.parse(raw);
    return { on: Boolean(g.on), i: Number.isInteger(g.i) && g.i >= 1 ? g.i : 1 };
  } catch { return { on: false, i: 1 }; }
}

/** Serialise the guide state for storage. */
export const writeGuide = g => JSON.stringify({ on: Boolean(g.on), i: g.i });

/** Step `delta` places from the current one, kept inside 1..total. */
export const moveGuide = (g, delta, total) => ({ ...g, i: Math.max(1, Math.min(total || 1, g.i + delta)) });

/** Guide state when switched on: at the route's current step (the first step at the file's level). */
export const startGuide = route => ({ on: true, i: Math.max(1, (route && route.current_step) || 1) });
