/**
 * @module   features/corridor/model
 * @layer    ui
 * @stability stable
 *
 * Pure helpers over the corridor payload (GET /api/v2/reviews/<rid>/corridor, server/corridor/__init__.py). No React,
 * no DOM: the Line Diagram, Corridor Map, 3D view, Sheet view and Register all read the data through these, so a
 * structure is the same object, with the same state words, everywhere (VIZ_SPEC R2).
 *
 *   index(data, observations)      -> {byId, placed (sorted by design m), obs (id -> observation), refs}
 *   kind(state)                    -> "ok" | "diff" | "na"         agreement class of a state (A2.6)
 *   SYMBOL[state]                  -> "✓" | "≠" | "T" | "1" | "S" | "n/m" | "–" | "E"
 *   DIFF_STATES                    states that are differences between documents
 *   inWindow(placed, a, b)         -> structures with a <= m <= b (binary search)
 *   bandAt(bands, m), sheetsAt(sheets, m)
 *   step(placed, m, dir, pred)    -> next / previous structure along the road
 *   toExisting(knots, m) / toDesign(knots, m)   crosswalk (piecewise linear; null outside its support)
 *   sourceCell(s, doc)             -> {kind: "same"|"differs"|"silent"|"not_expected", src, delta}
 *   interp(knots, m, from, to)     piecewise-linear lookup used by the two crosswalk helpers
 *   placedSpan(o)                  -> [from_m, to_m] of an observation's placement (server `o.chainage`), or null
 *   obsHere(observations, data, a, b, sections)  observations at a chainage window (placed, linked or on its TCS sheet)
 *   clampWindow(a, b, extent)      -> [a, b] kept inside the extent, at least 200 m wide
 *   worst(items)                   -> group agreement class
 *
 * Words for state and class codes are in strings.js (stateShort, classWords, ...); the grade accessor is
 * app/grades.js gradeOf. Imports carry the .js extension so ui/tests/corridor_model.test.mjs runs under node.
 */

/** Agreement states that are differences between documents. */
export const DIFF_STATES = ["CH_DIFFERS", "TYPE_DIFFERS", "ONE_SOURCE", "SIZE_DIFFERS", "PARTIAL"];
/** Agreement symbol per state (shape and character carry the state, never colour alone). */
export const SYMBOL = {
  ALL_AGREE: "✓", CH_DIFFERS: "≠", TYPE_DIFFERS: "T", SIZE_DIFFERS: "S", ONE_SOURCE: "1", PARTIAL: "n/m",
  NOT_COMPARABLE: "–", EXISTING_ONLY: "E",
};
/** Agreement class of a state: differences are salient, agreement is quiet, "cannot compare" is neutral. */
export const kind = st => (st === "ALL_AGREE" ? "ok" : DIFF_STATES.includes(st) ? "diff" : "na");

/** Lookup tables over the payload; `observations` is review.observations (grade, status, title, refs, chainage). */
export function index(data, observations = []) {
  const byId = new Map(data.structures.map(s => [s.id, s]));
  const placed = data.structures.filter(s => s.m != null).sort((a, b) => a.m - b.m);
  const obs = new Map(observations.map(o => [o.id, o]));
  return { byId, placed, obs, refs: data.refs || {} };
}

const lowerBound = (arr, m) => {
  let lo = 0, hi = arr.length;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (arr[mid].m < m) lo = mid + 1; else hi = mid; }
  return lo;
};

/** Structures placed within [a, b] (inclusive), in chainage order. */
export function inWindow(placed, a, b) {
  const out = [];
  for (let i = lowerBound(placed, a); i < placed.length && placed[i].m <= b; i++) out.push(placed[i]);
  return out;
}

/** The nearest placed structure to `m` matching `pred`, searching forward (dir 1) or backward (-1). */
export function step(placed, m, dir, pred = () => true) {
  if (dir > 0) return placed.find(s => s.m > m + 0.5 && pred(s)) || null;
  for (let i = placed.length - 1; i >= 0; i--) if (placed[i].m < m - 0.5 && pred(placed[i])) return placed[i];
  return null;
}

/** The cross-section band covering `m` (the band ending exactly at `m` when none starts there), or null. */
export const bandAt = (bands, m) => (bands || []).find(b => b.from_m <= m && m < b.to_m) || (bands || []).find(b => b.to_m === m) || null;

/** Sheets of one drawing set covering `m` (several when titles overlap). */
export const sheetsAt = (sheets, m) => (sheets || []).filter(s => s.from_m <= m && m <= s.to_m);

/**
 * Piecewise-linear lookup through knots: column `from` is the input, column `to` the output.
 * @returns {number|null} rounded value, or null outside the knots' support or with fewer than two knots
 */
export function interp(knots, m, from, to) {
  if (!knots || knots.length < 2) return null;
  const k = [...knots].sort((p, q) => p[from] - q[from]);
  if (m < k[0][from] || m > k[k.length - 1][from]) return null;
  for (let i = 0; i < k.length - 1; i++) {
    const a = k[i], b = k[i + 1];
    if (m >= a[from] && m <= b[from]) {
      const t = (m - a[from]) / ((b[from] - a[from]) || 1);
      return Math.round(a[to] + t * (b[to] - a[to]));
    }
  }
  return null;
}
/** Existing chainage of a design chainage through the crosswalk knots [[existing, design], ...]. */
export const toExisting = (knots, m) => interp(knots, m, 1, 0);
/** Design chainage of an existing chainage. */
export const toDesign = (knots, m) => interp(knots, m, 0, 1);

/**
 * What one document says about a structure, for a Register source column.
 * "same" - gives the design chainage (within 2 m); "differs" - gives another chainage (delta in m); "silent" -
 * expected and not found; "not_expected" - this document does not list this class (GLO-78).
 */
export function sourceCell(s, doc) {
  const src = s.src.find(x => x.doc === doc && x.facet === "proposed") || s.src.find(x => x.doc === doc);
  if (src) {
    if (src.facet === "existing" || s.m == null || src.m == null) return { kind: "same", src, delta: null, existing: src.facet === "existing" };
    const delta = src.m - s.m;
    return { kind: Math.abs(delta) <= 2 ? "same" : "differs", src, delta };
  }
  return { kind: s.silent.includes(doc) ? "silent" : "not_expected", src: null, delta: null };
}

/** Design chainage span of an observation's placement (the server's `o.chainage`), or null when it is not placed. */
export function placedSpan(o) {
  const c = o && o.chainage;
  if (!c || c.design_m == null) return null;
  return [c.design_m, c.to_m != null ? c.to_m : c.design_m];
}

/**
 * Observations to show for the window [a, b]: those placed inside it (the server's `o.chainage`; a range counts when
 * it overlaps), those linked to a structure inside it, and those citing the cross-section sheet of a section drawn
 * in it (`sectionsShown`: TCS types drawn).
 */
export function obsHere(observations, data, a, b, sectionsShown = []) {
  const ids = new Set();
  observations.forEach(o => { const p = placedSpan(o); if (p && p[1] >= a && p[0] <= b) ids.add(o.id); });
  data.structures.forEach(s => { if (s.m != null && s.m >= a && s.m <= b) s.obs.forEach(id => ids.add(id)); });
  const pages = new Set();
  sectionsShown.forEach(t => {
    const sec = data.sections?.[t];
    const ref = sec && data.refs[sec.ref];
    if (ref) pages.add(`${ref.doc_id}:${ref.page}`);
  });
  observations.forEach(o => { if ((o.refs || []).some(r => pages.has(`${r.doc_id}:${r.page}`))) ids.add(o.id); });
  return observations.filter(o => ids.has(o.id));
}

/** Keep a window inside the extent and at least 200 m wide. */
export function clampWindow(a, b, extent) {
  const lo = extent.from_m, hi = extent.to_m;
  let w = Math.max(200, Math.min(b - a, hi - lo));
  let s = Math.max(lo, Math.min(a, hi - w));
  return [s, s + w];
}

/** Worst agreement state of a group (for grouped symbols): differences first, then cannot compare, then agree. */
export function worst(items) {
  if (items.some(s => kind(s.st) === "diff")) return "diff";
  if (items.some(s => kind(s.st) === "na")) return "na";
  return "ok";
}
